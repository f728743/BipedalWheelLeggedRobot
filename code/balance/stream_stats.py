"""Декодирование записи 200 Гц и парный расчёт трёх вариантов Force."""
from pathlib import Path
import ctypes as ct
import csv
import struct
import zlib
import numpy as np

format_row = struct.Struct('<II12hIHBBI')
lib = ct.CDLL(str(Path('cpp/build/response.so').resolve()))
lib.replay.argtypes = [ct.c_void_p,ct.c_void_p,ct.c_int,ct.c_void_p]
lib.replay.restype = ct.c_int
lib.faults_at.argtypes = [ct.c_void_p,ct.c_void_p]
lib.faults_at.restype = ct.c_uint


def decode(data):
    if not data or len(data) % format_row.size:
        raise ValueError('Неполный журнал IMU')
    rows = []
    for pos in range(0,len(data),format_row.size):
        chunk=data[pos:pos+44]
        item=format_row.unpack(chunk)
        if item[0]!=0x534d5549 or item[1]!=len(rows) or item[-1]!=zlib.crc32(chunk[:-4]):
            raise ValueError(f'Ошибка кадра {pos//44}')
        rows.append(item[2:-1])
    return np.array(rows,dtype=np.int64)


def replay(rows):
    x=np.ascontiguousarray(rows[:,:12],dtype=np.int16)
    flags=np.ascontiguousarray(rows[:,15],dtype=np.uint8)
    out=np.zeros((len(x),7),dtype=np.float64)
    stop=lib.replay(x.ctypes.data,flags.ctypes.data,len(x),out.ctypes.data)
    if stop!=len(x):
        raise ValueError(f'Остановка контроля на такте {stop}')
    return out


def shifts(rows):
    # Проверяем точное совпадение с моделью «пропущен байт, в конце ноль».
    # При нескольких возможных позициях сохраняем все, не угадываем индекс.
    result=[]
    for i in np.flatnonzero((rows[:,:6]!=rows[:,6:12]).any(1)):
        a,b=rows[i,:12].astype('>i2').reshape(2,6)
        first,last=a.tobytes(),b.tobytes()
        matches=[j for j in range(12) if first==last[:j]+last[j+1:]+bytes(1)]
        if matches:
            result.append((i,first.hex(),last.hex(),'|'.join(map(str,matches))))
    return result


def checks(rows):
    raw=rows[:,:6]
    v=rows[:,6:12]
    late,cost,reads,flags=rows[:,12:].T
    assert np.all((reads>=2)&(reads<=7))
    print('reads',np.unique(reads,return_counts=True))
    print('flags',np.unique(flags,return_counts=True))
    print('late max, SPI mean/max, missed',late.max(),cost.mean(),cost.max(),sum(late+cost>5000))
    print('period min/max',5000+np.diff(late).min(),5000+np.diff(late).max())
    delta=abs(raw-v)
    large=(delta[:,:3].max(1)>2048)|(delta[:,3:].max(1)>5243)
    print('changed, large, first large',sum(delta.any(1)),sum(large),np.flatnonzero(large)[:10])
    print('accepted max changes',abs(np.diff(v,axis=0)).max(0))
    print('late cal',v[:400].std(0))
    return large


def stats(out):
    for name,i,j in [('first',0,4),('checked',1,5),('filtered',2,6)]:
        angle=np.degrees(out[:,i])
        u=out[:,j]
        delta=abs(np.diff(u))
        yield [name,len(u),np.std(angle),abs(angle).max(),np.sqrt(np.mean(u*u)),
               abs(u).max(),np.mean(delta),np.percentile(delta,99),delta.max(),
               np.count_nonzero(abs(u)>=.096-1e-12)]


def report(rows):
    assert len(rows)==100000
    large=checks(rows)
    matches=shifts(rows)
    print('byte shift pattern',len(matches),'large among them',sum(large[m[0]] for m in matches))
    with open('stream_shift.csv','w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['tick','first_hex','accepted_hex','possible_byte_indices'])
        writer.writerows(matches)
    out=replay(rows)
    with open('stream_compare.csv','w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('version ticks std_deg peak_deg rms_Nm peak_Nm mean_step_Nm p99_step_Nm peak_step_Nm at_cap'.split())
        for s in stats(out[400:]):
            print(*s)
            writer.writerow(s)
    with open('stream_bad.csv','w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('tick ax ay az gx gy gz ax_ok ay_ok az_ok gx_ok gy_ok gz_ok late_us spi_us reads flags'.split())
        for i in np.flatnonzero(large | ((rows[:,15]&47)!=0)):
            writer.writerow([i,*rows[i]])
    return out


if __name__=='__main__':
    data=Path('stream.bin').read_bytes()
    assert len(data)==4400000
    report(decode(data))
