// I²C на прежних выводах SPI. Кадр совместим с stream_read.py.
#include <Arduino.h>
#include <esp_timer.h>
#include <esp_rom_crc.h>
#include "guard.hpp"
#include "wire_imu.hpp"

namespace {
struct Row {
    uint32_t magic,index;
    int16_t first[6],last[6];
    uint32_t late;
    uint16_t cost;
    uint8_t reads,flags;
    uint32_t crc;
};
static_assert(sizeof(Row)==44,"frame size");
constexpr unsigned count=100000;
Row* rows;
unsigned saved=0;

void sendRow(unsigned i) {
    Serial.write(reinterpret_cast<const uint8_t*>(&rows[i]),sizeof(Row));
}
bool burst(int16_t* v) {
    uint8_t b[12];
    if (!readBytes(0x1f,b,12)) return false;
    for (int j=0;j<6;++j) v[j]=int16_t((uint16_t(b[2*j])<<8)|b[2*j+1]);
    return true;
}
void capture() {
    if (!rows || !digitalRead(cs) || !Wire.begin(sda,scl,400000)) {
        Serial.println("ERROR pins/memory");
        return;
    }
    Wire.setTimeOut(5);
    if (Wire.getClock()!=400000 || !discover() || !init()) {
        Serial.println("ERROR init");
        Wire.end();
        return;
    }
    Serial.println("READY 100000 I2C");
    Serial.flush();
    const int16_t* good=nullptr;
    unsigned skipped=0;
    saved=0;
    auto start=esp_timer_get_time()+5000;
    for (unsigned i=0;i<count;++i) {
        auto due=start+5000LL*i;
        if (due-esp_timer_get_time()>2000) delay(1);
        while (esp_timer_get_time()<due) {}
        auto t=esp_timer_get_time();
        Row& r=rows[i];
        r={};
        r.late=t-due;
        uint8_t status=0;
        if (!readBytes(0x2d,&status,1)) r.flags|=64;
        if (!(status&8)) r.flags|=8;
        int16_t prev[6];
        bool valid=false;
        r.reads=1;
        if (!burst(r.first)) r.flags|=128;
        memcpy(prev,r.first,12);
        for (unsigned n=2;n<=7 && !(r.flags&192);++n) {
            r.reads=n;
            if (!burst(r.last)) { r.flags|=128; break; }
            if (!memcmp(prev,r.last,12)) {
                unsigned bad=imu::faults(r.last,good);
                r.flags|=bad;
                if (!bad) { valid=true; break; }
            } else r.flags|=16;
            memcpy(prev,r.last,12);
        }
        if (!valid || (r.flags&8)) {
            r.flags|=32;
            if (++skipped>=3) good=nullptr;
        } else {
            good=r.last;
            skipped=0;
        }
        r.cost=std::min<int64_t>(65535,esp_timer_get_time()-t);
        r.magic=0x534d5549;
        r.index=i;
        r.crc=esp_rom_crc32_le(0,reinterpret_cast<uint8_t*>(&r),40);
        ++saved;
        sendRow(i);
    }
    Serial.println("DONE");
    Wire.end();
}
}
void setup() {
    for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
    Serial.setTxBufferSize(4096);
    Serial.begin(115200);
    rows=(Row*)ps_malloc(count*sizeof(Row));
}
void loop() {
    delay(1);
    int op=Serial.read();
    if (op=='W') capture();
    if (op=='Q') {
        long i=Serial.parseInt();
        if (i>=0 && unsigned(i)<saved) sendRow(i);
    }
}
