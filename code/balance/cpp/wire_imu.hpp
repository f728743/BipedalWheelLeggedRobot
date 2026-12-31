#pragma once
#include <Wire.h>
namespace {
constexpr int sda=11,scl=12,cs=10,ad0=13;
uint8_t address;
bool readBytes(uint8_t reg,uint8_t* buf,size_t n) {
    Wire.beginTransmission(address);
    Wire.write(reg);
    if (Wire.endTransmission(false)!=0 || Wire.requestFrom(address,n)!=n) return false;
    return Wire.readBytes(buf,n)==n;
}
bool config(uint8_t reg,uint8_t value) {
    Wire.beginTransmission(address);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission(true)==0;
}
bool check(uint8_t reg,uint8_t expected) {
    uint8_t x;
    return readBytes(reg,&x,1) && x==expected;
}
inline bool discover() {
    unsigned matches=0;
    uint8_t device=0;
    for (uint8_t a : {0x68,0x69}) {
        address=a;
        uint8_t id=0;
        bool ok=readBytes(0x75,&id,1);
        Serial.printf("ADDR %02X ok=%d id=%02X\n",a,ok,id);
        if (ok && id==0x47) { ++matches; device=a; }
    }
    address=device;
    return matches==1 && check(0x75,0x47) && check(0x75,0x47);
}
bool init() {
    if (!config(0x11,1)) return false;
    delay(20);
    if (!check(0x75,0x47) || !config(0x4f,0x66) || !config(0x50,0x46) || !config(0x4e,15)) return false;
    delay(500);
    return check(0x4f,0x66) && check(0x50,0x46) && check(0x4e,15);
}
}

namespace {
struct Sensor {
    bool status(uint8_t& value) { return readBytes(0x2d,&value,1); }
    bool burst(int16_t* v) {
        uint8_t b[12];
        if (!readBytes(0x1f,b,12)) return false;
        for (int j=0;j<6;++j) v[j]=int16_t((uint16_t(b[2*j])<<8)|b[2*j+1]);
        return true;
    }
};
}
