// Диагностика по USB. Внешних команд управления нет.
#include <Arduino.h>
#include <esp_timer.h>
#include <esp_rom_crc.h>
#include "wire_imu.hpp"
#include "cycle_test.hpp"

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

struct Row {
    uint32_t tag;
    int16_t v[6];
    cycle::Result out;
    uint16_t late,read,total,flags;
    uint32_t crc;
};
static_assert(offsetof(Row,crc)==48,"frame layout");
Row* rows;
unsigned saved=0;

#ifdef REST_TEMPERATURE
// Отдельный журнал, чтобы не менять размер кадра и порядок чтения шести осей.
constexpr unsigned stride=200;
static_assert(cycle::count%stride==0,"whole seconds");
int16_t temperature[cycle::count/stride];

void sampleTemperature(unsigned i) {
    uint8_t bytes[2];
    temperature[i/stride]=readBytes(0x1d,bytes,2)
        ? int16_t((uint16_t(bytes[0])<<8)|bytes[1]) : INT16_MIN;
}

void sendTemperature() {
    const auto* data=reinterpret_cast<const uint8_t*>(temperature);
    const auto crc=esp_rom_crc32_le(0,data,sizeof(temperature));
    Serial.write(data,sizeof(temperature));
    Serial.write(reinterpret_cast<const uint8_t*>(&crc),sizeof(crc));
}
#endif

void sendRow(unsigned i) {
    Serial.write(reinterpret_cast<const uint8_t*>(&rows[i]),52);
}
uint16_t us(int64_t value) {
    return std::min<int64_t>(65535,value);
}
void capture() {
    for (unsigned fault:cycle::cases) {
        if (!cycle::check(fault)) {
            Serial.printf("ERROR test %u\n",fault);
            return;
        }
    }
    Serial.println("TEST 8 OK");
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
    cycle::Cycle ctrl;
    Sensor sensor;
#ifdef REST_TEMPERATURE
    Serial.printf("READY %u REST\n",cycle::count);
#else
    Serial.printf("READY %u CYCLE\n",cycle::count);
#endif
    Serial.flush();
    saved=0;
    int64_t worst=0;
    unsigned misses=0;
    const auto start=esp_timer_get_time()+cycle::period;
    for (unsigned i=0;i<cycle::count;++i) {
        const auto due=start+int64_t(i)*cycle::period;
        if (due-esp_timer_get_time()>2000) delay(1);
        while (esp_timer_get_time()<due) {}
        auto elapsed=[due](){return esp_timer_get_time()-due;};
        auto late=elapsed();
        Row r{};
        int64_t sampled,finished;
        r.flags=ctrl.step(sensor,elapsed,r.v,r.out,sampled,finished);
        r.tag=0xc5000000u|i;
        r.late=us(late);
        r.read=us(sampled-late);
        r.total=us(finished-late);
        r.crc=esp_rom_crc32_le(0,reinterpret_cast<uint8_t*>(&r),48);
        rows[i]=r;
        ++saved;
        sendRow(i);
#ifdef REST_TEMPERATURE
        if (i%stride==0) sampleTemperature(i);
#endif
        auto end=elapsed();
        worst=std::max(worst,end);
        misses+=end>=cycle::period;
    }
    Serial.printf("DONE %lld %u\n",(long long)worst,misses);
    Wire.end();
}
}
void setup() {
    for (int pin : {cs,ad0,sda,scl}) pinMode(pin,INPUT_PULLUP);
    Serial.setTxBufferSize(4096);
    Serial.begin(115200);
    rows=(Row*)ps_malloc(cycle::count*sizeof(Row));
}
void loop() {
    delay(1);
    int op=Serial.read();
#ifdef REST_TEMPERATURE
    if (op=='R') capture();
    if (op=='J' && saved==cycle::count) sendTemperature();
#else
    if (op=='L') capture();
#endif
    if (op=='Q') {
        long i=Serial.parseInt();
        if (i>=0 && unsigned(i)<saved) sendRow(i);
    }
}
