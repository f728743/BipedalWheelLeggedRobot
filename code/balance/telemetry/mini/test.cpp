#include <cstdlib>
#include <cassert>
#include <cstdio>
#include "../../cpp/wheel_probe.hpp"
#include "can_simple.cpp"
int main(){
    unused.config_.can_node_id=63;
    for(unsigned node:{1u,2u}){
        drive=Axis{};
        drive.config_.can_node_id=node;
        bus.sent=0;
        auto feed=[node](unsigned command,float x,float y=0,bool rtr=false){
            can_Message_t m;
            m.id=(node<<5)|command;
            m.rtr=rtr;
            memcpy(m.buf,&x,4);memcpy(m.buf+4,&y,4);
            CANSimple::handle_can_message(m);
        };
        auto& ctrl=drive.controller_;
        feed(12,0.125f);
        assert(ctrl.input_pos_==0.125f && unused.feeds==0);
        feed(13,-0.25f);
        assert(ctrl.input_vel_==-0.25f);
        feed(14,0.001f);
        assert(ctrl.input_torque_==0.001f && ctrl.config_.control_mode==Controller::P);
        drive.encoder_.pos_estimate_=1.25f;
        drive.encoder_.vel_estimate_=-0.5f;
        feed(9,0);
        assert(bus.sent==0);
        int before=drive.feeds;
        wheel::Probe probe(node);
        auto heartbeat=[&](unsigned t) {
            drive.current_state_=Axis::IDLE;
            CANSimple::send_heartbeat(&drive);
            auto& m=bus.reply;
            probe.receive(t,m.id,m.isExt,m.rtr,m.len,m.buf);
        };
        for(unsigned t:{100000u,200000u,300000u}) heartbeat(t);
        bus.sent=0;
        can_Message_t request{};
        request.id=probe.takeRequest(300050);
        request.rtr=true;
        assert(request.id==node*32+9 && request.len==8);
        CANSimple::handle_can_message(request);
        assert(bus.sent==1 && bus.reply.id==node*32+9 && drive.feeds==before+1);
        assert(can_getSignal<float>(bus.reply,0,32,true)==1.25f);
        assert(can_getSignal<float>(bus.reply,32,32,true)==-0.5f);
        auto& m=bus.reply;
        probe.receive(300750,m.id,m.isExt,m.rtr,m.len,m.buf);
        heartbeat(400000);
        assert(probe.status()==wheel::Phase::Done && probe.elapsed==700);
        assert(probe.turns==1.25f && probe.speed==-0.5f);
        assert(!probe.takeRequest(400001));
        const auto sent=bus.sent;
        feed(23,0,0,true);
        assert(bus.sent==sent+1 && can_getSignal<float>(bus.reply,0,32,true)==22.5f);
        assert(can_getSignal<unsigned>(bus.reply,32,32,true)==0);
        printf("ID %u PASS pos vel torque mode_unchanged encoder_RTR watchdog_feed Vbus_padding probe_idle\n",node);
    }
}
