"""Короткие серии FIFO по 1000 тактов с тремя способами передачи."""
import csv
import time
import sys


def main():
    import serial
    from serial.tools.list_ports import comports

    port,number,dest=sys.argv[1:]
    if not any(p.device==port and p.serial_number==number for p in comports()):
        raise SystemExit('Проверить порт')
    with open(dest,'x',newline='') as f, serial.Serial(port,115200,timeout=12) as uart:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('hz variant packets bad_packets bad_headers timing missing stale misses'.split())
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write(b'P')
        for hz in (4000000,1000000,8000000,500000):
            for variant in (3,1,0):
                line=uart.readline().decode().strip()
                print(line,flush=True)
                fields=line.split(',')
                if len(fields)!=10 or fields[0]!='PROBE':
                    raise RuntimeError(f'{hz} Гц, вариант {variant}: {line}')
                row=list(map(int,fields[1:]))
                assert row[:2]==[hz,variant]
                writer.writerow(row)
                f.flush()
        assert uart.readline().strip()==b'DONE'


if __name__ == '__main__':
    main()
