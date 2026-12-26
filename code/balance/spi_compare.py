"""Сверка SPI в одинаковых окнах 200 Гц. FIFO проверяется отдельно."""
from stream_stats import decode,shifts,np,Path,struct,zlib,csv
from collections import Counter

modes = [('0.5','spi/5.bin'),('1','spi/1.bin'),('2','spi/2.bin'),
         ('4','stream.bin'),('8','spi/8.bin')]


def fifo(data):
    frame=struct.Struct('<II12hIHBBH6BI')
    assert len(data)==frame.size*100000
    items=[]
    for i,chunk in enumerate(frame.iter_unpack(data)):
        offset=i*frame.size
        assert chunk[:2]==(0x534d5549,i)
        assert chunk[-1]==zlib.crc32(data[offset:offset+frame.size-4])
        items.append(chunk[2:-1])
    return np.array(items,dtype=np.int64)


def describe(r):
    late,cost,n,flags=r[:,12:16].T
    rejected=(flags&32)!=0
    assert np.all(cost>0)
    period=5000+np.diff(late)
    return [len(r),sum(rejected),cost.mean(),np.percentile(cost,99),cost.max(),
            period.min(),period.max(),sum(late+cost>5000)]


def registers(r):
    assert (r[:,14]>=2).all() and (r[:,14]<=7).all()
    diff=abs(r[:,:6]-r[:,6:12])
    acc=diff[:,:3].max(1)>2048
    gyro=diff[:,3:].max(1)>5243
    return [*describe(r),sum(r[:,14]>2),sum(diff.any(1)),sum(acc),sum(gyro),sum(acc|gyro),
            len(shifts(r)),sum((r[:,15]&8)!=0),sum((r[:,15]&7)!=0)]


def fifo_results(r):
    n,flags=r[:,14:16].T
    stamp,header,rejected,age,headers,jumps,timing=r[:,16:].T
    assert np.array_equal(age==255,(flags&32)!=0)
    assert (rejected<=n).all() and (n<=15).all()
    assert ((age==255)|(age<n)).all()
    print('FIFO samples/tick',Counter(n),'age',Counter(age),'headers',Counter(header).most_common(8))
    return [*describe(r),n.sum(),rejected.sum(),headers.sum(),jumps.sum(),timing.sum(),
            sum((flags&128)!=0),sum(n==0),sum((age>0)&(age<255)),sum(age!=0)]


if __name__=='__main__':
    fields='ticks rejected mean_us p99_us max_us min_period_us max_period_us misses'.split()
    with open('spi/registers.csv','w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['MHz',*fields,*'extra_reads_ticks changed large_accel large_gyro large_any shifts no_ready guard_flags'.split()])
        for mhz,file in modes:
            data=Path(file).read_bytes()
            assert len(data)==4400000
            values=registers(decode(data))
            print(mhz,*values)
            writer.writerow([mhz,*values])
    with open('spi/fifo.csv','w',newline='') as f:
        values=fifo_results(fifo(Path('spi/F.bin').read_bytes()))
        print('FIFO',*values)
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(fields+'packets bad_packets bad_headers guard_flags timestamp_flags resets empty_ticks older_ticks newest_unavailable'.split())
        writer.writerow(values)
