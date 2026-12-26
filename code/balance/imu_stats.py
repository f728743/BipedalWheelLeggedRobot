"""Проверка времён, масштаба, оценок угла и команды на измеренных входах."""
import numpy as np
from force import Force


def analyze(filename):
    data = np.loadtxt(filename,delimiter=',',skiprows=1)
    assert data.shape in ((3000,14),(3000,15)) and np.array_equal(data[:,0],np.arange(3000))
    assert np.isfinite(data).all()
    if data.shape[1]==15:
        print("reads",np.unique(data[:,13],return_counts=True))
    raw = data[:,1:7]
    # Диагностика неподвижной серии, без исключения точек из расчётов.
    delta = abs(raw-np.median(raw,axis=0))
    suspect = (delta[:,:3].max(1)>409.6) | (delta[:,3:].max(1)>655.36)
    print(filename,'suspect',sum(suspect),np.flatnonzero(suspect)[:20])
    bias = raw[:400].mean(axis=0)
    axis = int(np.argmin(abs(bias[:3])))
    assert np.all(data[:,-1]==axis)
    a,b = (axis+1)%3,(axis+2)%3
    x = raw[400:]
    acc = x[:,:3]/8192
    gyro = x[:,3:]*250/32768
    p = np.arctan2(bias[b]*x[:,a]-bias[a]*x[:,b],bias[a]*x[:,a]+bias[b]*x[:,b])
    w = np.radians((x[:,3+axis]-bias[3+axis])*250/32768)
    ctrl = Force('Tattu',.0001,2)
    u = np.array([ctrl(0.,pi,0.,wi,.096) for pi,wi in zip(p,w)])
    expected = np.column_stack((p,w,u))
    np.testing.assert_allclose(data[400:,10:13],expected,atol=1e-8,rtol=1e-6)
    print('axis','XYZ'[axis],'gravity',acc.mean(0),'norm',np.linalg.norm(acc.mean(0)))
    print('acc std mg',1000*acc.std(0))
    print('gyro deg/s mean',gyro.mean(0),'std',gyro.std(0))
    print('gyro delta last-first 2 s',gyro[-400:].mean(0)-gyro[:400].mean(0))
    print('integral deg',((gyro-bias[3:]*250/32768)*.005).sum(0))
    print('angle std/peak deg',np.degrees([p.std(),abs(p).max()]))
    print('command peak',abs(u).max(),'max difference',abs(expected-data[400:,10:13]).max(0))
    late,spi,total = data[400:,7:10].T
    assert (spi>0).all() and (total>=spi).all()
    print('spi mean/max',spi.mean(),spi.max(),'total mean/max',total.mean(),total.max())
    print('late',late.max(),'period error',abs(np.diff(late)).max(),'misses',sum(late+total>5000))


if __name__=='__main__':
    import sys
    for name in sys.argv[1:] or ['imu_byte.csv','imu_rest.csv']:
        analyze(name)
