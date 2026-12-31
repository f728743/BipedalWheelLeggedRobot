"""Две полные сетки MuJoCo с нативным C++ вместо Python-регулятора."""
from collections import deque
import csv
import ctypes as ct
from multiprocessing import get_context
from pathlib import Path
from reserve_run import read, run
from balance import DT


class Output(ct.Structure):
    _fields_ = [(name,ct.c_double) for name in ('torque','angle','position','velocity','force')]


lib = ct.CDLL(str(Path(__file__).resolve().parent/'cpp/build/force.so'))
ptr,num,integer = ct.c_void_p,ct.c_double,ct.c_int
lib.create_loop.argtypes = [integer,integer]
lib.create_loop.restype = ptr
lib.create_return_loop.argtypes = [integer]
lib.create_return_loop.restype = ptr
lib.destroy_loop.argtypes = [ptr]
lib.destroy_loop.restype = None
lib.command.argtypes = [ptr,num,num,num,num,ct.c_uint,num]
lib.command.restype = ct.POINTER(Output)
lib.receive_command.argtypes = [ptr,integer,num,num]
lib.receive_command.restype = num


class Native:
    def __init__(self,pack,encoder=True,*,gated=False):
        if gated and not encoder:
            raise ValueError('Для выбора по силе нужен энкодер')
        index = ('Tattu','Molicel').index(pack)
        self.handle = lib.create_return_loop(index) if gated else lib.create_loop(index,encoder)
        self.age = 2 if encoder else 0
        self.queue = deque([(0.,0.)]*self.age)
        self.previous = 0.

    def __del__(self):
        if getattr(self,'handle',None):
            lib.destroy_loop(self.handle)

    @property
    def angle(self):
        return self.out.angle

    def packet(self,x,p,v,w,age,cap):
        result = lib.command(self.handle,x,p,v,w,age,cap)
        if not result:
            raise ValueError('Некорректный отсчёт или метка времени')
        self.out = result.contents
        return self.out.torque

    def __call__(self,x,p,v,w,cap):
        if self.age:
            pos = round(x/.0001)*.0001
            self.queue.append((pos,(pos-self.previous)/DT))
            self.previous = pos
            x,v = self.queue.popleft()
        return self.packet(x,p,v,w,self.age,cap)

    def receive(self,n,fresh,held,p,w,cap):
        return lib.receive_command(self.handle,fresh,held,cap)


def exact(pack):
    return Native(pack,False)


def pair(k):
    return run(k,exact),run(k,Native)


if __name__=='__main__':
    base = read('force_exact.csv')
    with get_context('spawn').Pool(8) as pool, open('cpp_exact.csv','w',newline='') as a, open('cpp_encoder.csv','w',newline='') as b:
        writers = [csv.writer(f,lineterminator='\n') for f in (a,b)]
        for writer in writers:
            writer.writerow(next(iter(base.values())).keys())
        for rows in pool.imap(pair,base,chunksize=4):
            for writer,row in zip(writers,rows):
                writer.writerow(row)
            if rows[0][4]==29:
                a.flush()
                b.flush()
