#pragma once
#include <driver/pulse_cnt.h>
#include <esp_timer.h>
#include "pulse_log.hpp"

namespace telemetry {
class PulseCounter {
    pcnt_unit_handle_t unit=nullptr;
public:
    bool begin() {
        pcnt_unit_config_t config{};
        config.low_limit=-1;
        config.high_limit=pulseLimit;
        pcnt_chan_config_t input{};
        input.edge_gpio_num=4;
        input.level_gpio_num=-1;
        pcnt_channel_handle_t channel=nullptr;
        pcnt_glitch_filter_config_t filter{};
        filter.max_glitch_ns=500;
        return pcnt_new_unit(&config,&unit)==ESP_OK &&
               pcnt_new_channel(unit,&input,&channel)==ESP_OK &&
               pcnt_channel_set_edge_action(channel,PCNT_CHANNEL_EDGE_ACTION_HOLD,
                                            PCNT_CHANNEL_EDGE_ACTION_INCREASE)==ESP_OK &&
               pcnt_unit_set_glitch_filter(unit,&filter)==ESP_OK &&
               pcnt_unit_enable(unit)==ESP_OK && pcnt_unit_clear_count(unit)==ESP_OK &&
               pcnt_unit_start(unit)==ESP_OK;
    }
    uint16_t sample(uint64_t& time) {
        int count;
        const auto err=pcnt_unit_get_count(unit,&count);
        time=esp_timer_get_time();
        return err==ESP_OK && count>=0 && count<pulseLimit?uint16_t(count):unavailable;
    }
};
}
