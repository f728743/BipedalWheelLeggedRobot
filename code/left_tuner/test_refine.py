import unittest
from unittest.mock import patch
from types import SimpleNamespace as N
import refine, tune

class TestRefine(unittest.TestCase):
    def test_grid(self):
        for ki,kp in refine.OPTIONS.values():
            for fail in (True,False):
                cfg=N(vel_gain=.02,pos_gain=30,vel_integrator_gain=.2)
                c=N(config=cfg,input_pos=.4,vel_integrator_torque=0)
                rows=[]
                def read(b):
                    if len(rows)>=15 and len(rows)<415:
                        self.assertEqual((cfg.vel_gain,cfg.vel_integrator_gain,cfg.pos_gain),(.04,ki,kp))
                    return [c.input_pos,c.input_pos,2 if fail and len(rows)==60 else 0,0,24,8,0,0,0,0]
                with patch.object(tune,'check'),patch.object(tune,'read',read),patch.object(tune.time,'sleep'):
                    try:
                        tune.run(N(axis0=N(controller=c)),N(writerow=rows.append),[.04],.4,ki=ki,kp=kp)
                    except RuntimeError:
                        self.assertTrue(fail)
                    self.assertEqual(len(rows),61 if fail else 445)
                    self.assertEqual((cfg.vel_gain,cfg.vel_integrator_gain,cfg.pos_gain),(.02,.2,30))
    def test_selection(self):
        data={k:[(False,.4,.9,.5)] for k in refine.OPTIONS}
        self.assertIsNone(refine.next_test(data))
        data['base']=[(True,.4,.9,.5)]
        self.assertEqual(refine.next_test(data),'base')
        data['base']*=3
        self.assertIsNone(refine.next_test(data))
