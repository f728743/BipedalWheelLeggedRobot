"""Дефекты из прошлых серий, предельные коды, отказ и динамика фильтра."""
from stream_stats import *


def fault(sample,prev):
    s=np.ascontiguousarray(sample,dtype=np.int16)
    p=np.ascontiguousarray(prev,dtype=np.int16)
    return lib.faults_at(s.ctypes.data,p.ctypes.data)


def defects():
    origin=[0,8192,0,0,0,0]
    assert not fault(origin,origin)
    assert fault([0]*6,origin)&2
    for j in range(6):
        bad=origin.copy()
        bad[j]=-32768
        assert fault(bad,origin)&1
        bad[j]=origin[j]+(2049 if j<3 else 5244)
        assert fault(bad,origin)&4
    for name in ['byte','burst1','burst4','repeat0']:
        samples=np.loadtxt('imu_'+name+'.csv',delimiter=',',skiprows=1)[:,1:7]
        delta=abs(samples-np.median(samples,axis=0))
        suspect=(delta[:,:3].max(1)>409.6)|(delta[:,3:].max(1)>655.36)
        detected=np.array([fault(s,p)!=0 for s,p in zip(samples,np.vstack((samples[0],samples[:-1])))])
        print(name,'suspect',sum(suspect),'flagged',sum(detected & suspect))
    test=np.zeros((600,16),dtype=int)
    test[:,[1,7]]=8192
    for at in [0,399,400,555]:
        test[at,15]=32
        try:
            replay(test)
        except ValueError as e:
            assert str(at) in str(e)
        else:
            raise AssertionError('Пропуск принят')
        test[at,15]=0


def motion():
    # Известный угол X, диапазон ±8°, 0,5 Гц. Нулевые входы до калибровки.
    t=np.arange(2000)*.005
    theta=np.radians(8)*np.sin(np.pi*t)
    rate=8*np.pi*np.cos(np.pi*t)
    samples=np.zeros((2400,6))
    samples[:400,1]=8192
    samples[400:,1]=8192*np.cos(theta)
    samples[400:,2]=-8192*np.sin(theta)
    samples[400:,3]=rate*32768/250
    test=np.zeros((2400,16),dtype=int)
    test[:,:6]=test[:,6:12]=np.rint(samples)
    out=replay(test)[400:]
    error=np.max(abs(np.degrees(out[:,2]-theta)))
    print('synthetic peak deg',error)
    assert error<.01
    # Вне диапазона 0,9–1,1 g коррекция отключается.
    test[500,7:9]=[11000,1500]
    changed=replay(test)[400:]
    assert abs(changed[100,2]-out[100,2])<1e-5
    assert abs(changed[100,1]-out[100,1])>.1


if __name__=='__main__':
    defects()
    motion()


def recorded_motion():
    # Только воспроизведение прежнего ручного поворота, без независимого эталона.
    from force import Force
    old=np.loadtxt('imu_repeat3c.csv',delimiter=',',skiprows=1)
    data=np.zeros((len(old),16),dtype=int)
    data[:,:6]=data[:,6:12]=old[:,1:7]
    out=replay(data)
    np.testing.assert_allclose(out[400:,1],old[400:,10],atol=1e-7)
    np.testing.assert_allclose(out[400:,5],old[400:,12],atol=1e-7)
    ctrl=Force('Tattu',.0001,2)
    python_commands=[ctrl(0.,p,0.,w,.096) for p,w in out[400:,[2,3]]]
    np.testing.assert_allclose(python_commands,out[400:,6],atol=1e-10)
    print('manual last 2s deg',np.degrees(out[-400:,[1,2]].mean(0)))
    print('manual peak deg',np.degrees(abs(out[:,[1,2]]).max(0)))


if __name__=='__main__':
    recorded_motion()
