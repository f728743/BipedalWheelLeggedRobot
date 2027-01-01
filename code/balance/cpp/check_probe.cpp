#include "wheel_probe.hpp"
#include <cassert>
#include <cstdio>
#include <limits>
#include <initializer_list>

using wheel::Probe;
using wheel::Phase;

void beat(Probe& probe,unsigned t,unsigned node=1,uint32_t state=1,uint32_t error=0) {
    uint32_t words[]={error,state};
    probe.receive(t,32*node+1,false,false,8,reinterpret_cast<uint8_t*>(words));
}

Probe ready() {
    Probe p(1);
    for (unsigned i=1;i<=3;++i) {
        beat(p,100000*i);
        if (i<3) assert(!p.takeRequest(100000*i));
    }
    return p;
}

int main() {
    for (unsigned node : {0u,3u,63u}) {
        Probe p(node);
        assert(!p.running() && !p.takeRequest(0));
    }
    for (unsigned node : {1u,2u}) {
        Probe p(node);
        beat(p,1,node,8);
        assert(!p.running() && p.state==8 && !p.takeRequest(2));
        beat(p,100001,node);
        assert(!p.running());
    }
    Probe p=ready();
    beat(p,400000,1,1,0x40000);
    assert(!p.takeRequest(400000) && p.error==0x40000);
    p=ready();
    beat(p,300100,2);
    assert(!p.running() && !p.takeRequest(300101));
    p=ready();
    beat(p,300100);
    assert(!p.running());
    p=ready();
    assert(!p.takeRequest(305001) && !p.running());
    p=ready();
    p.check(420001);
    assert(!p.running());
    p=ready();
    p.fail("twai");
    assert(!p.takeRequest(300000));
    float pair[]={-1.25f,0.5f};
    const auto* data=reinterpret_cast<uint8_t*>(pair);
    p=ready();
    p.receive(300001,41,false,false,8,data);
    assert(!p.running());
    for (int scenario=0;scenario<10;++scenario) {
        p=ready();
        beat(p,300100,63);
        assert(p.virtualBeats==1 && p.takeRequest(300200)==0x29);
        assert(!p.takeRequest(300201));
        pair[0]=scenario==5?std::numeric_limits<float>::quiet_NaN():-1.25f;
        p.receive(scenario==1?310201:301000,scenario==2?73:41,scenario==3,
                  scenario==4,scenario==6?7:8,data);
        if (scenario==7) p.check(420001);
        else if (scenario==8) beat(p,400000,1,8);
        else if (scenario==9) p.receive(301500,41,false,false,8,data);
        else beat(p,400000);
        if (scenario==0) {
            assert(p.status()==Phase::Done && p.elapsed==800);
            assert(p.turns==-1.25f && p.speed==.5f);
        } else assert(p.status()==Phase::Failed);
        assert(!p.takeRequest(400000));
    }
    std::puts("Проверки запроса энкодера и блокировок пройдены");
}
