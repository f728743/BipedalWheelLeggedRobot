#include "../sweep/axis.hpp"
#include <array>
#include <cstdlib>
#include <string>

struct Wave {
    int half, n, warm;
    vector<double> sn,cs;
    Wave(double frequency):half(lround(hz/(2*frequency))),n(2*half),warm(max(2,int(ceil(.5*hz/n)))),sn(n),cs(n){
        for(int i=0;i<n;i++){
            sn[i]=i%half?sin(2*pi*i/n):0;
            cs[i]=cos(2*pi*i/n);
        }
    }
};

// Both coefficients use the commanded phase at the start of the sample.
struct Metrics {
    double in=0,quad=0,e2=0,v2=0,rotIn=0,rotQ=0,impact=0,energy=0,jerk=0;
    int limited=0,overspeed=0,miss=0;
    void add(double w,double v,double ref,double sn,double cs){
        in+=w*sn; quad+=w*cs; rotIn+=v*sn; rotQ+=v*cs;
        e2+=(w-ref)*(w-ref); v2+=w*w;
    }
};
constexpr int cycles=5;
void run(const Wave &a,Plant p,Mode m,const vector<double>&noise,int rpm,int policy,
         int plant,int seed,double nominal,double tau_ms=10){
    const double amplitude=rpm/7.5, decay=exp(-dt/(tau_ms*.001));
    int count=cycles*a.n;
    State s;
    Metrics b;
    array<double,81> past{};
    double front=0,rear=m.play,start=0;
    for(int k=0;k<a.warm+cycles;k++) for(int i=0;i<a.n;i++){
        int t=k*a.n+i;
        double ref=clamp(amplitude*a.sn[i],-.8,.8);
        bool fade=(policy==1 && ref==0) ||
                  (policy==2 && t>=a.half && i%a.half<80) ||
                  (policy==3 && ref*s.I<0);
        double factor=policy==4?0.:(fade?decay:1.);
        if(i%a.half==0) start=s.y;
        bool measure=k>=a.warm;
        if(measure){
            b.add(s.w,s.v,ref,a.sn[i],a.cs[i]);
            double j=abs(s.w-2*past[(t+41)%81]+past[(t+1)%81])*mm*.001/.005/.005;
            b.jerk=max(b.jerk,j);
        }
        past[t%81]=s.w;
        Contact hit;
        double prior=s.I*factor;
        double estimate=step(s,p,m,ref,noise[t],factor,&hit);
        b.overspeed+=abs(estimate)>.96;
        if(measure){
            b.limited+=abs(.02*(ref-estimate)+prior)>.012;
            if((i+1)%a.half==0) b.miss+=(s.y-start)*(i<a.half?1:-1)<=0;
        }
        if(hit.speed){
            double &distance=hit.flank==0?front:rear;
            if(measure && distance>=.01*m.play){
                b.impact=max(b.impact,hit.speed*mm);
                b.energy+=.5*p.J*m.share*(1-m.share)*pow(2*pi*hit.speed,2)*1e6;
            }
            distance=0;
        }
        front=max(front,s.y-s.x);
        rear=max(rear,m.play+s.x-s.y);
    }
    double gain=2*hypot(b.in,b.quad)/count/amplitude;
    double phase=gain>1e-8?atan2(-b.quad,b.in)*180/pi:NAN;
    printf("%g,%.9g,%d,%d,%d,%d,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%d,%.8g,%d\n",
           nominal,double(hz)/a.n,rpm,policy,plant,seed,gain,phase,
           2*hypot(b.rotIn,b.rotQ)/count/amplitude,sqrt(b.e2/count)*7.5,
           b.jerk,b.impact,b.energy/cycles,100.*b.limited/count,b.overspeed,
           sqrt(max(0.,b.v2/count-.5*pow(gain*amplitude,2)))*7.5,b.miss);
}
int main(int argc,char **argv){
    bool sweep=argc==3 && string(argv[2])=="--tau";
    assert(argc==2 || sweep);
    int seed=atoi(argv[1]);
    vector<double> samples;
    double value,mean=0;
    while(scanf("%lf",&value)==1){samples.push_back(value);mean+=value;}
    assert(samples.size()>=20);
    mean/=samples.size();
    vector<Plant> plants={{.0002,.008,.0025}};
    for(double j:{.00005,.0002,.0005}) for(double f:{.002,.006,.010})
        for(double k:{.25,.75}) plants.push_back({j,f,f*k});
    Mode m={1,gap,.3};
    mt19937 gen(731+seed);
    vector<double> noise(8*hz*2);
    for(double &n:noise) n=samples[gen()%samples.size()]-mean;
    if(sweep){
        for(double f:{.5,1.,1.5,2.,2.5,3.,5.}){
            Wave wave(f);
            assert((wave.warm+cycles)*wave.n<=int(noise.size()));
            for(int rpm:{1,2,3}) for(int j=0;j<int(plants.size());j++)
                for(int minutes:{5,15,30}) for(double tau:{0.,.125,.25,.5,1.,2.,5.,10.,20.,50.,100.}){
                    // Zero labels the ordinary PI control group.
                    printf("%d,%g,",minutes,tau);
                    run(wave,plants[j],{1,gap*minutes/15,.3},noise,rpm,
                        tau?3:0,j,seed,f,tau?tau:10);
                }
        }
        return 0;
    }
    for(int f=1;f<=20;f++){
        Wave wave(.5*f);
        assert((wave.warm+cycles)*wave.n<=int(noise.size()));
        for(int rpm=1;rpm<=20;rpm++) for(int j=0;j<int(plants.size());j++){
            for(int policy=0;policy<5;policy++)
                run(wave,plants[j],m,noise,rpm,policy,j,seed,.5*f);
        }
    }
}
