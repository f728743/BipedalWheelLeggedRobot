import unittest
import numpy as np
from tau_report import load_tau, summarize


class TauTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = load_tau()

    def test_grid(self):
        a = self.a
        fields = ['play_min', 'tau_ms', 'rpm', 'hz', 'plant', 'seed']
        for field, values in zip(fields, [
            [5, 15, 30], [0, .125, .25, .5, 1, 2, 5, 10, 20, 50, 100],
            [1, 2, 3], [.5, 1, 1.5, 2, 2.5, 3, 5], range(19), range(4)
        ]):
            np.testing.assert_array_equal(np.unique(a[field]), values)
        self.assertEqual(len(a), 52668)
        self.assertEqual(len(np.unique(a[fields])), len(a))
        np.testing.assert_array_equal(a['policy'], np.where(a['tau_ms'] == 0, 0, 3))

    def test_previous_controls(self):
        ref = np.genfromtxt('summary.csv', names=True, delimiter=',')
        a = self.a
        controls = a[(a['play_min'] == 15) & np.isin(a['tau_ms'], [0, 10])]
        rows = list(summarize(controls))
        self.assertEqual(len(rows), 42)
        for row in rows:
            match = ref[(ref['policy'] == row['policy']) & (ref['rpm'] == row['rpm'])
                        & (ref['hz'] == row['hz'])]
            self.assertEqual(len(match), 1)
            np.testing.assert_allclose([row[k] for k in ref.dtype.names],
                                       list(match[0]), atol=1e-7, rtol=0)

    def test_motion(self):
        a = self.a
        np.testing.assert_array_equal(a['energy'] > 0, a['impact'] > 0)
        self.assertTrue(np.all((a['miss'] >= 0) & (a['miss'] <= 10)))
        phase = np.nan_to_num(np.radians(a['lag']))
        mse = a['residual']**2 + a['rpm']**2 / 2 * (
            1 + a['gain']**2 - 2*a['gain']*np.cos(phase))
        np.testing.assert_allclose(mse, a['rmse']**2, atol=2e-5)
