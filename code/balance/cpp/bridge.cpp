// Только для стенда MuJoCo на компьютере.
#include "force.hpp"
using namespace balance;
struct Loop {
    Force ctrl;
    Backup backup;
    Measurement sensor{};
    Output out{};
    Loop(Pack p, Input mode, ReturnPolicy policy=ReturnPolicy::Standard)
        : ctrl(p,mode,policy), backup(p,mode) {}
};
extern "C" {
Loop* create_loop(int pack, int encoder) {
    return new Loop(pack ? Pack::Molicel : Pack::Tattu,
                    encoder ? Input::Encoder : Input::Exact);
}
Loop* create_return_loop(int pack) {
    return new Loop(pack ? Pack::Molicel : Pack::Tattu,
                    Input::Encoder, ReturnPolicy::ForceGated);
}
void destroy_loop(Loop* l) { delete l; }
const Output* command(Loop* l, double x, double p, double v, double w, unsigned age, double cap) {
    l->sensor={x,p,v,w,age};
    return l->ctrl.update(l->sensor,cap,l->out) ? &l->out : nullptr;
}
double receive_command(Loop* l, int fresh, double held, double cap) {
    return l->backup.update(fresh,held,l->sensor,cap);
}
}
