// TI1. Только приём RXD через PCNT. Драйвер TWAI и управление приводами отсутствуют.
#include <Arduino.h>
#include <esp_rom_crc.h>
#include "wire_imu.hpp"
#include "icm.hpp"
#include "pulse_counter.hpp"
#include "imu_compare.hpp"
#ifdef TI1_OFFLINE
#include "offline_device.hpp"
#if !ARDUINO_USB_CDC_ON_BOOT || !ARDUINO_USB_MODE
#error TI1F requires native USB Serial/JTAG
#endif
#endif

namespace {
using namespace compare_imu;
uint8_t* payload;
bool txReady;
PulseCounter counter;
#ifdef TI1_OFFLINE
offline::Flash storage;
offline::Trigger trigger;
uint8_t* working;
uint8_t spiIds[3]{};
#else
bool attempted;
#endif
char mode;
uint64_t now() { return esp_timer_get_time(); }

struct SpiSensor {
    PulseCounter& counter;
    Pulse& p;
    bool status(uint8_t& value) {
        p.before=counter.sample(p.beforeUs);
        value=icm::readReg(0x2d);
        return true;
    }
    bool burst(int16_t* v) {
        icm::burst(v);
        return true; // SPI не даёт подтверждения получения байтов
    }
};

bool startSensor(bool spi) {
    if (!digitalRead(cs) || !digitalRead(ad0)) {
        Serial.printf("ERROR pins CS=%d AD0=%d\n",digitalRead(cs),digitalRead(ad0));
        return false;
    }
    if (spi) {
        pinMode(cs,OUTPUT);
        digitalWrite(cs,HIGH);
        SPI.begin(scl,ad0,sda,cs);
        delay(10);
        uint8_t ids[3];
        for (auto& id : ids) id=icm::readReg(0x75);
#ifdef TI1_OFFLINE
        std::memcpy(spiIds,ids,sizeof(ids));
#endif
        Serial.printf("SPI WHO=%02x,%02x,%02x\n",ids[0],ids[1],ids[2]);
        if (ids[1]!=0x47 || ids[2]!=0x47) return false;
        if (icm::initSensor()) return true;
        for (uint8_t reg : {0x75,0x4f,0x50,0x4e})
            Serial.printf("SPI recheck %02x=%02x\n",reg,icm::readReg(reg));
        return false;
    }
    address=0x69;
    if (!Wire.begin(sda,scl,400000)) return false;
    Wire.setTimeOut(5);
    return Wire.getClock()==400000 && check(0x75,0x47) && init();
}

void announce() { Serial.printf("TI1 %c BLOCK\n",mode); }

void record(char op) {
#ifdef TI1_OFFLINE
    auto* buffer=working;
    payload=nullptr;
#else
    attempted=true;
    auto* buffer=static_cast<uint8_t*>(ps_malloc(bytes));
    if (!txReady || !buffer || !counter.begin()) {
        Serial.println("ERROR TXD/memory/PCNT");
        return;
    }
#endif
    mode=op;
    const bool spi=mode=='S';
    if (!startSensor(spi)) {
        Serial.println("ERROR ICM");
        return;
    }
    Serial.printf("READY TI1 %c\n",mode);
    Serial.flush();
    Series series;
    Header header{0x31304954,spi?icm::clockHz:400000u,slots,0,now()+period}; // TI01
    std::memcpy(buffer,&header,sizeof(header));
    for (unsigned i=0;i<slots;++i) {
        const auto due=header.origin+uint64_t(i)*period;
        if (now()+2000<due) delay(1);
        while (now()<due) {}
        RowData row{};
        if (spi) {
            SpiSensor device{counter,row.pulse};
            series.measure(row,i,due,device,counter,now);
        } else {
            PulseSensor<TwoWire,PulseCounter> device{Wire,counter,row.pulse};
            series.measure(row,i,due,device,counter,now);
        }
        std::memcpy(buffer+sizeof(header)+i*sizeof(row),&row,sizeof(row));
    }
    if (spi) {
        icm::transfer(0x11,1); // вернуть доступ I²C перед следующим запуском
        delay(20);
        SPI.end();
        for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
    } else Wire.end();
    const auto crc=esp_rom_crc32_le(0,buffer,bytes-4);
    std::memcpy(buffer+bytes-4,&crc,4);
    payload=buffer;
    announce();
}

#ifdef TI1_OFFLINE
uint32_t checksum(const uint8_t* data,size_t n) { return esp_rom_crc32_le(0,data,n); }
void standby() {
    for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT);
}
void standalone() {
    if (!txReady || !working || !storage.begin() || !offline::ready(storage,working,bytes,checksum,offline::idle)
        || !counter.begin()) return;
    for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
    delay(30);
    for (char op : {'S','I'}) {
        record(op);
        if (!payload) {
            // Сохранить отказ запуска отдельно от валидных окон TI1.
            const uint8_t failure[8]={'F','A','I','L',uint8_t(op),spiIds[0],spiIds[1],spiIds[2]};
            if (!storage.write(offline::baseOf(op,offline::idle),failure,sizeof(failure))) break;
            if (op=='S') {
                SPI.end();
                for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
            } else Wire.end();
        } else if (!offline::save(storage,op,payload,bytes,checksum,offline::idle)) break;
        payload=nullptr;
        delay(300);
    }
    payload=nullptr;
    standby();
}
#endif

void sendBlock() {
    uint16_t index;
    if (Serial.readBytes(reinterpret_cast<char*>(&index),2)!=2) return;
    const size_t offset=size_t(index)*4096;
    if (offset>=bytes) return;
    const size_t count=std::min(size_t(4096),bytes-offset);
    const auto crc=esp_rom_crc32_le(0,payload+offset,count);
    Serial.write(reinterpret_cast<const uint8_t*>(&index),2);
    Serial.write(payload+offset,count);
    Serial.write(reinterpret_cast<const uint8_t*>(&crc),4);
}
}

void setup() {
#ifdef TI1_OFFLINE
    standby();
    pinMode(0,INPUT_PULLUP);
    working=static_cast<uint8_t*>(ps_malloc(bytes));
#else
    for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
#endif
    txReady=gpio_set_level(GPIO_NUM_5,1)==ESP_OK &&
            gpio_set_direction(GPIO_NUM_5,GPIO_MODE_OUTPUT)==ESP_OK;
    Serial.begin(921600);
}
void loop() {
    delay(1);
    const int op=Serial.read();
#ifdef TI1_OFFLINE
    if (op=='?') {
        trigger.done=true; // в сеансе выгрузки кнопка не запускает измерения
        Serial.printf("PASSIVE %s\n",offline::profile);
    }
    if (op=='I' || op=='S') {
        trigger.done=true;
        payload=nullptr;
        if (working && storage.begin() && offline::load(storage,op,working,bytes,checksum,offline::idle)) {
            payload=working;
            mode=op;
            Serial.printf("READY %s %c\n",offline::profile,mode);
            announce();
        } else {
            uint8_t f[8];
            if (storage.begin() && storage.read(offline::baseOf(op,offline::idle),f,sizeof(f)) &&
                !std::memcmp(f,"FAIL",4) && f[4]==op)
                Serial.printf("ERROR init %c SPI WHO=%02x,%02x,%02x\n",op,f[5],f[6],f[7]);
            else Serial.println("ERROR no valid log");
        }
    }
    if (trigger.press(millis(),digitalRead(0)==LOW)) standalone();
#else
    if (op=='?') Serial.println("PASSIVE TI1");
    if (op=='I' || op=='S') {
        if (!attempted) record(op);
        else Serial.println("ERROR already started");
    }
#endif
    if (op=='D' && payload) announce();
    if (op=='G' && payload) sendBlock();
}
