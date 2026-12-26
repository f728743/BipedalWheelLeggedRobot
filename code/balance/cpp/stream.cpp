// Автономный сбор без CAN. Копии строк остаются в PSRAM до сброса.
#include "icm.hpp"
#include "guard.hpp"
#ifdef MEASURE_TILT
#include "response.hpp"
#include <new>
#endif
#include <esp_timer.h>
#include <esp_rom_crc.h>

namespace {
using namespace icm;
struct Row {
    int16_t first[6],last[6];
    uint32_t late;
    uint16_t spi;
    uint8_t reads,flags;
};
static_assert(sizeof(Row)==32,"wire layout");
constexpr unsigned count=100000;
Row* rows;
unsigned saved=0;

void sendRow(unsigned i) {
    uint32_t header[]={0x534d5549,i};
    uint32_t crc=esp_rom_crc32_le(0,(uint8_t*)header,8);
    crc=esp_rom_crc32_le(crc,(uint8_t*)&rows[i],sizeof(Row));
    Serial.write((uint8_t*)header,8);
    Serial.write((uint8_t*)&rows[i],sizeof(Row));
    Serial.write((uint8_t*)&crc,4);
}

void measure(Row& r,int64_t due,const int16_t*& lastGood,unsigned& skipped) {
    if (due-esp_timer_get_time()>2000) delay(1);
    while (esp_timer_get_time()<due) {}
    int64_t t=esp_timer_get_time();
    r={};
    r.late=t-due;
    if (!(readReg(0x2d)&8)) r.flags|=8;
    int16_t prev[6];
    burst(r.first);
    memcpy(prev,r.first,12);
    bool valid=false;
    for (int n=2;n<=7;++n) {
        burst(r.last);
        r.reads=n;
        if (memcmp(prev,r.last,12)==0) {
            unsigned bad=imu::faults(r.last,lastGood);
            r.flags|=bad;
            if (!bad) { valid=true; break; }
        } else r.flags|=16;
        memcpy(prev,r.last,12);
    }
    if (!valid || (r.flags&8)) {
        r.flags|=32;
        if (++skipped>=3) lastGood=nullptr;
    } else {
        lastGood=r.last;
        skipped=0;
    }
    r.spi=std::min<int64_t>(65535,esp_timer_get_time()-t);
}

#ifdef MEASURE_TILT
// Отдельный короткий прогон с тремя виртуальными регуляторами.
void compare() {
    if (!rows || !initSensor()) { Serial.println("ERROR init"); return; }
    static constexpr int n=3000;
    struct Record {
        Row packet;
        imu::Response result;
        uint32_t cost;
    };
    Record* log=(Record*)ps_malloc(sizeof(Record)*n);
    if (!log) { Serial.println("ERROR memory"); return; }
    static imu::Comparison ctrl;
    ctrl.~Comparison();
    new (&ctrl) imu::Comparison();
    const int16_t* lastGood=nullptr;
    unsigned skipped=0;
    int64_t start=esp_timer_get_time()+5000;
    for (int i=0;i<n;++i) {
        Row& r=log[i].packet;
        const int64_t due=start+5000LL*i;
        measure(r,due,lastGood,skipped);
        if (ctrl.step(r.first,r.last,!(r.flags&32),log[i].result)==imu::Comparison::Refused) {
            Serial.printf("ERROR rejected %d flags=%u\n",i,r.flags);
            free(log);
            return;
        }
        log[i].cost=esp_timer_get_time()-due-r.late;
    }
    Serial.println("TILT");
    for (int i=0;i<n;++i) {
        const auto& r=log[i];
        Serial.write((const uint8_t*)&r.packet,sizeof(Row));
        Serial.write((const uint8_t*)&r.result,sizeof(imu::Response));
        Serial.write((const uint8_t*)&r.cost,4);
        uint32_t crc=esp_rom_crc32_le(0,(const uint8_t*)&r.packet,sizeof(Row));
        crc=esp_rom_crc32_le(crc,(const uint8_t*)&r.result,sizeof(imu::Response));
        crc=esp_rom_crc32_le(crc,(const uint8_t*)&r.cost,4);
        Serial.write((const uint8_t*)&crc,4);
    }
    free(log);
    Serial.println("DONE");
}
#endif

void capture() {
    if (!rows || !initSensor()) { Serial.println("ERROR init"); return; }
    Serial.println("READY 100000");
    Serial.flush();
    saved=0;
    const int16_t* lastGood=nullptr;
    unsigned skipped=0;
    int64_t start=esp_timer_get_time()+5000;
    for (unsigned i=0;i<count;++i) {
        const int64_t due=start+5000LL*i;
        measure(rows[i],due,lastGood,skipped);
        ++saved;
        sendRow(i);
    }
    Serial.println("DONE");
}
}
void setup() {
    Serial.setTxBufferSize(4096);
    Serial.begin(115200);
    pinMode(cs,OUTPUT);
    digitalWrite(cs,HIGH);
    SPI.begin(12,13,11,cs);
    rows=(Row*)ps_malloc(count*sizeof(Row));
}
void loop() {
    delay(1);
    int op=Serial.read();
#ifdef MEASURE_TILT
    if (op=='T') compare();
#endif
    if (op=='S') capture();
    if (op=='Q') {
        long i=Serial.parseInt();
        if (i>=0 && unsigned(i)<saved) sendRow(i);
    }
}
