// Отдельный профиль стенда. После точной команды по UART включается ACK.
// Только одна попытка до перезагрузки. Передача ограничена RTR энкодера.
#include <Arduino.h>
#include <driver/twai.h>
#include <esp_timer.h>
#include "wheel_probe.hpp"

namespace {
bool attempted=false;

bool healthy(wheel::Probe& test, twai_status_info_t& info) {
    if (twai_get_status_info(&info)!=ESP_OK || info.state!=TWAI_STATE_RUNNING ||
        info.rx_missed_count || info.rx_overrun_count || info.bus_error_count ||
        info.tx_failed_count || info.arb_lost_count || info.rx_error_counter ||
        info.tx_error_counter) {
        test.fail("twai");
        return false;
    }
    return true;
}

void run(unsigned node) {
    wheel::Probe test(node);
    twai_general_config_t general=TWAI_GENERAL_CONFIG_DEFAULT(
        GPIO_NUM_5,GPIO_NUM_4,TWAI_MODE_NORMAL);
    general.tx_queue_len=0;
    general.rx_queue_len=16;
    twai_timing_config_t timing=TWAI_TIMING_CONFIG_500KBITS();
    twai_filter_config_t filter=TWAI_FILTER_CONFIG_ACCEPT_ALL();
    if (twai_driver_install(&general,&timing,&filter)!=ESP_OK) {
        Serial.println("FAIL install");
        return;
    }
    if (twai_start()!=ESP_OK) {
        twai_driver_uninstall();
        Serial.println("FAIL start");
        return;
    }
    twai_status_info_t info{};
    const auto origin=esp_timer_get_time();
    auto now=[origin](){return uint64_t(esp_timer_get_time()-origin);};
    while (test.running()) {
        twai_message_t rx{};
        const auto result=twai_receive(&rx,1);
        if (result==ESP_OK)
            test.receive(now(),rx.identifier,rx.extd,rx.rtr,rx.data_length_code,rx.data);
        else if (result!=ESP_ERR_TIMEOUT) test.fail("rx");
        test.check(now());
        if (!healthy(test,info) || !test.running()) break;
        if (info.msgs_to_rx) continue;
        const auto id=test.takeRequest(now());
        if (!id) continue;
        twai_message_t request{};
        request.identifier=id;
        request.data_length_code=8;
        request.rtr=1;
        request.ss=1;
        if (twai_transmit(&request,0)!=ESP_OK) test.fail("tx");
    }
    if (info.msgs_to_rx || info.msgs_to_tx) test.fail("pending");
    if (twai_stop()!=ESP_OK) test.fail("stop");
    if (twai_driver_uninstall()!=ESP_OK) test.fail("uninstall");
    Serial.printf("ID %u STATE %u ERROR %08x HB63 %u BUS %u\n",node,
        unsigned(test.state),unsigned(test.error),unsigned(test.virtualBeats),
        unsigned(info.bus_error_count));
    if (test.failure()) Serial.printf("FAIL %s\n",test.failure());
    else Serial.printf("OK turns %.9g turn_s %.9g roundtrip_us %llu\n",
                       test.turns,test.speed,(unsigned long long)test.elapsed);
}
}

void setup() {
    Serial.begin(921600);
    Serial.setTimeout(250);
}
void loop() {
    delay(1);
    if (attempted || !Serial.available()) return;
    attempted=true;
    char cmd[5];
    if (Serial.readBytes(cmd,sizeof(cmd))!=sizeof(cmd) || Serial.available() ||
        (memcmp(cmd,"ENC1\n",5) && memcmp(cmd,"ENC2\n",5))) {
        Serial.println("FAIL command");
        return;
    }
    run(cmd[3]-'0');
}
