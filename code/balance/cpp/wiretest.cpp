// Проверка общей разводки SPI / I²C. Только IMU, UART и таймер.
#include <Arduino.h>
#include <Wire.h>
#include <esp_timer.h>
#include <esp_rom_crc.h>
#include "guard.hpp"
#include "wire_probe.hpp"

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
bool discover() {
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
struct Row {
    int16_t v[6];
    uint32_t late;
    uint16_t cost;
    uint8_t status,flags;
};
static_assert(sizeof(Row)==20,"layout");
constexpr int count=10000;
Row* rows;
void run(unsigned hz) {
    if (!rows || Wire.getClock()!=hz || !discover() || !init()) {
        Serial.println("ERROR init");
        return;
    }
    Serial.printf("READY %u\n",unsigned(Wire.getClock()));
    Serial.flush();
    const int16_t* prev=nullptr;
    auto start=esp_timer_get_time()+5000;
    for (int i=0;i<count;++i) {
        auto due=start+5000LL*i;
        if (due-esp_timer_get_time()>2000) delay(1);
        while (esp_timer_get_time()<due) {}
        auto t=esp_timer_get_time();
        Row& r=rows[i];
        r={};
        r.late=t-due;
        uint8_t b[12];
        if (!readBytes(0x2d,&r.status,1)) r.flags|=16;
        if (!(r.status&8)) r.flags|=8;
        if (!readBytes(0x1f,b,12)) r.flags|=32;
        else {
            for (int k=0;k<6;++k) r.v[k]=int16_t((uint16_t(b[2*k])<<8)|b[2*k+1]);
            r.flags|=imu::faults(r.v,prev);
        }
        if (!r.flags) prev=r.v;
        r.cost=std::min<int64_t>(65535,esp_timer_get_time()-t);
    }
    Serial.println("DATA");
    auto bytes=reinterpret_cast<uint8_t*>(rows);
    size_t size=sizeof(Row)*count;
    uint32_t crc=esp_rom_crc32_le(0,bytes,size);
    Serial.write(bytes,size);
    Serial.printf("CRC %08X\n",unsigned(crc));
}
}
void setup() {
    Serial.begin(115200);
    pinMode(cs,INPUT_PULLUP);
    pinMode(ad0,INPUT_PULLUP);
    pinMode(sda,INPUT_PULLUP);
    pinMode(scl,INPUT_PULLUP);
    delay(100);
    rows=(Row*)ps_malloc(count*sizeof(Row));
}
void loop() {
    delay(5);
    int op=Serial.read();
    if (op=='D') {
        probe::scan(sda,scl,ad0);
        probe::resetSensor();
        probe::scan(sda,scl,ad0);
        Serial.println("END");
        return;
    }
    if (op!='?' && op!='1' && op!='4') return;
    Serial.printf("CS AD0 SDA SCL %d %d %d %d\n",digitalRead(cs),digitalRead(ad0),digitalRead(sda),digitalRead(scl));
    if (!digitalRead(cs) || !digitalRead(sda) || !digitalRead(scl) ||
        !Wire.begin(sda,scl,op=='4'?400000:100000)) {
        Serial.println("ERROR pins");
        return;
    }
    Wire.setTimeOut(5);
    if (op=='?') Serial.println(discover()?"FOUND":"NOT FOUND");
    else run(op=='1'?100000:400000);
    Wire.end();
}
