#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace offline {
// TI1F и TI1A. По одной серии на область, без стирания.
constexpr size_t stride=0x80000;
constexpr uint32_t tag=0x46314954; // TI1F
constexpr size_t chunk=4096;
// Первый сектор резервного слота остаётся пустым.
constexpr size_t second=2*stride;
constexpr size_t baseOf(char op,bool idle=false) { return (idle?second:chunk)+(op=='S'?0:stride); }
constexpr bool writable(bool idle,size_t offset,size_t n) {
    return offset>=baseOf('S',idle) && offset<(idle?4*stride:second) &&
           n<=(idle?4*stride:second)-offset;
}
struct Entry {
    uint32_t magic,mode,length,crc;
};

template<class Storage>
bool blank(Storage& store,uint8_t* scratch,bool idle=false) {
    if (store.size()!=4*stride) return false;
    for (size_t i=idle?second:0;i<store.size();i+=chunk) {
        if (!store.read(i,scratch,chunk)) return false;
        for (size_t j=0;j<chunk;++j) if (scratch[j]!=0xff) return false;
    }
    return true;
}

template<class Storage,class CRC>
bool load(Storage& store,char op,uint8_t* data,size_t n,CRC crc,bool idle=false) {
    if ((op!='S' && op!='I') || n>stride-sizeof(Entry)) return false;
    const size_t base=baseOf(op,idle);
    if (n<4) return false;
    Entry h{};
    return store.read(base,&h,sizeof(h)) && h.magic==tag && h.mode==uint32_t(op) &&
           h.length==n && store.read(base+sizeof(h),data,n) && crc(data,n-4)==h.crc &&
           std::memcmp(data+n-4,&h.crc,4)==0;
}

template<class Storage,class CRC>
bool ready(Storage& store,uint8_t* data,size_t n,CRC crc,bool idle) {
    return (!idle || (load(store,'S',data,n,crc) && load(store,'I',data,n,crc))) &&
           blank(store,data,idle);
}

template<class Storage,class CRC>
bool save(Storage& store,char op,uint8_t* data,size_t n,CRC crc,bool idle=false) {
    if ((op!='S' && op!='I') || n>stride-sizeof(Entry)) return false;
    const size_t base=baseOf(op,idle);
    if (!writable(idle,base,n+sizeof(Entry))) return false;
    // Отдельная сумма полезных данных без уже добавленной CRC TI1.
    if (n<4) return false;
    uint32_t expected;
    std::memcpy(&expected,data+n-4,4);
    if (crc(data,n-4)!=expected) return false;
    const Entry h{tag,uint32_t(op),uint32_t(n),expected};
    return store.write(base+sizeof(h),data,n) && store.write(base,&h,sizeof(h)) &&
           load(store,op,data,n,crc,idle);
}

struct Trigger {
    bool released=false,done=false;
    uint32_t start=0;
    bool press(uint32_t ms,bool low) {
        if (done || ms<2000) return false;
        if (!low) { released=true; start=0; return false; }
        if (!released) return false;
        if (!start) start=ms;
        if (ms-start<1200) return false;
        done=true;
        return true;
    }
};
}
