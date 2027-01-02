#pragma once
#include <esp_partition.h>
#include "offline_log.hpp"

namespace offline {
class Flash {
    const esp_partition_t* part=nullptr;
public:
    bool begin() {
        part=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,ESP_PARTITION_SUBTYPE_DATA_SPIFFS,"spiffs");
        return part && !part->encrypted && part->address==0xc90000 && part->size==0x360000;
    }
    size_t size() const { return part->size; }
    bool read(size_t offset,void* data,size_t n) {
        return esp_partition_read(part,offset,data,n)==ESP_OK;
    }
    bool write(size_t offset,const void* data,size_t n) {
        const auto* src=static_cast<const uint8_t*>(data);
        for (size_t pos=0;pos<n;pos+=chunk) {
            if (esp_partition_write(part,offset+pos,src+pos,std::min(chunk,n-pos))!=ESP_OK) return false;
            delay(1);
        }
        return true;
    }
};
}
