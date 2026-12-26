"""Ориентир по медианам трёх серий покоя, без определения курса."""
import csv
import numpy as np


def orientation(path,start=0,end=3000):
    data = np.loadtxt(path,delimiter=',',skiprows=1)
    assert data.shape==(3000,15) and np.array_equal(data[:,0],np.arange(3000))
    x,y,z = acc = np.median(data[start:end,1:4],axis=0)/8192
    unit = acc/np.linalg.norm(acc)
    tilt = np.degrees(np.arctan2(np.hypot(x,z),y))
    active = data[400:]
    return [path,start,end,*acc,*unit,tilt,int(sum(abs(active[:,12])>=.096)),
            int(max(active[:,9])),int(sum(active[:,7]+active[:,9]>5000))]


if __name__=='__main__':
    with open('imu_orientation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('file pose_start pose_stop ax_g ay_g az_g up_x up_y up_z from_y_deg at_cap peak_us misses'.split())
        for name in ['imu_rest.csv','imu_repeat3b.csv','imu_repeat3c.csv']:
            row = orientation(name,2600) if name.endswith('3c.csv') else orientation(name)
            print(*row)
            out.writerow(row)
