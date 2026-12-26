"""Проверка расчёта на ESP32 против нативного C++ для тех же пакетов."""
from tilt_read import unpack
from stream_stats import np,Path,replay,stats,checks


if __name__=='__main__':
    rows=np.array(list(unpack(Path('tilt.bin').read_bytes())))
    inputs=rows[:,:16].astype(np.int64)
    checks(inputs)
    native=replay(inputs)
    embedded=rows[:,16:23]
    cost=rows[:,23]
    assert (cost>=inputs[:,13]).all()
    print('cost mean/max',cost[400:].mean(),cost.max(),'misses',sum(cost+inputs[:,12]>5000))
    print('max differences',abs(native-embedded).max(0))
    np.testing.assert_allclose(native,embedded,rtol=0,atol=1e-8)
    for result in stats(embedded[400:]):
        print(*result)
