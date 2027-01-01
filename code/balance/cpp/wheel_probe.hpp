#pragma once
#include <cstdint>
#include <cstring>
#include <cmath>

// Отдельная проверка одной Mini в IDLE. Время от запуска в мкс.
namespace wheel {
enum class Phase { Listen, Reply, Confirm, Done, Failed };

class Probe {
    unsigned node, beats=0;
    uint64_t last=0, sent=0;
    Phase phase=Phase::Listen;
    const char* reason=nullptr;

public:
    uint32_t error=0, state=0, virtualBeats=0;
    uint64_t elapsed=0;
    float turns=0, speed=0;

    explicit Probe(unsigned id): node(id) {
        if (id!=1 && id!=2) fail("node");
    }
    Phase status() const { return phase; }
    const char* failure() const { return reason; }
    bool running() const { return phase!=Phase::Failed && phase!=Phase::Done; }
    void fail(const char* why) {
        if (!reason) reason=why;
        phase=Phase::Failed;
    }

    void check(uint64_t now) {
        if (!running()) return;
        if (now>600000 || (beats && now-last>120000)) fail("heartbeat_timeout");
        if (phase==Phase::Reply && now-sent>10000) fail("reply_timeout");
    }

    void receive(uint64_t now, uint32_t id, bool extended, bool remote,
                 unsigned size, const uint8_t* bytes) {
        check(now);
        if (!running()) return;
        if (extended || remote || size!=8) return fail("format");
        if (id==63*32+1) {
            ++virtualBeats;
            return;
        }
        if (id==node*32+1) {
            std::memcpy(&error,bytes,4);
            std::memcpy(&state,bytes+4,4);
            if (error || state!=1) return fail("axis");
            if (beats && now-last<80000) return fail("heartbeat_interval");
            last=now;
            ++beats;
            if (phase==Phase::Confirm) phase=Phase::Done;
            return;
        }
        if (phase!=Phase::Reply || id!=node*32+9 || now<=sent)
            return fail("unexpected_frame");
        std::memcpy(&turns,bytes,4);
        std::memcpy(&speed,bytes+4,4);
        if (!std::isfinite(turns) || !std::isfinite(speed)) return fail("payload");
        elapsed=now-sent;
        phase=Phase::Confirm;
    }

    // Не повторяем запрос даже при отказе драйвера.
    uint32_t takeRequest(uint64_t now) {
        check(now);
        if (phase!=Phase::Listen || beats<3) return 0;
        if (now-last>5000) {
            fail("late_request");
            return 0;
        }
        phase=Phase::Reply;
        sent=now;
        return node*32+9;
    }
};
}
