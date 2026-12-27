"""Приём проверки Wire по USB. Аргументы PORT SERIAL [100, 400 или D]."""
import argparse
import csv
from pathlib import Path
import struct
import time
import zlib


def main():
    import serial
    from serial.tools.list_ports import comports

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("serial")
    parser.add_argument("mode", nargs="?", choices=["100", "400", "D"])
    args = parser.parse_args()
    if not any(p.device == args.port and p.serial_number == args.serial for p in comports()):
        raise SystemExit("Проверить порт")
    output = Path(f"wire_{args.mode}.csv")
    if args.mode in ("100", "400") and output.exists():
        raise SystemExit(f"Уже существует {output}")
    with serial.Serial(args.port, 115200, timeout=6) as uart:
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write((args.mode or "?")[0].encode())
        for _ in range(20):
            line = uart.readline().decode(errors="replace").strip()
            print(line)
            if line.startswith(("ERROR", "NOT FOUND")) or not line:
                raise SystemExit(1)
            if line in ("FOUND", "END"):
                raise SystemExit(0)
            if line.startswith("READY"):
                break
        if args.mode not in ("100", "400") or line != f"READY {args.mode}000":
            raise SystemExit("Не подтверждена частота")
        uart.timeout = 75
        if uart.readline().strip() != b"DATA":
            raise SystemExit("Нет данных")
        frame = struct.Struct("<6hIHBB")
        payload = uart.read(10000 * frame.size)
        if len(payload) != 10000 * frame.size:
            raise SystemExit("Неполная запись")
        if uart.readline().strip() != f"CRC {zlib.crc32(payload):08X}".encode():
            raise SystemExit("Ошибка CRC")
    with output.open("x") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow("tick ax ay az gx gy gz late_us cost_us status flags".split())
        for i, row in enumerate(frame.iter_unpack(payload)):
            writer.writerow([i, *row])
    print("CRC OK")


if __name__ == '__main__':
    main()
