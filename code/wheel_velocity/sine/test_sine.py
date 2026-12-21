import unittest
import numpy as np
from report import load


class SineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load()

    def test_grid(self):
        a=self.a
        self.assertEqual(len(a),152000)
        self.assertEqual(len(np.unique(a[['hz','rpm','plant','seed','policy']])),len(a))
        self.assertLess(max(abs(a['hz']-a['actual'])),.013)
        self.assertTrue(np.all((a['miss']>=0)&(a['miss']<=10)))

    def test_fourier_identity(self):
        a=self.a[self.a['rpm']<=6]
        lag=np.nan_to_num(np.radians(a['lag']))
        # Total RMS error = fundamental error plus orthogonal remainder.
        mse=a['residual']**2+a['rpm']**2/2*(1+a['gain']**2-2*a['gain']*np.cos(lag))
        np.testing.assert_allclose(mse,a['rmse']**2,atol=2e-5)

    def test_output_limits(self):
        self.assertTrue(np.all((self.a['saturation']>=0)&(self.a['saturation']<=100)))
        self.assertTrue(np.all((self.a['energy']>0)==(self.a['impact']>0)))

    def test_pure_p(self):
        a=self.a
        r=a[(a['policy']==4)&(a['rpm']==1)&(a['plant']==0)]
        self.assertGreater(len(r),0)
        self.assertTrue(np.all(r['saturation']==0))
