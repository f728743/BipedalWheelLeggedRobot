#include "imu_compare.hpp"
#include <cstdio>
#include <zlib.h>

using namespace compare_imu;
namespace {
uint64_t t;
uint64_t clockUs() { return t++; }
// Имитация плотного RXD на нечётных тактах с переходами через 30000.
struct Counter {
    uint16_t sample(uint64_t& time) {
        time=t;
        auto slot=(t-10000)/period;
        auto inside=slot%2?(t-10000)%period*378/period:0;
        return (29999+slot/2*378+inside)%pulseLimit;
    }
};
struct Device {
    Counter& counter;
    Pulse& p;
    bool spi;
    unsigned n;
    bool status(uint8_t& value) {
        p.before=counter.sample(p.beforeUs);
        t+=spi?10:200;
        if (p.tick==5 && !spi) return p.wire.fail(0x2d,3,0,1);
        value=p.tick==2?0:8;
        return true;
    }
    bool burst(int16_t* v) {
        t+=spi?40:400;
        ++n;
        if (p.tick==7 && !spi && n==2) return p.wire.fail(0x1f,3,0,12);
        const int16_t good[]={0x0123,0x2001,2,3,4,5};
        std::memcpy(v,good,sizeof(good));
        if (p.tick==1 && n==1) { // удалён байт 0x23, в конец добавлен 0
            int16_t shifted[]={0x0120,0x0100,0x0200,0x0300,0x0400,0x0500};
            std::memcpy(v,shifted,sizeof(shifted));
        }
        if (p.tick==3 && n==1) ++v[5]; // обычное обновление
        if (p.tick==4) v[5]+=n;
        return true;
    }
};
}
int main(int argc,char** argv) {
    if (argc!=2) return 1;
    const bool spi=argv[1][0]=='S';
    Header h{0x31304954,spi?4000000u:400000u,slots,1,10000};
    Series series;
    Counter counter;
    uint32_t crc=0;
    auto write=[&](void* data,size_t n) {
        crc=crc32(crc,static_cast<Bytef*>(data),n);
        std::fwrite(data,1,n,stdout);
    };
    write(&h,sizeof(h));
    for (unsigned i=0;i<slots;++i) {
        RowData r{};
        Device device{counter,r.pulse,spi,0};
        t=h.origin+i*period+(i==9?60:0);
        series.measure(r,i,h.origin+i*period,device,counter,clockUs);
        write(&r,sizeof(r));
    }
    std::fwrite(&crc,1,4,stdout);
}
