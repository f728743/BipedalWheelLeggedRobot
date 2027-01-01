#pragma once
#include "cycle.hpp"
#include <cstddef>

namespace telemetry {
constexpr unsigned slots=6400, period=cycle::period;
constexpr uint32_t heartbeatLimit=300000, encoderLimit=10000;
constexpr uint32_t frameTag=0x31524c54, endTag=0x31454c54; // TLR1, TLE1
enum Fault : uint32_t {
    Imu=1, Zero=2, Deadline=4, Skipped=8, CanDown=16, CanLoss=32,
    Malformed=64, Axis=128, Heartbeat=256, Encoder=512, Overflow=1024
};
enum Status : uint32_t { Sample=1, Pitch=2, Inputs=4, Synthetic=8 };

// Номер 0 зарезервирован для отсутствующего сообщения.
// 4 heartbeat, 2 энкодера, 4 Iq, 4 Vbus/Ibus. Сохраняем исходные байты.
struct Packet {
    uint64_t rx;
    uint8_t bytes[8];
};
struct Can {
    Packet packet[14];
    uint64_t errorTime[4];
    uint32_t seq[14], firstError[4], malformed, missed, overrun, busErrors, queued, down;

    void receive(uint32_t id,bool extended,bool remote,unsigned size,const uint8_t* data,uint64_t now) {
        const unsigned node=id>>5, cmd=id&31;
        if (extended || remote || node<1 || node>4) return;
        unsigned i=node-1;
        if (cmd==9 && node<=2) i+=4;
        else if (cmd==0x14) i+=6;
        else if (cmd==0x17) i+=10;
        else if (cmd!=1) return;
        if (size!=8) { ++malformed; return; }
        if (cmd==1) {
            uint32_t error;
            std::memcpy(&error,data,4);
            if (error && !firstError[i]) {
                firstError[i]=error;
                errorTime[i]=now;
            }
        } else {
            float values[2];
            std::memcpy(values,data,8);
            if (!std::isfinite(values[0]) || !std::isfinite(values[1])) {
                ++malformed;
                return;
            }
        }
        ++seq[i];
        packet[i].rx=now;
        std::memcpy(packet[i].bytes,data,8);
    }
};

struct Row {
    uint32_t tag,tick;
    uint64_t due,start,readEnd,snapshot,finish,firstTime;
    double pitch;
    uint64_t previousEnd;
    Can can;
    int16_t raw[6];
    uint32_t imuFlags,status,missing,stale,fault,first,crc;
};
struct End {
    uint32_t tag,saved,skipped,dropped,late,peak,first,status;
    uint64_t firstTime;
    uint32_t faults,crc;
};
static_assert(sizeof(Can)==352 && sizeof(Row)==464 && offsetof(Row,crc)==460,"TLR1");
static_assert(sizeof(End)==48 && offsetof(End,crc)==44,"TLE1");

// Контрольная серия TB1. Массив обнуляется до старта. Нулевой cost
// означает пропуск. Сохраняем измерение после последней отметки часов.
struct Timing {
    uint16_t late,read;
    uint32_t cost;
};
static_assert(sizeof(Timing)==8,"TB1");
constexpr uint32_t timingTag=0x31454254; // TBE1

class Recorder {
    Row* log;
    Timing* timing;
    unsigned capacity,next=0;
    imu::Reference reference;
    imu::Tilt tilt;
    int16_t previous[6]={};
    bool imuLocked=false,havePrevious=false;
    uint64_t previousEnd=0;
    End summary{};

    void latch(uint32_t flags,uint64_t now) {
        summary.faults|=flags;
        if (flags && !summary.first) {
            summary.first=flags;
            summary.firstTime=now;
        }
    }

    void checkCan(Row& r) {
        const Can& c=r.can;
        if (c.down) r.fault|=CanDown;
        if (c.missed || c.overrun || c.busErrors) r.fault|=CanLoss;
        if (c.malformed) r.fault|=Malformed;
        for (unsigned i=0;i<6;++i) {
            if (i<4 && c.firstError[i]) r.fault|=Axis;
            const auto limit=i<4?heartbeatLimit:encoderLimit;
            if (!c.seq[i]) r.missing|=1u<<i;
            else if (r.snapshot-c.packet[i].rx>limit) r.stale|=1u<<i;
        }
        // При запуске даём время дождаться первой рассылки. Пропажа уже
        // видимого источника контролируется сразу, включая установку нуля.
        uint32_t lost=r.stale;
        if (r.tick*period>=heartbeatLimit) lost|=r.missing;
        if (lost&15) r.fault|=Heartbeat;
        if (lost&48) r.fault|=Encoder;
    }

public:
    Recorder(Row* rows,unsigned count,bool synthetic,Timing* trace=nullptr):
        log(rows),timing(trace),capacity(count) {
        summary.tag=timing?timingTag:endTag;
        summary.status=synthetic?uint32_t(Synthetic):0u;
    }
    unsigned index() const { return next; }

    // clock() и snapshot() используют общие монотонные часы в мкс.
    // Если пропущен целый период, не делаем несколько чтений подряд.
    template<class Sensor,class Clock,class Snapshot,class Crc>
    void step(uint64_t origin,Sensor& sensor,Clock clock,Snapshot snapshot,Crc crc) {
        Row r{};
        r.tag=frameTag;
        r.status=summary.status;
        r.previousEnd=previousEnd;
        r.start=clock();
        const auto slot=(r.start-origin)/period;
        if (slot>=slots) {
            summary.skipped+=slots-next;
            next=slots;
            latch(Skipped,r.start);
            return;
        }
        r.tick=slot;
        r.due=origin+slot*period;
        if (slot>next) {
            r.fault|=Skipped;
            summary.skipped+=slot-next;
        }
        next=r.tick+1;
        if (log && summary.saved>=capacity) {
            ++summary.dropped;
            r.fault|=Overflow;
        }
        unsigned reads=0;
        r.imuFlags=cycle::acquire(havePrevious?previous:nullptr,sensor,r.raw,reads);
        r.imuFlags|=reads<<13;
        r.readEnd=clock();
        r.snapshot=snapshot(r.can);
        checkCan(r);
        if (r.imuFlags&(cycle::StatusError|cycle::NoData|cycle::SampleError|cycle::NoPair))
            r.fault|=Imu;
        else r.status|=Sample;
        if (r.snapshot-r.due>=period) r.fault|=Deadline;
        if (r.fault&(Imu|Skipped|Deadline)) imuLocked=true;
        if (r.status&Sample) {
            std::memcpy(previous,r.raw,sizeof(previous));
            havePrevious=true;
        }
        if (!imuLocked) {
            if (reference.n<cycle::zero) {
                if (!reference.add(r.raw) || (reference.n==cycle::zero && !reference.ready())) {
                    imuLocked=true;
                    r.fault|=Zero;
                }
            } else {
                r.pitch=tilt.update(reference.angle(r.raw),reference.rate(r.raw),imu::nearGravity(r.raw));
                r.status|=Pitch;
            }
        }
        r.finish=clock();
        if (r.finish-r.due>=period) {
            imuLocked=true;
            r.fault|=Deadline;
            r.status&=~Pitch;
            r.pitch=0;
        }
        latch(r.fault,r.finish);
        r.first=summary.first;
        r.firstTime=summary.firstTime;
        if ((r.status&Pitch) && !r.first && !r.missing && !r.stale) r.status|=Inputs;
        if (log && !(r.fault&Overflow)) {
            r.crc=crc(&r,offsetof(Row,crc));
            log[summary.saved++]=r;
        }
        const auto end=clock();
        previousEnd=end;
        const auto cost=end-r.due;
        if (timing) {
            const auto read=r.readEnd-r.start;
            timing[r.tick]={uint16_t(r.start-r.due),uint16_t(read>65535?65535:read),
                            uint32_t(cost>UINT32_MAX?UINT32_MAX:cost)};
            ++summary.saved;
        }
        if (cost>summary.peak) summary.peak=cost>UINT32_MAX?UINT32_MAX:cost;
        if (cost>=period) {
            ++summary.late;
            imuLocked=true;
            latch(Deadline,end); // после копии виден в следующей строке и в итоге
        }
    }

    template<class Crc>
    End finish(Crc crc) {
        summary.crc=crc(&summary,offsetof(End,crc));
        return summary;
    }
};
}
