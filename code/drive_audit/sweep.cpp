#include "../wheel_velocity/sweep/axis.hpp"

struct Config { const char *name; double kp=.02, ki=.2, bw=3000, pos=30; };

int main(){
    vector<Config> cases={{"base"},{"P15",.015},{"P30",.03},{"P40",.04},
        {"I0",.02,0},{"I05",.02,.05},{"I10",.02,.1},
        {"B1000",.02,.2,1000},{"B2000",.02,.2,2000},{"X20",.02,.2,3000,20}};
    printf("case,hz,seed,J,static,ratio,noise,rotor_span_deg,ref_rms_A,wheel_rmse_rpm,over,limited_pct\n");
    for(double J:{.00005,.0002,.0005}) for(double f:{.002,.006,.010})
    for(double ratio:{.25,.75}) for(int seed=0;seed<4;seed++) for(int noise:{0,2})
    for(int freq:{0,1,2}) for(auto c:cases){
        // Identical count perturbations in all paired comparisons.
        mt19937 gen(seed+731);
        normal_distribution<double> perturb(0,1);
        State s;
        s.x=s.y=freq?0:.12/360;
        double lo=1e6,hi=-1e6,sum=0,e2=0,vel=0,est=s.x*16384,torque=0;
        int n=0,limited=0,over=0;
        for(int k=0;k<4*hz;k++){
            double count=round(s.x*16384+noise*perturb(gen));
            est+=vel*dt;
            double d=count-floor(est);
            est+=dt*2*c.bw*d;
            vel+=dt*c.bw*c.bw*d;
            if(abs(vel)<.5*dt*c.bw*c.bw)vel=0;
            double ref=freq?2/7.5*sin(2*pi*freq*k*dt):clamp(-c.pos*est/16384,-.8,.8);
            double error=ref-vel/16384;
            double u=c.kp*error+s.I;
            over|=abs(vel/16384)>.96;
            if(abs(u)>.012)s.I*=.99;
            else s.I+=c.ki*dt*error;
            double cmd=clamp(u,-.012,.012);
            if(k>=hz){
                n++;
                lo=min(lo,s.x); hi=max(hi,s.x);
                sum+=pow(cmd/.04,2);
                e2+=pow(s.w-(freq?ref:0.),2);
                limited+=abs(u)>.012;
            }
            torque+=(cmd-torque)*(1-exp(-1000*dt));
            move_axis(s,{J,f,f*ratio},{1,gap,.3},torque);
        }
        printf("%s,%d,%d,%g,%g,%g,%d,%.8g,%.8g,%.8g,%d,%.8g\n",c.name,freq,seed,J,f,ratio,noise,
            (hi-lo)*360,sqrt(sum/n),sqrt(e2/n)*7.5,over,100.*limited/n);
    }
}
