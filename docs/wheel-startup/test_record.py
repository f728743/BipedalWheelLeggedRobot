import unittest
from types import SimpleNamespace as N
from record import capture, SERIAL


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.axis = N(config=N(can_node_id=1), current_state=7, error=0,
                      encoder=N(pos_estimate=0, vel_estimate=0, error=0),
                      motor=N(error=0, current_control=N(Iq_measured=0, Iq_setpoint=0)),
                      controller=N(error=0, input_pos=0, input_vel=0, input_torque=0,
                                   vel_integrator_torque=0,
                                   config=N(vel_integrator_gain=.2, control_mode=3)))
        self.board = N(serial_number=int(SERIAL, 16), axis0=self.axis, vbus_voltage=25)
        self.t = 0.

    def advance(self, dt):
        self.t += dt
        if self.t >= 1:
            self.axis.current_state = 8

    def record(self):
        return capture(self.board, self.rows.append, lambda: self.t, self.advance)

    def test_transition(self):
        self.assertEqual(self.record(), 'hold')
        self.assertEqual([r['state'] for r in self.rows if 'event' in r], [7, 8])
        self.assertGreaterEqual(self.t, 11)

    def test_late(self):
        self.axis.current_state = 8
        self.assertEqual(self.record(), 'hold')
        self.assertEqual([r['state'] for r in self.rows if 'event' in r], [8])

    def test_error(self):
        self.axis.motor.error = 16
        self.assertEqual(self.record(), 'errors')
        self.assertEqual(self.rows[0]['errors'], [0,16,0,0])

    def test_wrong_board(self):
        self.board.serial_number = 0
        with self.assertRaises(ValueError):
            self.record()
