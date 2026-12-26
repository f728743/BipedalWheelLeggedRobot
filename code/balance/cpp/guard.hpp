#pragma once
#include <cstdint>
#include <cstdlib>

namespace imu {
// Пределы для ручного наклона около вертикали, не для движения по трассе.
inline unsigned faults(const int16_t* v, const int16_t* previous) {
    unsigned flags=0;
    int64_t norm=0;
    for (int j=0;j<6;++j) {
        if (v[j]==INT16_MIN) flags|=1;
        if (j<3) norm+=int64_t(v[j])*v[j];
        if (previous && std::abs(int(v[j])-previous[j])>(j<3?2048:5243))
            flags|=4;
    }
    if (norm<4096LL*4096 || norm>12288LL*12288) flags|=2;
    return flags;
}
}
