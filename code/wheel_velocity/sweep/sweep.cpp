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
void move_axis(State &s,Plant p,Mode m,double torque){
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
        if((s.v-s.w)*excess>0) s.v=s.w=a*s.v+(1-a)*s.w;
    }
}
double step(State &s,Plant p,Mode m,double ref,double noise,double decay){
    s.I*=decay;
    double estimate=m.block?round(s.v/quantum)*quantum+noise:s.v;
    double error=ref-estimate;
    double u=.02*error+s.I;
    if(abs(u)>.012) {u=copysign(.012,u); s.I*=.99;}
    else s.I+=.2*dt*error;
    move_axis(s,p,m,u);
    return estimate;
}
int main(){
    vector<double> samples;
    double value,mean=0;
    while(scanf("%lf",&value)==1){samples.push_back(value);mean+=value;}
    assert(samples.size()>=20);
    mean/=samples.size();
    vector<Plant> plants={{.0002,.008,.0025}};
    for(double j:{.00005,.0002,.0005}) for(double f:{.002,.006,.010})
        for(double k:{.25,.75}) plants.push_back({j,f,f*k});
    vector<Mode> modes={{0,0,.3},{1,0,.3},{0,gap,.3},{1,gap,.3},{8,gap,.3},{1,gap,.6}};
    puts("mode,plant,rpm,case,seed,tau,rotor_mm,wheel_mm,reverse_mm,late_mm,offset_mm,peak_est,err_mm");
    for(int mi=0;mi<int(modes.size());mi++){
        Mode m=modes[mi];
        for(int seed=0;seed<(m.block?6:1);seed++){
            mt19937 gen(731+seed);
            vector<double> noise(4*hz);
            if(m.block) for(int i=0;i<4*hz;i+=m.block){
                double n=samples[gen()%samples.size()]-mean;
                fill_n(noise.begin()+i,m.block,n);
            }
            for(int j=0;j<int(plants.size());j++) for(int rpm:{1,2}) for(int c=0;c<3;c++){
                Plant p=plants[j];
                State init;
                double err=0;
                if(c==0){
                    double ramp=rpm==1?1:.4;
                    for(int i=0;i<3*hz;i++){
                        double t=i*dt, ref=rpm/7.5*(.5-.5*cos(pi*min({1.,t/ramp,(3-t)/ramp})));
                        double y=init.y;
                        step(init,p,m,ref,noise[i],1);
                        if(t>=3-ramp) err+=init.y-y-ref*dt;
                    }
                } else {
                    init.v=init.w=rpm/7.5;
                    init.I=c==1?p.sl:.006;
                }
                // -1 is unchanged PI, 0 is one reset. Same noise and state for every tau.
                for(int tau=-1;tau<=200;tau+=tau==-1?1:5){
                    State s=init;
                    if(!tau) s.I=0;
                    double decay=tau>0?exp(-1000*dt/tau):1;
                    double rotor=0,path=0,back=0,late=0,peak=0;
                    for(int i=0;i<hz;i++){
                        double x=s.x,y=s.y;
                        peak=max(peak,abs(step(s,p,m,0,noise[i+3*hz],decay)));
                        rotor+=abs(s.x-x);
                        path+=abs(s.y-y);
                        back+=max(0.,y-s.y);
                        if(i>=hz/2) late+=abs(s.y-y);
                        assert(abs(s.x-s.y+m.play/2)<=m.play/2+1e-10);
                    }
                    printf("%d,%d,%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g\n",
                        mi,j,rpm,c,seed,tau,rotor*mm,path*mm,back*mm,late*mm,
                        (s.y-init.y)*mm,peak,(err+s.y-init.y)*mm);
                }
            }
        }
    }
}
