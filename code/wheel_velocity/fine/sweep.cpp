#include "../sweep/axis.hpp"
#include <array>

// A collision requires prior separation from that flank by >=1% of the gap.
struct Metrics {
    double path=0,back=0,jerk5=0,jerk10=0,impact=0,energy=0,sse=0;
    double front=0,rear=0;
    int hits=0,miss=0,cycles=0;
    array<double,161> history{};
    Metrics(State s){
        front=s.y-s.x; rear=gap-front;
        history.fill(s.w);
    }
    void record(int i,State s,double y,double ref,Contact hit,Plant p,Mode m){
        double dx=(s.y-y)*mm;
        path+=abs(dx);
        back+=max(0.,-dx);
        sse+=pow((s.w-ref)*mm,2);
        // Peak second difference of rim velocity, with two time windows.
        auto jerk=[&](int n){
            return abs(s.w-2*history[(i+161-n)%161]+history[(i+161-2*n)%161])
                   *mm*.001/((n*dt)*(n*dt));
        };
        jerk5=max(jerk5,jerk(40));
        jerk10=max(jerk10,jerk(80));
        history[i%161]=s.w;
        if(hit.speed){
            double &distance=hit.flank==0?front:rear;
            if(distance>=.01*gap){
                hits++;
                impact=max(impact,hit.speed*mm);
                energy+=.5*p.J*m.share*(1-m.share)*pow(2*pi*hit.speed,2)*1e6;
            }
            distance=0;
        }
        front=max(front,s.y-s.x);
        rear=max(rear,gap+s.x-s.y);
        assert(s.x-s.y<=1e-10 && s.y-s.x<=gap+1e-10);
    }
};

int main(){
    vector<double> samples;
    double value,mean=0;
    while(scanf("%lf",&value)==1){samples.push_back(value);mean+=value;}
    assert(samples.size()>=20);
    mean/=samples.size();
    vector<Plant> plants={{.0002,.008,.0025}};
    for(double j:{.00005,.0002,.0005}) for(double f:{.002,.006,.010})
        for(double k:{.25,.75}) plants.push_back({j,f,f*k});
    vector<Mode> modes={{1,gap,.3},{8,gap,.3},{1,gap,.6}};
    puts("mode,plant,rpm,case,seed,tau,path,back,jerk5,jerk10,impact,hits,energy,rms,miss,cycles");
    for(int mi=0;mi<3;mi++) for(int seed=0;seed<6;seed++){
        Mode m=modes[mi];
        mt19937 gen(731+seed);
        vector<double> noise(5*hz);
        for(int i=0;i<5*hz;i+=m.block){
            double n=samples[gen()%samples.size()]-mean;
            fill_n(noise.begin()+i,m.block,n);
        }
        for(int j=0;j<int(plants.size());j++) for(int rpm:{1,2}) for(int c=0;c<8;c++){
            Plant p=plants[j];
            State init;
            double target=rpm/7.5;
            if(c==0){
                double ramp=rpm==1?1:.4;
                for(int i=0;i<3*hz;i++){
                    double t=i*dt, ref=target*(.5-.5*cos(pi*min({1.,t/ramp,(3-t)/ramp})));
                    step(init,p,m,ref,noise[i],1);
                }
            } else if(c<4){
                init.v=init.w=target;
                init.I=c==1?p.sl:.006;
                if(c==3) init.x=-gap;
            }
            // 4,5: 2 Hz; 6,7: 5 Hz. Odd cases include a 10 ms stop.
            int half=hz/(c<6?4:10), pause=(c%2)*80, length=c<4?hz:2*hz;
            for(int tau:{-1,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20}){
                State s=init;
                Metrics a(s);
                double decay=tau>0?exp(-1000*dt/tau):1, start=s.y;
                for(int i=0;i<length;i++){
                    int phase=i%half,dir=(i/half)%2?-1:1;
                    double ref=(c<4 || phase>=half-pause)?0:target*dir;
                    if(!phase) start=s.y;
                    double y=s.y;
                    Contact hit;
                    step(s,p,m,ref,noise[3*hz+i],ref==0?decay:1,&hit);
                    a.record(i,s,y,ref,hit,p,m);
                    if(c>=4 && i>=half && phase==half-pause-1){
                        a.cycles++;
                        a.miss+=(s.y-start)*dir<=0;
                    }
                }
                printf("%d,%d,%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%.9g,%.9g,%d,%d\n",
                       mi,j,rpm,c,seed,tau,a.path,a.back,a.jerk5,a.jerk10,
                       a.impact,a.hits,a.energy,sqrt(a.sse/length),a.miss,a.cycles);
            }
        }
    }
}
