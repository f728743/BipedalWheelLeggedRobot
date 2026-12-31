#include "force.hpp"
#include <algorithm>
#include <cmath>

namespace balance {
using std::abs;
using std::min;
using std::max;
constexpr double dt = .005;
struct Model {
    Gain normal, base, fast, settled, strong;
    double linear, angular, cv, cw, massFactor;
};
#include "models.inc"

static double clip(double x, double limit) {
    return max(-limit,min(limit,x));
}
static double feedback(const Gain& k, double x, double p, double v, double w) {
    return -(k.a*x + k.b*p + k.c*v + k.d*w);
}
static double filter(double pitch, double rate, double p, double w) {
    double predicted = pitch + .5*dt*(rate+w);
    return predicted + .06*(p-predicted);
}

Force::Force(Pack pack, Input input, ReturnPolicy selected)
    : model(models[static_cast<int>(pack)]), mode(input), policy(selected), normal(model.normal) {}

void Force::estimate(const Measurement& s, double& x, double& v) {
    x = s.x;
    v = 0;
    if (mode == Input::Exact) {
        if (tick) {
            double mean = (x-prevX)/dt;
            double predicted = mean + .5*(mean-meanV);
            if (abs(mean-.5*(s.velocity+raw)) > .0005) hold = 10;
            v = hold ? predicted+.05*(s.velocity-predicted) : s.velocity;
            if (hold) --hold;
            meanV = mean;
        }
        prevX = x;
        raw = s.velocity;
        return;
    }
    integral += dt*s.pitch;
    double b = (integral-model.cw*s.rate)/model.cv;
    distance += .5*dt*(last+b);
    last = b;
    path[tick%65] = distance;
    int64_t j = tick-s.age;
    if (j < 0) return;
    bool fresh = !count || samples[count-1].tick < j;
    if (fresh) samples[count++] = {j,x,path[j%65]};
    while (count>2 && samples[1].tick<=j-8) {
        --count;
        for (int i=0;i<count;++i) samples[i]=samples[i+1];
    }
    if (count<2) return;
    int i=count-1;
    while (i && samples[i].tick>j-4) --i;
    const Sample& mid=samples[i];
    const Sample& first=samples[0];
    double n = double(j-mid.tick);
    double residual = (x-mid.x-(samples[count-1].path-mid.path))/(n*dt);
    double drift = -request/model.cv;
    if (!initialized && main.count>=2) {
        initialOffset = main.mean();
        initialized = true;
    }
    if (fresh && first.tick<mid.tick && initialized) {
        double earlier = (mid.x-first.x-(mid.path-first.path))/((mid.tick-first.tick)*dt);
        double delta = 2*(residual-earlier)/((j-first.tick)*dt)-drift;
        extra += .35*(delta-extra);
        force = model.massFactor*extra;
    }
    if (abs(force)>1.4 && abs(initialOffset-request)<.02) drift += extra;
    v = b+residual+drift*(s.age+.5*n)*dt;
    x += distance-path[j%65];
    x += (v-b-.5*drift*s.age*dt)*s.age*dt;
}

double Force::Block::mean() const {
    double sum=0;
    for (int i=0;i<count;++i) sum+=history[i];
    return sum/count;
}

void Force::Block::observe(const Model& m, int half, double p, double v, double w,
                           double cap, double& target, double& support) {
    double momentum = m.linear*v + m.angular*w;
    if (!n) {
        initial = momentum;
        commands = 0;
    }
    integral += dt*p;
    double residual = integral-m.cv*v-m.cw*w;
    diff += n>=half ? residual : -residual;
    if (++n < 2*half) return;
    double estimate = diff/(half*half*dt);
    double load = (commands-(momentum-initial)/dt)/(n-1);
    n = 0;
    integral = diff = 0;
    if (count==15) {
        for (int i=1;i<15;++i) history[i-1]=history[i];
        --count;
    }
    history[count++] = estimate;
    if (count!=1 && count!=15) return;
    auto bounds = std::minmax_element(history,history+count);
    if (*bounds.second-*bounds.first >= .013962634015954637) return;
    double avg = mean();
    if (!target && (abs(load)>.6*cap || abs(avg)>.45*cap)) return;
    target = abs(avg)>.003 ? clip(avg,.12) : 0;
    support = target ? abs(load)/5 : 0;
}

void Force::adapt(double p, double v, double w, double cap) {
    bool starting = start!=0;
    if (!preview.count) {
        preview.commands = main.commands;
        double candidate=0, margin=0;
        preview.observe(model,8,p,v,w,cap,candidate,margin);
        if (abs(candidate)>=.085) {
            start=candidate;
            startSupport=margin;
        }
    }
    main.observe(model,20,p,v,w,cap,request,reserve);
    if (main.count==1) deferred = request==0;
    double target=request;
    support=reserve;
    if (deferred) {
        constexpr double alpha=dt/(6.+dt);
        filtered += alpha*(target-filtered);
        filteredSupport += alpha*(support-filteredSupport);
        target=filtered;
        support=filteredSupport;
    }
    if (!main.n) {
        slew=.2;
        if (main.count==1 && target) {
            double weight=min(1.,max(0.,(abs(target)/.2/(40*dt)-2.)/.5));
            slew += weight*(.6-.2);
        }
    }
    if (start) {
        if (!main.count) {
            target=start;
            support=startSupport;
        }
        slew=.25;
        if (main.count>=5) {
            start=0;
            slew=.2;
        }
    }
    if (starting && !start) remaining=50;
    if (remaining) {
        double a=--remaining/50.;
        auto blend=[a](double x,double y){ return y+a*(x-y); };
        const auto& k=model.normal;
        const auto& r=model.settled;
        normal={blend(k.a,r.a),blend(k.b,r.b),blend(k.c,r.c),blend(k.d,r.d)};
    }
    double old=angle;
    angle += clip(target-old,slew*dt);
    pitch += old-angle;
}

double Force::control(double x, double p, double v, double w, double cap) {
    if (!returning && abs(v)>.45) {
        returning=true;
        // Выбор один раз на входе. Знак силы не влияет на вес положения.
        strongReturn=policy==ReturnPolicy::ForceGated && mode==Input::Encoder && abs(force)>10;
    }
    if (abs(x)<.03 && abs(v)<.05) returning=false;
    const auto& fast = strongReturn ? model.strong : model.fast;
    const auto& k = returning && abs(v)<.35 && x*v<0 ? fast : normal;
    double scale=max(1.,abs(v)/(min(1.8,1.4+2*cap)*cap));
    x/=scale;
    v/=scale;
    pitch=filter(pitch,rate,p-angle,w);
    rate=w;
    double u=feedback(k,x,pitch,v,w)+bias;
    if (abs(pitch)>.025 || abs(w)>.15) {
        double slow=feedback(model.base,x,pitch,v,w)+bias;
        double blend=min(1.,max((abs(pitch)-.025)/.04,(abs(w)-.15)/.25));
        u += blend*max(0.,min(1.,(.38-abs(x))/.15))*(slow-u);
    }
    double limit=min(cap,.075+5*(abs(pitch)+max(abs(angle),support))+.9*abs(v)+.5*abs(w));
    if (abs(u)<limit && abs(v)<.04 && abs(w)<.08) bias=clip(bias-.55*k.a*x*dt,.65);
    double cmd=clip(u,limit);
    main.commands+=cmd;
    if (start) {
        double limited=clip(cmd,min(cap*.9,.32));
        main.commands+=limited-cmd;
        return limited;
    }
    return cmd;
}

bool Force::update(const Measurement& s, double cap, Output& out) {
    out={};
    if (!std::isfinite(cap) || cap<=0 || !std::isfinite(s.x) || !std::isfinite(s.pitch)
        || !std::isfinite(s.velocity) || !std::isfinite(s.rate) || s.age>64
        || (mode==Input::Exact && s.age) || (count && tick-s.age<samples[count-1].tick))
        return false;
    double x,v;
    estimate(s,x,v);
    ++tick;
    adapt(s.pitch,v,s.rate,cap);
    double cmd=control(x,s.pitch,v,s.rate,cap);
    out={cmd,angle,x,v,force};
    return true;
}

Backup::Backup(Pack pack, Input mode) : k(models[static_cast<int>(pack)].normal) {
    if (mode==Input::Encoder) k.c*=.9;
}
double Backup::update(bool fresh, double held, const Measurement& s, double cap) {
    pitch=filter(pitch,rate,s.pitch,s.rate);
    rate=s.rate;
    missed=fresh ? 0 : min(3,missed+1);
    if (missed<3) return held;
    return clip(feedback(k,s.x,pitch,s.velocity,s.rate),cap);
}
}
