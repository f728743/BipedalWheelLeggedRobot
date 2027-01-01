#pragma once
#include "can_helpers.hpp"
struct Controller {
    enum ControlMode { T=1,V=2,P=3 };
    enum InputMode { PASS=1 };
    struct { ControlMode control_mode=P; InputMode input_mode=PASS; float vel_limit,inertia; } config_;
    float input_pos_,input_vel_,input_torque_;
    void input_pos_updated(){}
    void start_anticogging_calibration(){}
};
struct Axis {
    enum AxisState {IDLE=1};
    enum {ERROR_ESTOP_REQUESTED=1};
    struct { unsigned can_node_id; bool can_node_id_extended; } config_;
    Controller controller_;
    struct { int error_; float pos_estimate_, vel_estimate_; int shadow_count_,count_in_cpr_; } encoder_;
    struct { int error_; float pll_pos_,vel_estimate_; } sensorless_estimator_;
    struct { int error_; struct { float Iq_setpoint,Iq_measured; } current_control_; } motor_;
    struct {struct {float inertia,vel_limit,accel_limit,decel_limit;} config_;} trap_traj_;
    int error_,feeds;
    AxisState current_state_,requested_state_;
    void watchdog_feed(){++feeds;}
    void clear_errors(){}
};
struct ODriveCAN {
    enum {ERROR_DUPLICATE_CAN_IDS=1};
    int sent;
    can_Message_t reply;
    void set_error(int){}
    void write(can_Message_t m){reply=m;++sent;}
};
constexpr int AXIS_COUNT=2;
Axis drive{},unused{};
Axis* axes[]={&drive,&unused};
ODriveCAN bus{},*odCAN=&bus;
float vbus_voltage=22.5;
void NVIC_SystemReset(){abort();}
