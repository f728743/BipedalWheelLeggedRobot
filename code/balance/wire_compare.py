"""Одинаковые критерии для двоичных журналов SPI и I²C."""
from spi_compare import modes, describe, decode, shifts, np, Path, csv
from collections import Counter

def metrics(path):
    data = Path(path).read_bytes()
    if len(data) != 4400000:
        raise ValueError(path)
    r = decode(data)
    n, flags = r[:,14:].T
    errors = (flags & 192) != 0
    assert np.all((n >= 1) & (n <= 7))
    assert np.all((flags[errors] & 32) != 0)
    pairs = r[~errors]
    delta = abs(pairs[:,:6] - pairs[:,6:12])
    jump = (delta[:,:3].max(1)>2048) | (delta[:,3:].max(1)>5243)
    print(path, Counter(n.tolist()), Counter(flags.tolist()))
    return [*describe(r), int(n.sum()), sum(errors), sum(n>2),
            sum(delta.any(1)), sum(jump), len(shifts(pairs)),
            sum((flags&8)!=0), sum((flags&7)!=0)]

if __name__ == '__main__':
    results = [(f'SPI {mhz} MHz',*metrics(path)) for mhz,path in modes]
    results.append(('I2C 400 kHz',*metrics('wire/repeat.bin')))
    with open('wire/compare.csv','w',newline='') as out:
        writer = csv.writer(out,lineterminator='\n')
        writer.writerow(('bus ticks rejected mean_us p99_us max_us min_period_us max_period_us '
                         'misses reads errors extra_ticks changed large shifts no_ready guard').split())
        writer.writerows(results)
