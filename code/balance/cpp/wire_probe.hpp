#pragma once
#include "icm.hpp"
namespace probe {
// Программный I²C, только открытый сток. Длинные паузы для слабых подтяжек.
inline void drive(int pin,int level) {
    digitalWrite(pin,level);
    delayMicroseconds(30);
}
inline bool clockBit(int sda,int scl,int value) {
    drive(sda,value);
    drive(scl,HIGH);
    bool result=digitalRead(sda);
    drive(scl,LOW);
    return result;
}
inline bool send(int sda,int scl,int byte) {
    for (int mask=128;mask;mask>>=1) clockBit(sda,scl,(byte&mask)?HIGH:LOW);
    return !clockBit(sda,scl,HIGH);
}
inline void start(int sda,int scl) {
    drive(sda,HIGH); drive(scl,HIGH); drive(sda,LOW); drive(scl,LOW);
}
inline void scan(int sda,int scl,int ad0) {
    pinMode(sda,OUTPUT_OPEN_DRAIN|PULLUP);
    pinMode(scl,OUTPUT_OPEN_DRAIN|PULLUP);
    drive(sda,HIGH); drive(scl,HIGH);
    for (auto pull : {INPUT_PULLUP,INPUT_PULLDOWN}) {
        pinMode(ad0,pull);
        delay(10);
        for (int a : {0x68,0x69}) {
            Serial.printf("AD0=%d idle=%d%d %02X ",digitalRead(ad0),digitalRead(sda),digitalRead(scl),a);
            start(sda,scl);
            bool ack=send(sda,scl,a*2);
            int id=-1;
            if (ack && send(sda,scl,0x75)) {
                start(sda,scl);
                if (send(sda,scl,a*2+1)) {
                    id=0;
                    for (int i=0;i<8;++i) id=id*2+clockBit(sda,scl,HIGH);
                    clockBit(sda,scl,HIGH);
                }
            }
            drive(sda,LOW); drive(scl,HIGH); drive(sda,HIGH);
            Serial.printf("ack=%d id=%X\n",ack,id);
        }
    }
    pinMode(sda,INPUT_PULLUP);
    pinMode(scl,INPUT_PULLUP);
    pinMode(ad0,INPUT_PULLUP);
}
inline void resetSensor() {
    pinMode(icm::cs,OUTPUT);
    digitalWrite(icm::cs,HIGH);
    SPI.begin(12,13,11,icm::cs);
    delay(10);
    auto id=icm::readReg(0x75);
    Serial.printf("SPI WHO=%02X INTF_CONFIG0=%02X\n",id,icm::readReg(0x4c));
    if (id==0x47 && icm::readReg(0x75)==0x47) icm::transfer(0x11,1);
    SPI.end();
    pinMode(icm::cs,INPUT_PULLUP);
    delay(100);
}
}
