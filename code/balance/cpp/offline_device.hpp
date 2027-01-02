#pragma once
#include <esp_partition.h>
#include <esp_ota_ops.h>
#include "offline_log.hpp"

namespace offline {
#ifdef TI1_IDLE
constexpr bool idle=true;
constexpr const char* profile="TI1A";
#else
constexpr bool idle=false;
constexpr const char* profile="TI1F";
#endif
class Flash {
    const esp_partition_t* part=nullptr;
public:
    bool begin() {
        const auto* running=esp_ota_get_running_partition();
        const auto* boot=esp_ota_get_boot_partition();
        part=esp_partition_find_first(ESP_PARTITION_TYPE_APP,ESP_PARTITION_SUBTYPE_APP_OTA_1,"app1");
        return running && boot && running->address==0x10000 && boot->address==running->address &&
               running->size==0x200000 && part && !part->encrypted &&
               part->address==0x210000 && part->size==0x200000;
    }
    size_t size() const { return part->size; }
    bool read(size_t offset,void* data,size_t n) {
        return esp_partition_read(part,offset,data,n)==ESP_OK;
    }
    bool write(size_t offset,const void* data,size_t n) {
        if (!writable(idle,offset,n)) return false;
        const auto* src=static_cast<const uint8_t*>(data);
        for (size_t pos=0;pos<n;pos+=chunk) {
            if (esp_partition_write(part,offset+pos,src+pos,std::min(chunk,n-pos))!=ESP_OK) return false;
            delay(1);
        }
        return true;
    }
};
}
