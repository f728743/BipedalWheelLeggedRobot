// Проверка сборки на синтетических данных. Нет CAN, GPIO и команд приводам.
#include "force.hpp"
#include <cmath>

namespace {
balance::Force ctrl(balance::Pack::Tattu,balance::Input::Encoder);
balance::Backup receiver(balance::Pack::Tattu,balance::Input::Encoder);
volatile bool passed = false;
}

void setup() {
    for (unsigned i=0; i<1000; ++i) {
        balance::Measurement s{0, i==200 ? .01 : 0., 0, 0, 2};
        balance::Output out;
        if (!ctrl.update(s,.096,out)) return;
        const double u=receiver.update(i<200 || i>=220,out.torque,s,.096);
        if (!std::isfinite(u) || std::abs(u)>.096) return;
    }
    passed=true;
}

void loop() {}
