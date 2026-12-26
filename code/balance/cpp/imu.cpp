// Стенд USB + SPI. Выход регулятора поступает только в журнал.
#include "force.hpp"
#include <Arduino.h>
#include <SPI.h>
#include <esp_timer.h>
#include <cmath>

#include "icm.hpp"
namespace {
using namespace icm;
constexpr int zero=400, ticks=3000;
constexpr double rad=3.141592653589793/180.;
struct Row {
    int16_t raw[6];
    int reads;
    int32_t late,spi,cost;
    float angle,rate,command;
};
Row rows[ticks];

bool sample(Row& r) {
    if (!(readReg(0x2d)&8)) return false;
    int16_t previous[6];
    burst(previous);
    for (r.reads=2;r.reads<=5;++r.reads) {
        burst(r.raw);
        if (memcmp(previous,r.raw,sizeof(previous))==0) {
            for (auto v:r.raw) if (v==INT16_MIN) return false;
            return true;
        }
        memcpy(previous,r.raw,sizeof(previous));
    }
    return false;
}

void capture() {
    if (!initSensor()) {
        Serial.printf("ERROR init WHO=%02x\n",readReg(0x75));
        return;
    }
    balance::Force ctrl(balance::Pack::Tattu,balance::Input::Encoder);
    balance::Backup backup(balance::Pack::Tattu,balance::Input::Encoder);
    double base[6]={};
    int axis=0;
    int64_t start=esp_timer_get_time()+5000;
    for (int i=0;i<ticks;++i) {
        const int64_t due=start+5000LL*i;
        if (due-esp_timer_get_time()>2000) delay(1);
        while (esp_timer_get_time()<due) {}
        const int64_t t=esp_timer_get_time();
        Row& r=rows[i];
        if (!sample(r)) { Serial.printf("ERROR sample %d\n",i); return; }
        const int64_t after=esp_timer_get_time();
        r.late=t-due;
        r.spi=after-t;
        if (i<zero) {
            for (int k=0;k<6;++k) base[k]+=double(r.raw[k])/zero;
            if (i==zero-1) {
                // Наиболее перпендикулярная тяжести ось датчика.
                for (int k=1;k<3;++k)
                    if (std::abs(base[k])<std::abs(base[axis])) axis=k;
            }
        } else {
            int a=(axis+1)%3,b=(axis+2)%3;
            double p=std::atan2(base[b]*r.raw[a]-base[a]*r.raw[b],
                                base[a]*r.raw[a]+base[b]*r.raw[b]);
            double w=(r.raw[axis+3]-base[axis+3])*250./32768.*rad;
            balance::Measurement s{0,p,0,w,2};
            balance::Output out;
            if (!ctrl.update(s,.096,out)) { Serial.println("ERROR control"); return; }
            r.command=backup.update(true,out.torque,s,.096);
            r.angle=p;
            r.rate=w;
        }
        r.cost=esp_timer_get_time()-t;
    }
    Serial.printf("ICM 47 axis=%d\n",axis);
    Serial.println("tick,ax,ay,az,gx,gy,gz,late_us,spi_us,total_us,angle_rad,rate_rad_s,cmd_Nm,reads");
    for (int i=0;i<ticks;++i) {
        const Row& r=rows[i];
        Serial.printf("%d",i);
        for (auto v:r.raw) Serial.printf(",%d",int(v));
        Serial.printf(",%ld,%ld,%ld,%.8g,%.8g,%.8g,%d\n",long(r.late),long(r.spi),
                      long(r.cost),r.angle,r.rate,r.command,r.reads);
    }
    Serial.println("DONE");
}
}
void setup() {
    Serial.begin(115200);
    pinMode(cs,OUTPUT);
    digitalWrite(cs,HIGH);
    SPI.begin(12,13,11,cs);
}
void loop() {
    delay(10);
    if (Serial.read()=='I') capture();
}
