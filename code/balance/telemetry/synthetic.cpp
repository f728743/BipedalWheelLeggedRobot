// Тот же регистратор и формат, виртуальные часы и подмена на границе I²C/TWAI.
#include "recorder.hpp"
#include "can_events.hpp"
#include <chrono>
#include <cstdio>
#include <string>
#include <vector>
#include <zlib.h>

using namespace telemetry;
namespace {
constexpr uint64_t origin=(1ULL<<32)-1000000;
constexpr unsigned injection=420;
uint32_t checksum(const void* data,size_t n) {
    return crc32(0,static_cast<const Bytef*>(data),n);
}

struct Sim {
    std::string mode;
    unsigned tick;
    Can can;
    uint64_t start;
    Events* events;

    bool fault(const char* type) const { return tick==injection && mode==type; }
    bool status(uint8_t& value) {
        value=fault("ready")?0:8;
        return !fault("imu") && !fault("tc-near") && !fault("tc-far");
    }
    bool burst(int16_t* v) {
        v[0]=0;
        v[1]=8192;
        v[2]=tick<400?0:-714;
        v[3]=tick<400?30:161;
        v[4]=-10;
        v[5]=40;
        if (fault("jump")) v[2]=3000;
        if (mode=="zero") { v[0]=8192; v[1]=0; }
        return true;
    }

    uint64_t snapshot(Can& out) {
        // Пропуски задаём независимо по источникам, активность ID 63 не помогает.
        uint8_t hb[8]={0,0,0,0,1,0,0,0};
        if (events) {
            auto push=[&](unsigned node,int dt) {
                can.receive(node*32+1,false,false,8,hb,start+dt);
                events->receive(node*32+1,false,false,8,hb,start+dt);
            };
            if (mode=="tc-near" || mode=="tc-far") {
                const int offset=int(phaseOrigin(0,mode=="tc-near"));
                if (!tick) push(1,-offset);
                if (tick%20==0) {
                    push(1,99750-offset);
                    push(2,100000-offset);
                }
            } else if (tick%20==0) {
                push(1,100); push(2,340); push(63,580);
                hb[0]=4;
                push(63,820);
                if (tick%80==0) ++can.busErrors;
            }
            if (mode=="tc-full") {
                for (unsigned j=0;j<21;++j) events->receive(18,true,true,8,hb,start+900+25*j);
            }
            events->snapshot();
            out=can;
            return start+1520;
        }
        can.receive(63*32+1,false,false,8,hb,start);
        for (unsigned node=1;node<=4;++node) {
            unsigned base=node*32;
            uint64_t rx=start+node*100;
            if (tick%20==0 && !(mode=="heartbeat" && node==3 && tick>=420 && tick<480)) {
                if (fault("axis") && node==2) {
                    hb[2]=4;
                    can.receive(base+1,false,false,8,hb,rx-50);
                    hb[2]=0;
                }
                can.receive(base+1,false,false,8,hb,rx);
            }
            if (tick%10==0 && mode!="optional") {
                float iq[2]={.25f*node,-.5f}, bus[2]={22.2f,1.5f};
                can.receive(base+0x14,false,false,8,reinterpret_cast<uint8_t*>(iq),rx+500);
                can.receive(base+0x17,false,false,8,reinterpret_cast<uint8_t*>(bus),rx+750);
            }
            if (node>2 || (node==2 && tick%2) || mode=="missing" ||
                (node==1 && mode=="encoder" && tick>=420 && tick<424)) continue;
            const float sign=node==1?1:-1;
            float values[2]={sign*(tick*.01f+2.f),sign*2.f};
            if (fault("nan") && node==1) values[0]=NAN;
            auto p=reinterpret_cast<uint8_t*>(values);
            can.receive(base+9,false,false,fault("dlc")?7:8,p,rx+1000);
            can.receive(base+9,true,false,8,p,rx+1050);
            can.receive(base+9,false,true,8,p,rx+1100);
        }
        if (fault("loss")) ++can.missed;
        can.down=fault("down");
        out=can;
        return start+1520;
    }
};

End run(const std::string& mode,Row* rows,Timing* trace=nullptr,Events* events=nullptr) {
    Recorder recorder(rows,mode=="overflow"?injection:slots,true,trace);
    Sim sim{};
    sim.mode=mode;
    sim.events=events;
    uint64_t available=0;
    while (recorder.index()<slots) {
        sim.tick=recorder.index();
        if (sim.fault("skip")) sim.tick+=2;
        sim.start=origin+uint64_t(sim.tick)*period+sim.tick%4;
        if (sim.start<available) sim.start=available;
        const unsigned times[]={0,1500,sim.fault("deadline")?5000u:1540u,
                                sim.fault("write")?5100u:sim.fault("deadline")?5010u:trace?1541u:1550u};
        unsigned n=0;
        recorder.step(origin,sim,[&]{return sim.start+times[n++];},
                      [&](Can& can){return sim.snapshot(can);},checksum);
        available=sim.start+times[3];
    }
    return recorder.finish(checksum);
}
}

int main(int argc,char** argv) {
    if (argc!=2) return 2;
    std::vector<Row> rows(slots);
    const std::string option=argv[1];
    const bool baseline=option.compare(0,3,"tb:")==0;
    const std::string mode=baseline?option.substr(3):option;
    if (baseline && (mode=="overflow" || mode=="bench")) return 2;
    if (mode=="bench") {
        using Clock=std::chrono::steady_clock;
        std::puts("pair,logging,ns_per_slot");
        for (int i=0;i<22;++i) {
            bool logging=(i%4==1 || i%4==2);
            const auto begin=Clock::now();
            End result=run("normal",logging?rows.data():nullptr);
            const auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-begin);
            if (result.faults || result.saved!=(logging?slots:0)) return 1;
            if (i>=2) std::printf("%d,%d,%.2f\n",i/2,int(logging),double(ns.count())/slots);
        }
        return 0;
    }
    if (!baseline && (mode=="tc" || mode=="tc-full" || mode=="tc-near" || mode=="tc-far")) {
        std::vector<uint8_t> data(slots*sizeof(Row)+sizeof(End)+extraBytes);
        Events events(reinterpret_cast<RxEvent*>(data.data()+slots*sizeof(Row)+sizeof(End)));
        End result=run(mode,rows.data(),nullptr,&events);
        const size_t n=result.saved*sizeof(Row);

        std::memcpy(data.data(),rows.data(),n);
        std::memcpy(data.data()+n,&result,sizeof(result));
        const size_t bytes=events.append(data.data(),n+sizeof(result),checksum);
        return std::fwrite(data.data(),1,bytes,stdout)==bytes?0:1;
    }
    const std::string modes=" normal imu ready jump zero deadline write skip loss down dlc nan axis heartbeat encoder missing optional overflow ";
    if (modes.find(" "+mode+" ")==std::string::npos) return 2;
    if (baseline) {
        std::vector<Timing> trace(slots);
        End result=run(mode,nullptr,trace.data());
        uint32_t crc=checksum(trace.data(),slots*sizeof(Timing));
        return std::fwrite(trace.data(),sizeof(Timing),slots,stdout)==slots &&
               std::fwrite(&crc,sizeof(crc),1,stdout)==1 &&
               std::fwrite(&result,sizeof(result),1,stdout)==1 ? 0:1;
    }
    End result=run(mode,rows.data());
    return std::fwrite(rows.data(),sizeof(Row),result.saved,stdout)==result.saved &&
           std::fwrite(&result,sizeof(result),1,stdout)==1 ? 0:1;
}
