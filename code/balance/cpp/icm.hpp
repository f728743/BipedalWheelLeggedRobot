#pragma once
#include <Arduino.h>
#include <SPI.h>
namespace icm {
constexpr int cs=10;
static uint32_t clockHz=4000000;
uint8_t transfer(uint8_t addr,uint8_t value=0) {
    SPI.beginTransaction(SPISettings(clockHz,MSBFIRST,SPI_MODE3));
    digitalWrite(cs,LOW);
    SPI.transfer(addr);
    uint8_t result=SPI.transfer(value);
    digitalWrite(cs,HIGH);
    SPI.endTransaction();
    return result;
}
uint8_t readReg(uint8_t addr) { return transfer(addr|0x80); }

bool initSensor() {
    if (readReg(0x75)!=0x47) return false;
    transfer(0x11,1);
    delay(10);
    transfer(0x4f,0x66); // ±250 °/с, 1 кГц
    transfer(0x50,0x46); // ±4 g, 1 кГц
    transfer(0x4e,0x0f);
    delay(500);
    return readReg(0x75)==0x47 && readReg(0x4f)==0x66 &&
           readReg(0x50)==0x46 && readReg(0x4e)==0x0f;
}

void burst(int16_t* values) {
    SPI.beginTransaction(SPISettings(clockHz,MSBFIRST,SPI_MODE3));
    digitalWrite(cs,LOW);
    alignas(4) uint8_t tx[16]={0x9f},rx[16]={};
    SPI.transferBytes(tx,rx,13);
    digitalWrite(cs,HIGH);
    SPI.endTransaction();
    for (int i=0;i<6;++i)
        values[i]=int16_t((uint16_t(rx[2*i+1])<<8)|rx[2*i+2]);
}

}
