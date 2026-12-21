import unittest
from unittest.mock import patch
from types import SimpleNamespace as N
import hold


class Axis:
    current_state = 1
    requested_state = property(lambda a: a.current_state,
                               lambda a, v: setattr(a, 'current_state', v))

    def watchdog_feed(self):
        pass


class Test(unittest.TestCase):
    def exercise(self, fault=None):
        a = Axis()
        cfg = N(vel_integrator_gain=.2, vel_limit=120, control_mode=3, input_mode=1,
                enable_overspeed_error=True, enable_vel_limit=True)
        a.controller = N(config=cfg, input_pos=.03, vel_integrator_torque=.009)
        a.config = N(watchdog_timeout=0, enable_watchdog=False)
        a.encoder = N(is_ready=True)
        a.motor = N(is_calibrated=True, config=N(current_lim=15, torque_lim=float('inf')))
        clock = N(t=0.)
        clock.sleep = lambda dt: setattr(clock, 't', clock.t+dt)
        clock.monotonic = lambda: clock.t
        phases = []

        def log(phase):
            phases.append(phase)
            clock.sleep(.01)
            r = dict(pos=.041, goal=a.controller.input_pos, state=a.current_state,
                     errors=[0]*4, iq=0, ref=0, input_vel=0, input_torque=0, vel=0,
                     ki=cfg.vel_integrator_gain, integral=a.controller.vel_integrator_torque,
                     vbus=23.5)
            if phase == 'hold':
                self.assertTrue(a.config.enable_watchdog)
                self.assertEqual(cfg.vel_integrator_gain, .2)
                r['integral'] = .001
                self.assertEqual(a.config.watchdog_timeout, .2)
                self.assertEqual((cfg.vel_limit, a.motor.config.current_lim,
                                  a.motor.config.torque_lim), (.8, .6, .012))
                if fault == 'delay':
                    clock.sleep(.07)
                elif fault:
                    r.update(fault)
            return r

        with patch.object(hold, 'time', clock):
            if fault:
                with self.assertRaises(RuntimeError):
                    hold.hold(N(axis0=a), log)
                self.assertEqual(phases.count('hold'), 1)
            else:
                hold.hold(N(axis0=a), log)
                self.assertGreater(clock.t, 5)
        self.assertEqual(phases[-1], 'stop')
        self.assertEqual(a.current_state, 1)
        self.assertFalse(a.config.enable_watchdog)
        self.assertEqual((cfg.vel_integrator_gain, cfg.vel_limit, a.motor.config.current_lim,
                          a.motor.config.torque_lim), (.2, 120, 15, float('inf')))

    def test_normal(self):
        self.exercise()

    def test_abort(self):
        for fault in ('delay', dict(pos=.045), dict(goal=.03), dict(iq=.7),
                      dict(integral=.013), dict(ki=0.), dict(vbus=23.), dict(errors=[512,0,16,1]), dict(vel=.81),
                      dict(vbus=22), dict(input_torque=.01)):
            with self.subTest(fault=fault):
                self.exercise(fault)
