#pragma once
// Offline velocity experiment. Positions and speeds referred to the rotor.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>
#include <cassert>
using namespace std;
constexpr int hz=8000;
constexpr double dt=1./hz, pi=3.141592653589793, mm=pi*197.33/8,
                 gap=8.*15/60/360, quantum=3000.*3000/hz/16384;
struct Plant {double J,st,sl;};
struct State {double x=0,y=0,v=0,w=0,I=0;};
struct Mode {int block; double play,share;};
double free_speed(double v,double torque,Plant p,double inertia,double friction){
    if(!v && abs(torque)<=p.st*friction) return 0;
    double u=v+dt*(torque-copysign(p.sl*friction,v?v:torque))/(2*pi*p.J*inertia);
    return u*v<0?0:u;
}
struct Contact { double speed=0, flank=0; };
void move_axis(State &s,Plant p,Mode m,double torque,Contact *hit=nullptr){
    double a=m.share, old=s.v, wheel=s.w;
    if(m.play==0){
        s.w=s.v=free_speed(old,torque,p,1,1);
        s.y=s.x+=dt*(old+s.v)/2;
        return;
    }
    // Forward flank at x-y=0, opposite flank at -play.
    if(!old && !wheel && abs(torque)<=p.st &&
       ((s.x-s.y>=-1e-12 && torque>=0) || (s.x-s.y<=-m.play+1e-12 && torque<=0))) return;
    s.v=free_speed(old,torque,p,a,.7);
    s.w=free_speed(wheel,0,p,1-a,.3);
    s.x+=dt*(old+s.v)/2;
    s.y+=dt*(wheel+s.w)/2;
    double d=s.x-s.y, excess=d-clamp(d,-m.play,0.);
    if(excess){
        s.x-=(1-a)*excess;
        s.y+=a*excess;
        if((s.v-s.w)*excess>0){
            if(hit) *hit={abs(s.v-s.w),excess>0?0.:-m.play};
            s.v=s.w=a*s.v+(1-a)*s.w;
        }
    }
}
double step(State &s,Plant p,Mode m,double ref,double noise,double decay,Contact *hit=nullptr){
    s.I*=decay;
    double estimate=m.block?round(s.v/quantum)*quantum+noise:s.v;
    double error=ref-estimate;
    double u=.02*error+s.I;
    if(abs(u)>.012) {u=copysign(.012,u); s.I*=.99;}
    else s.I+=.2*dt*error;
    move_axis(s,p,m,u,hit);
    return estimate;
}
