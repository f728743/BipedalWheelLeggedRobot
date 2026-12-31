#pragma once
#include <cstdint>

namespace balance {
enum class Pack { Tattu, Molicel };
enum class Input { Exact, Encoder };
enum class ReturnPolicy { Standard, ForceGated };
struct Measurement {
    double x, pitch, velocity, rate; // м, рад, м/с, рад/с
    unsigned age; // возраст пары x, velocity в тактах по 5 мс
};
struct Output {
    double torque, angle, position, velocity, force; // Н·м на колесо, рад, м, м/с, Н
};
struct Model;
struct Gain { double a,b,c,d; };

class Force {
public:
    Force(Pack pack, Input mode, ReturnPolicy policy=ReturnPolicy::Standard);
    // На ошибке входа выход обнулён, состояние не сдвигается.
    bool update(const Measurement& s, double cap, Output& out);
private:
    struct Block {
        int n = 0, count = 0;
        double initial = 0, integral = 0, diff = 0, commands = 0;
        double history[15] = {};
        double mean() const;
        void observe(const Model&, int half, double p, double v, double w,
                     double cap, double& target, double& support);
    } preview, main;
    struct Sample { int64_t tick; double x, path; };
    const Model& model;
    Input mode;
    ReturnPolicy policy;
    bool strongReturn = false;
    Gain normal;
    int64_t tick = 0;
    double path[65] = {};
    Sample samples[10] = {}; // два окна по 4 такта, левая граница и новый пакет
    int count = 0, hold = 0, remaining = 0;
    double prevX = 0, raw = 0, meanV = 0;
    double integral = 0, distance = 0, last = 0, extra = 0, force = 0;
    bool initialized = false, deferred = false, returning = false;
    double initialOffset = 0, request = 0, reserve = 0, angle = 0, support = 0;
    double filtered = 0, filteredSupport = 0, start = 0, startSupport = 0;
    double slew = .2, pitch = 0, rate = 0, bias = 0;
    void estimate(const Measurement&, double& x, double& v);
    void adapt(double p, double v, double w, double cap);
    double control(double x, double p, double v, double w, double cap);
};

// Независимый приёмник модели. Не имеет доступа к состоянию Force.
class Backup {
public:
    Backup(Pack pack, Input mode);
    double update(bool fresh, double held, const Measurement&, double cap);
private:
    Gain k;
    double pitch = 0, rate = 0;
    int missed = -1;
};
}
