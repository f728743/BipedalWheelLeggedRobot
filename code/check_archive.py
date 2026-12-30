"""Офлайн-проверка файлов из индекса Git без запуска стендовых приложений."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import struct
import subprocess
from urllib.parse import unquote, urlsplit
import zlib

ROOT = Path(__file__).resolve().parents[1]
NOTES = Path('MotorConfig/setup_mks-xdrive-mini.py')


def check_links(path, source, tracked):
    for md, html in re.findall(r'\]\(([^)\s]+)\)|(?:src|href)="([^"]+)"', source):
        url = md or html
        if url.startswith('data:'):
            continue
        parts = urlsplit(url)
        if parts.scheme or not parts.path:
            continue
        dest = (ROOT / path.parent / unquote(parts.path)).resolve()
        if dest.is_relative_to(ROOT) and not dest.is_dir() and dest.relative_to(ROOT) not in tracked:
            raise ValueError(f'{path} — ссылка вне индекса {url}')


def check_binary(path, data):
    # Форматы регистров, FIFO, tilt и cycle. Последние 4 байта — CRC32.
    size, count = {'F.bin': (52, 100000), 'tilt.bin': (96, 3000),
                   'bad_zero.frames': (52, 28289), 'jump.frames': (52, 3498),
                   'interrupted.frames': (52, 24398), 'raw.frames': (52, 24199),
                   'repeat.frames': (52, 21495),
                   'run.bin': (52, 100400)}.get(path.name, (44, 100000))
    if len(data) != count * size:
        raise ValueError(f'{path} — неверная длина')
    for i in range(count):
        row = data[i*size:(i+1)*size]
        if zlib.crc32(row[:-4]) != struct.unpack_from('<I', row, size-4)[0]:
            raise ValueError(f'{path} — CRC кадра {i}')
        if path.name == 'run.bin' or path.suffix == '.frames':
            ok = struct.unpack_from('<I', row)[0] == 0xc5000000 + i
        else:
            ok = path.name == 'tilt.bin' or struct.unpack_from('<II', row) == (0x534d5549, i)
        if not ok:
            raise ValueError(f'{path} — номер кадра {i}')
    return count


def main():
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode()
    tracked = {Path(name) for name in names.split('\0') if name}
    stats = Counter()
    for path in sorted(tracked):
        file = ROOT / path
        if not file.is_file():
            raise ValueError(f'Нет файла {path}')
        if file.is_symlink() and file.resolve().relative_to(ROOT) not in tracked:
            raise ValueError(f'Цель ссылки вне индекса {path}')
        if path == NOTES:
            continue
        ext = path.suffix
        if ext == '.py':
            compile(file.read_bytes(), str(path), 'exec')
        elif ext == '.json':
            # Снимки Makerbase содержат Infinity. Не сериализуем их повторно.
            obj = json.loads(file.read_bytes())
            if path.parent == Path('MotorConfig') and len(obj) != 307:
                raise ValueError(f'{path} — проверить состав конфигурации')
        elif ext == '.jsonl':
            with file.open() as f:
                for line in f:
                    json.loads(line)
                    stats['jsonl_rows'] += 1
        elif ext == '.csv':
            with file.open(newline='') as f:
                rows = csv.reader(f, strict=True)
                header = next(rows)
                if not header or len(header) != len(set(header)):
                    raise ValueError(f'{path} — неверный заголовок')
                for i, row in enumerate(rows, 2):
                    if len(row) != len(header):
                        raise ValueError(f'{path} — строка {i}')
                    stats['csv_rows'] += 1
        elif ext in ('.md', '.html'):
            check_links(path, file.read_text(), tracked)
        elif ext == '.temp' and path.is_relative_to('code/balance'):
            data = file.read_bytes()
            if len(data) != 502*2+4 or zlib.crc32(data[:-4]) != int.from_bytes(data[-4:], 'little'):
                raise ValueError(f'{path} — длина или CRC журнала температуры')
        elif ext in ('.bin', '.frames') and path.is_relative_to('code/balance'):
            stats['frames'] += check_binary(path, file.read_bytes())
        else:
            continue
        stats[ext] += 1
    print('Проверено', dict(stats))


if __name__ == '__main__':
    main()
