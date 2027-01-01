// Проверка TP1 без оборудования. События CAN и спады RX задаются раздельно.
#include "pulse_log.hpp"
#include "can_events.hpp"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <zlib.h>

using namespace telemetry;
namespace {
constexpr uint64_t origin=(1ULL<<32)-1000000;
uint32_t checksum(const void* data,size_t n) {
    return crc32(0,static_cast<const Bytef*>(data),n);
}

struct Sim {
    uint64_t time=origin;
    unsigned tick=0, attempt=0, reg=0;
    bool quiet=false, gaps=false;
    Can can{};

    // Условный поток. Каждые 400 мс активны первые 20 тактов подряд.
    // Дальше три такта с одиночными группами, включая одну после окна.
    uint16_t sample(uint64_t& stamp) {
        stamp=time;
        if (quiet) return 0;
        if (gaps && tick==300) return unavailable;
        const auto us=stamp-origin;
        const auto i=(us/period)%80;
        const unsigned dt=us%period;
        const unsigned dense=unsigned(us/(80*period))*4000+std::min(unsigned(i)*200+dt/25,4000u);
        const unsigned sparse=unsigned(us/(80*period))*60+
            20*(int(i>20 || (i==20 && dt>=100))+int(i>40 || (i==40 && dt>=1700))+
                int(i>60 || (i==60 && dt>=3000)));
        return (pulseLimit-5+dense+sparse)%pulseLimit;
    }

    void beginTransmission(uint8_t) {}
    size_t write(uint8_t r) {
        reg=r;
        if (r==0x2d) attempt=0;
        else ++attempt;
        return !quiet && tick==1 && !attempt?0:1;
    }
    uint8_t endTransmission(bool) { return !quiet && tick==2 && attempt==1?4:0; }
    size_t requestFrom(uint8_t,size_t n) {
        time+=reg==0x2d?120:490;
        if (gaps && tick==200 && !attempt) time+=1100;
        if (!quiet && ((tick==3 && !attempt) || (tick==40 && attempt==2))) return 0;
        return n;
    }
    size_t readBytes(uint8_t* out,size_t n) {
        if (!quiet && tick==4 && attempt==2) return n-1;
        std::memset(out,0,n);
        if (!attempt) *out=!quiet && tick==30?0:8;
        else out[2]=32;
        return n;
    }

    uint64_t snapshot(Can& out,Events& events,bool listen) {
        if (!listen) std::abort(); // Запрещён даже опрос состояния TWAI.
        if (tick%20==0) {
            const uint8_t hb[8]={0,0,0,0,1,0,0,0};
            const auto rx=origin+tick*period+100;
            can.receive(33,false,false,8,hb,rx);
            events.receive(33,false,false,8,hb,rx);
        }
        events.snapshot();
        out=can;
        return time;
    }
};
}

int main(int argc,char** argv) {
    if (argc!=2) return 2;
    const std::string mode=argv[1];
    const bool listen=mode=="listen";
    Sim sim;
    sim.quiet=mode=="quiet";
    sim.gaps=mode=="gaps";
    if (!listen && !sim.quiet && !sim.gaps && mode!="off") return 2;
    const auto offset=slots*sizeof(Row)+sizeof(End);
    std::vector<uint8_t> data(offset+extraBytes+pulseBytes);
    Recorder recorder(reinterpret_cast<Row*>(data.data()),slots,true);
    Events events(reinterpret_cast<RxEvent*>(data.data()+offset));
    PulseLog pulses(reinterpret_cast<Pulse*>(data.data()+offset+extraBytes),listen);
    while (recorder.index()<slots) {
        sim.tick=recorder.index();
        if (sim.gaps && sim.tick==100) sim.tick+=2;
        sim.time=origin+sim.tick*period;
        pulses.step(recorder,origin,sim,sim,[&]{return sim.time++;},
                    [&](Can& can){return sim.snapshot(can,events,listen);},checksum);
    }
    const auto end=recorder.finish(checksum);
    size_t n=end.saved*sizeof(Row);
    std::memcpy(data.data()+n,&end,sizeof(end));
    n=events.append(data.data(),n+sizeof(end),checksum);
    n=pulses.append(data.data(),n,checksum);
    return std::fwrite(data.data(),1,n,stdout)==n?0:1;
}
