#pragma once
#include "icm.hpp"
#include "guard.hpp"

namespace fifo {
// ICM-42688-P, банк 0, пакет 3 из DS-000347 (16 байт).
struct Meta {
    uint16_t timestamp;
    uint8_t header, rejected, age, headers, jumps, timing;
};
static_assert(sizeof(Meta)==8,"FIFO metadata");

static bool bytewise=false;
inline void read(uint8_t addr,uint8_t* result,unsigned size) {
    // Не более трёх пакетов за одну транзакцию, включая адрес до 49 байт.
    alignas(4) uint8_t tx[52]={uint8_t(addr|0x80)},rx[52]={};
    SPI.beginTransaction(SPISettings(icm::clockHz,MSBFIRST,SPI_MODE3));
    digitalWrite(icm::cs,LOW);
    if (bytewise) {
        SPI.transfer(tx[0]);
        for (unsigned i=1;i<=size;++i) rx[i]=SPI.transfer(0);
    } else SPI.transferBytes(tx,rx,size+1);
    digitalWrite(icm::cs,HIGH);
    SPI.endTransaction();
    memcpy(result,rx+1,size);
}

inline void flush() {
    icm::transfer(0x4b,2);
    delayMicroseconds(20);
}

inline bool start() {
    icm::transfer(0x5f,0x07); // accel, gyro, температура, 16 бит
    icm::transfer(0x16,0x40); // stream
    delay(10);
    if (icm::readReg(0x5f)!=7 || icm::readReg(0x16)!=0x40 ||
        (icm::readReg(0x4c)&0x70)!=0x30) return false;
    return true;
}

struct State {
    int batch=3;
    int16_t prev[6]={};
    bool havePrev=false, haveTime=false;
    uint16_t lastTime=0;
    unsigned skipped=0;

    template<class Row>
    void measure(Row& r,Meta& meta,int64_t due) {
        if (due-esp_timer_get_time()>2000) delay(1);
        while (esp_timer_get_time()<due) {}
        int64_t t=esp_timer_get_time();
        r={};
        meta={};
        meta.age=255;
        r.late=t-due;
        uint8_t buf[48];
        read(0x2d,buf,3); // INT_STATUS, FIFO_COUNTH, FIFO_COUNTL
        unsigned bytes=(unsigned(buf[1])<<8)|buf[2];
        if ((buf[0]&2) || bytes%16 || bytes>16*15) {
            r.flags|=128;
            flush();
            haveTime=false;
        } else if (!bytes) {
            r.flags|=8;
        } else {
            r.reads=bytes/16;
            for (int base=0;base<r.reads;base+=batch) {
                int n=std::min(batch,r.reads-base);
                read(0x30,buf,n*16);
                for (int j=0;j<n;++j) {
                    const uint8_t* p=buf+16*j;
                    meta.header=p[0];
                    meta.timestamp=(uint16_t(p[14])<<8)|p[15];
                    for (int k=0;k<6;++k)
                        r.first[k]=int16_t((uint16_t(p[1+2*k])<<8)|p[2+2*k]);
                    bool header=(p[0]&0xfc)==0x68;
                    uint16_t delta=uint16_t(meta.timestamp-lastTime);
                    if (haveTime && (delta<800 || delta>1200)) {
                        ++meta.timing;
                        r.flags|=16; // диагностический признак, включая пропуски
                    }
                    lastTime=meta.timestamp;
                    haveTime=header;
                    if (!header) { ++meta.headers; r.flags|=64; }
                    unsigned bad=imu::faults(r.first,havePrev?prev:nullptr);
                    if (bad) ++meta.jumps;
                    r.flags|=bad;
                    if (!header || bad) { ++meta.rejected; continue; }
                    memcpy(prev,r.first,12);
                    memcpy(r.last,r.first,12);
                    havePrev=true;
                    meta.age=r.reads-1-base-j;
                }
            }
        }
        if (meta.age==255) {
            r.flags|=32;
            if (++skipped>=3) havePrev=false;
        } else skipped=0;
        r.spi=std::min<int64_t>(65535,esp_timer_get_time()-t);
    }
};
}
