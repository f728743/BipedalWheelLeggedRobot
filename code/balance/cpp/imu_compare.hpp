#pragma once
#include "pulse_log.hpp"

namespace compare_imu {
using namespace telemetry;
struct Header {
    uint32_t tag, hz, count, synthetic;
    uint64_t origin;
};
struct RowData {
    Pulse pulse;
    uint64_t firstEndUs;
    uint16_t firstEnd, flags;
    int16_t first[6], last[6];
    uint32_t status;
};
static_assert(sizeof(Header)==24 && sizeof(RowData)==80,"TI1");
constexpr size_t bytes=sizeof(Header)+slots*sizeof(RowData)+4;

template<class Device,class Counter>
struct Probe {
    Device& device;
    Counter& counter;
    RowData& r;
    bool status(uint8_t& value) {
        const bool ok=device.status(value);
        r.status=value;
        return ok;
    }
    bool burst(int16_t* v) {
        const bool ok=device.burst(v);
        if (!r.firstEndUs) {
            r.firstEnd=counter.sample(r.firstEndUs);
            if (ok) std::memcpy(r.first,v,sizeof(r.first));
        }
        return ok;
    }
};

// Оба адаптера ставят первую метку непосредственно перед запросом статуса.
struct Series {
    int16_t previous[6]{};
    bool havePrevious=false;
    template<class Device,class Counter,class Clock>
    void measure(RowData& r,unsigned tick,uint64_t due,Device& device,Counter& counter,Clock clock) {
        auto& p=r.pulse;
        p.tick=tick;
        Probe<Device,Counter> probe{device,counter,r};
        unsigned reads=0;
        unsigned flags=cycle::acquire(havePrevious?previous:nullptr,probe,r.last,reads);
        p.after=counter.sample(p.afterUs);
        r.flags=flags|(reads<<13);
        if (!(flags&(cycle::StatusError|cycle::SampleError|cycle::NoData|cycle::NoPair))) {
            std::memcpy(previous,r.last,sizeof(previous));
            havePrevious=true;
        }
        while (clock()<due+windowUs) {}
        p.windowEnd=counter.sample(p.windowEndUs);
    }
};
}
