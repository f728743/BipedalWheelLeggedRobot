#include "offline_log.hpp"
#include "imu_compare.hpp"
#include <cassert>
#include <vector>
#include <zlib.h>

namespace {
using namespace offline;
struct Memory {
    std::vector<uint8_t> v;
    int remaining=2;
    Memory(): v(0x200000,0xff) {}
    size_t size() const { return v.size(); }
    bool read(size_t pos,void* out,size_t n) {
        if (pos+n>size()) return false;
        std::memcpy(out,v.data()+pos,n);
        return true;
    }
    bool write(size_t pos,const void* in,size_t n) {
        if (pos+n>size() || remaining--<=0) return false;
        std::memcpy(v.data()+pos,in,n);
        return true;
    }
};
uint32_t crc(const uint8_t* data,size_t n) { return crc32(0,data,n); }
}

int main() {
    Trigger key;
    assert(!key.press(1,true) && !key.press(3000,true));
    assert(!key.press(3100,false) && !key.press(3200,true) && !key.press(3300,false));
    assert(!key.press(3500,true) && !key.press(4699,true) && key.press(4700,true));
    assert(!key.press(6500,true));
    constexpr size_t n=compare_imu::bytes;
    std::vector<uint8_t> buf(n);
    auto* p=buf.data();
    Memory flash;
    Memory small;
    small.v.resize(2*stride);
    assert(!blank(small,p));
    assert(blank(flash,p));
    assert(!ready(flash,p,n,crc,true));
    assert(!writable(true,second-1,1) && !writable(false,second-1,2));
    assert(writable(true,second,2*stride) && !writable(true,second,2*stride+1));
    flash.v.back()=0;
    assert(!blank(flash,p));
    flash.v.back()=0xff;
    assert(!load(flash,'S',p,n,crc));
    for (char mode : {'S','I'}) {
        flash.remaining=2;
        std::memset(p,mode,n);
        const uint32_t sum=crc(p,n-4);
        std::memcpy(p+n-4,&sum,4);
        Memory interrupted;
        interrupted.remaining=1;
        assert(!save(interrupted,mode,p,n,crc));
        assert(!load(interrupted,mode,p,n,crc));
        assert(!blank(interrupted,p));
        std::memset(p,mode,n-4);
        assert(save(flash,mode,p,n,crc));
        assert(!blank(flash,p));
    }
    assert(load(flash,'S',p,n,crc) && p[0]=='S');
    assert(load(flash,'I',p,n,crc) && p[0]=='I');
    for (size_t i=0;i<chunk;++i) assert(flash.v[i]==0xff);
    for (size_t i=chunk+2*stride;i<flash.size();++i) assert(flash.v[i]==0xff);
    assert(ready(flash,p,n,crc,true));
    assert(!load(flash,'S',p,n,crc,true));
    auto active=flash;
    active.v.back()=0;
    assert(!ready(active,p,n,crc,true));
    active.v.back()=0xff;
    for (char mode : {'S','I'}) {
        std::memset(p,mode+1,n-4);
        const uint32_t sum=crc(p,n-4);
        std::memcpy(p+n-4,&sum,4);
        active.remaining=2;
        assert(save(active,mode,p,n,crc,true));
        assert(!ready(active,p,n,crc,true));
        assert(load(active,mode,p,n,crc,true) && p[0]==mode+1);
        assert(!std::memcmp(active.v.data(),flash.v.data(),second));
    }
    flash.v[baseOf('S')+30]^=1;
    assert(!ready(flash,p,n,crc,true));
    assert(!load(flash,'S',p,n,crc));
    flash.v[baseOf('I')+4]='S';
    assert(!load(flash,'I',p,n,crc));
}
