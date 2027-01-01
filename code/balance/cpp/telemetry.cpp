// Пассивный регистратор. Один запуск до перезагрузки, повторная выгрузка из PSRAM.
#include <Arduino.h>
#include <driver/twai.h>
#include <esp_timer.h>
#include <esp_rom_crc.h>
#include "wire_imu.hpp"
#include "recorder.hpp"
#include "can_events.hpp"
#include "pulse_counter.hpp"

namespace {
using namespace telemetry;
portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
Can received{};
Row* rows;
Timing* trace;
Events* events;
PulseLog* pulses;
bool txReady=false;
bool collecting=false;
const uint8_t* payload;
size_t payloadSize;
End result{};
bool attempted=false;

uint64_t now() { return esp_timer_get_time(); }
uint32_t checksum(const void* data,size_t n) {
    return esp_rom_crc32_le(0,static_cast<const uint8_t*>(data),n);
}

void receiveTask(void*) {
    for (;;) {
        twai_message_t msg{};
        if (twai_receive(&msg,portMAX_DELAY)!=ESP_OK) {
            portENTER_CRITICAL(&mux);
            received.down=1;
            portEXIT_CRITICAL(&mux);
            vTaskDelete(nullptr);
            return;
        }
        const auto rx=now();
        portENTER_CRITICAL(&mux);
        if (collecting) events->receive(msg.identifier,msg.extd,msg.rtr,msg.data_length_code,msg.data,rx);
        received.receive(msg.identifier,msg.extd,msg.rtr,msg.data_length_code,msg.data,rx);
        portEXIT_CRITICAL(&mux);
    }
}

bool listen() {
    twai_general_config_t general=TWAI_GENERAL_CONFIG_DEFAULT(
        GPIO_NUM_5,GPIO_NUM_4,TWAI_MODE_LISTEN_ONLY);
    general.tx_queue_len=0;
    general.rx_queue_len=128;
    twai_timing_config_t timing=TWAI_TIMING_CONFIG_500KBITS();
    twai_filter_config_t filter=TWAI_FILTER_CONFIG_ACCEPT_ALL();
    return twai_driver_install(&general,&timing,&filter)==ESP_OK &&
           twai_start()==ESP_OK &&
           xTaskCreatePinnedToCore(receiveTask,"CAN RX",4096,nullptr,4,nullptr,0)==pdPASS;
}

uint64_t snapshot(Can& can) {
    twai_status_info_t info{};
    const auto ok=twai_get_status_info(&info)==ESP_OK;
    portENTER_CRITICAL(&mux);
    can=received;
    if (events) events->snapshot();
    const auto time=now();
    portEXIT_CRITICAL(&mux);
    can.down|=!ok || info.state!=TWAI_STATE_RUNNING;
    can.missed=info.rx_missed_count;
    can.overrun=info.rx_overrun_count;
    can.busErrors=info.bus_error_count;
    can.queued=info.msgs_to_rx;
    return time;
}

// Передача начинается только по запросу Mac после завершения измерений.
// Повтор G с тем же номером возвращает тот же участок неизменяемой серии.
void announce() {
    if (pulses) Serial.printf("TP1 %u %u %u BLOCK\n",unsigned(result.saved),events->saved,unsigned(pulses->listen));
    else if (trace) Serial.println("TB1 BLOCK");
    else if (events) Serial.printf("TC1 %u %u BLOCK\n",unsigned(result.saved),events->saved);
    else Serial.printf("TL1 %u BLOCK\n",unsigned(result.saved));
}

void sendBlock() {
    constexpr size_t block=4096;
    uint16_t index;
    if (Serial.readBytes(reinterpret_cast<char*>(&index),sizeof(index))!=sizeof(index)) return;
    const size_t offset=size_t(index)*block;
    if (offset>=payloadSize) return;
    const auto count=std::min(block,payloadSize-offset);
    const uint32_t crc=checksum(payload+offset,count);
    Serial.write(reinterpret_cast<const uint8_t*>(&index),sizeof(index));
    Serial.write(payload+offset,count);
    Serial.write(reinterpret_cast<const uint8_t*>(&crc),sizeof(crc));
}

uint64_t anchoredOrigin(bool nearRx) {
    const auto limit=now()+heartbeatLimit;
    while (now()<limit) {
        portENTER_CRITICAL(&mux);
        const auto rx=received.packet[0].rx;
        const auto count=received.seq[0];
        portEXIT_CRITICAL(&mux);
        if (count) return count==1?phaseOrigin(rx,nearRx):0;
        delay(1);
    }
    return 0;
}

void record(bool baseline,bool withEvents,int op) {
    attempted=true;
    const bool diagnostic=op=='X' || op=='Y';
    const bool withTwai=op!='X';
    if (!txReady) {
        Serial.println("ERROR TXD");
        return;
    }
    PulseCounter counter;
    // Одинаковое резервирование в обеих сериях. Короткая трасса во внутренней RAM.
    rows=static_cast<Row*>(ps_malloc(slots*sizeof(Row)+sizeof(End)+(withEvents?extraBytes:0)+(diagnostic?pulseBytes:0)));
    if (withEvents && rows) {
        auto* buffer=reinterpret_cast<RxEvent*>(reinterpret_cast<uint8_t*>(rows)+slots*sizeof(Row)+sizeof(End));
        static Events storage(buffer);
        events=&storage;
        collecting=withTwai;
        if (diagnostic) {
            auto* tail=reinterpret_cast<uint8_t*>(buffer)+extraBytes;
            static PulseLog log(reinterpret_cast<Pulse*>(tail),withTwai);
            pulses=&log;
        }
    }
    if (baseline) {
        trace=static_cast<Timing*>(heap_caps_calloc(1,slots*sizeof(Timing)+sizeof(uint32_t)+sizeof(End),MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));
        if (!trace) {
            Serial.println("ERROR timing memory");
            return;
        }
    }
    if (!rows || !digitalRead(cs) || !digitalRead(ad0) || !Wire.begin(sda,scl,400000)) {
        Serial.println("ERROR memory/pins");
        return;
    }
    Wire.setTimeOut(5);
    address=0x69;
    if (Wire.getClock()!=400000 || !check(0x75,0x47) || !init()) {
        Serial.println("ERROR ICM");
        return;
    }
    if (withTwai && !listen()) {
        Serial.println("ERROR CAN");
        return;
    }
    if (diagnostic && !counter.begin()) {
        Serial.println("ERROR PCNT");
        return;
    }
    const bool anchored=op=='P' || op=='Q';
    const auto target=anchored?anchoredOrigin(op=='P'):0;
    if (anchored && target<=now()+period) {
        portENTER_CRITICAL(&mux);
        collecting=false;
        portEXIT_CRITICAL(&mux);
        Serial.println("ERROR heartbeat");
        return;
    }
    Serial.println(diagnostic?"READY TP1":baseline?"READY TB1":events?"READY TC1":"READY TL1");
    Serial.flush();
    Recorder recorder(baseline?nullptr:rows,slots,false,trace);
    Sensor sensor;
    const auto origin=anchored?target:now()+period;
    while (now()+period<origin) delay(1);
    while (recorder.index()<slots) {
        const auto due=origin+uint64_t(recorder.index())*period;
        if (now()+2000<due) delay(1);
        while (now()<due) {}
        if (pulses) pulses->step(recorder,origin,Wire,counter,now,snapshot,checksum);
        else recorder.step(origin,sensor,now,snapshot,checksum);
    }
    portENTER_CRITICAL(&mux);
    collecting=false;
    portEXIT_CRITICAL(&mux);
    result=recorder.finish(checksum);
    Wire.end();
    auto* data=trace?reinterpret_cast<uint8_t*>(trace):reinterpret_cast<uint8_t*>(rows);
    size_t bytes=trace?sizeof(Timing)*slots:sizeof(Row)*result.saved;
    if (trace) {
        const auto crc=checksum(data,bytes);
        std::memcpy(data+bytes,&crc,sizeof(crc));
        bytes+=sizeof(crc);
    }
    std::memcpy(data+bytes,&result,sizeof(result));
    payload=data;
    payloadSize=bytes+sizeof(result);
    if (events) payloadSize=events->append(data,payloadSize,checksum);
    if (pulses) payloadSize=pulses->append(data,payloadSize,checksum);
    announce();
}
}

void setup() {
    for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
    // Высокий уровень TXD до выбора режима и при отключённом TWAI.
    txReady=gpio_set_level(GPIO_NUM_5,1)==ESP_OK &&
            gpio_set_direction(GPIO_NUM_5,GPIO_MODE_OUTPUT)==ESP_OK;
    Serial.begin(921600);
}
void loop() {
    delay(1);
    const int op=Serial.read();
    if (op=='?') Serial.println("PASSIVE TL1");
    if (op=='b') Serial.println("PASSIVE TB1");
    if (op=='c' || op=='p' || op=='q') Serial.println("PASSIVE TC1");
    if (op=='x' || op=='y') Serial.println("PASSIVE TP1");
    if (op=='X' || op=='Y' || op=='B' || op=='T' || op=='C' || op=='P' || op=='Q') {
        if (!attempted) record(op=='B',op!='B' && op!='T',op);
        else Serial.println("ERROR already started");
    }
    if (op=='D' && payload) announce();
    if (op=='G' && payload) sendBlock();
}
