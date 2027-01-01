#pragma once
#include <cstdint>
#include <cstring>

namespace telemetry {
// Один сдвиг старта относительно первого heartbeat ID 1. Дальше часы идут свободно.
constexpr uint64_t phaseOrigin(uint64_t rx,bool nearRx) {
    return rx+(nearRx?98750:101250);
}

// TC1. События до фильтрации. Номер среза относится к сохранённым строкам TL1.
struct RxEvent {
    uint64_t rx;
    uint32_t id;
    uint16_t row;
    uint8_t dlc, flags;
    uint8_t data[8];
};
struct RxEnd {
    uint32_t tag, count, dropped, crc;
};
static_assert(sizeof(RxEvent)==24 && sizeof(RxEnd)==16,"TC1");
constexpr unsigned eventCapacity=131072;
constexpr size_t extraBytes=eventCapacity*sizeof(RxEvent)+sizeof(RxEnd);

struct Events {
    RxEvent* entries;
    explicit Events(RxEvent* buffer):entries(buffer) {}
    unsigned count=0, dropped=0, rows=0, saved=0, lost=0;

    void receive(uint32_t id,bool extended,bool remote,uint8_t dlc,const uint8_t* data,uint64_t time) {
        if (count>=eventCapacity) { ++dropped; return; }
        auto& e=entries[count++];
        e.rx=time;
        e.id=id;
        e.row=rows;
        e.dlc=dlc;
        e.flags=unsigned(extended)+2*unsigned(remote);
        std::memset(e.data,0,8);
        if (!remote) std::memcpy(e.data,data,dlc<8?dlc:8);
    }

    void snapshot() {
        saved=count;
        lost=dropped;
        ++rows;
    }

    // Вызывается после остановки записи событий под блокировкой. Общая CRC связывает события с их записью TL1.
    template<class Checksum>
    size_t append(uint8_t* out,size_t n,Checksum checksum) const {
        // Если такты не пропущены, буфер уже стоит сразу за концом TL1.
        if (out+n!=reinterpret_cast<const uint8_t*>(entries))
            std::memmove(out+n,entries,saved*sizeof(RxEvent));
        n+=saved*sizeof(RxEvent);
        RxEnd end{0x31454354,saved,lost,0}; // TCE1
        std::memcpy(out+n,&end,sizeof(end)-4);
        n+=sizeof(end)-4;
        const uint32_t crc=checksum(out,n);
        std::memcpy(out+n,&crc,4);
        return n+4;
    }
};
}
