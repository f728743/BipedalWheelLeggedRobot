#include "axis.hpp"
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
