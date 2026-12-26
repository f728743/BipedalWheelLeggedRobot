// Адаптер для воспроизведения на компьютере.
#include "response.hpp"
extern "C" int replay(const int16_t* data,const uint8_t* flags,int n,imu::Response* out) {
    imu::Comparison ctrl;
    for (int i=0;i<n;++i) {
        auto s=data+12*i;
        auto state=ctrl.step(s,s+6,!(flags[i]&32),out[i]);
        if (state==imu::Comparison::Refused) return i;
    }
    return n;
}
extern "C" unsigned faults_at(const int16_t* v,const int16_t* previous) {
    return imu::faults(v,previous);
}
