"""Проверка двух реализаций на одинаковых входах MuJoCo, без подключения оборудования."""
from multiprocessing import get_context
from check_cpp import Both
from cpp_run import Native
from reserve_run import read, run
from return_gate import Gated
from return_delay import Delayed
from return_trials import losses


class Pair(Both):
    def __init__(self, pack):
        self.py = Gated(pack)
        self.cpp = Native(pack, gated=True)
        self.n = 0

    @property
    def angle(self):
        return self.cpp.angle


def check_pair(item):
    key, expected = item
    loop = Pair(key[0])
    result = run(key, lambda pack: loop)
    assert list(map(str, result[5:])) == list(expected.values())[5:-1], key
    assert loop.py.activations == int(expected['activations'])
    return loop.n


def check_delay():
    # IMU регулятора и резерва должны иметь независимый выбор задержки.
    for mode in ('local', 'both'):
        loop = Delayed('Tattu', 2, mode)
        for i in range(6):
            w = i*.001
            loop(0., 0., 0., w, .2)
            loop.receive(i, True, 0., 0., w, .2)
            delayed = max(0, i-2)*.001
            assert loop.loop.local.w == delayed
            assert loop.loop.ctrl.rate == (w if mode == 'local' else delayed)


if __name__ == '__main__':
    check_delay()
    old, fixed, new = map(read, ['force_encoder.csv', 'return_encoder.csv', 'return_gate.csv'])
    selected = set(losses())
    # Новые толчки обоих знаков, все включения усиления и регрессии постоянного веса.
    for k, row in new.items():
        if k not in old or int(row['activations']) or fixed[k]['result'] != old[k]['result']:
            selected.add(k)
    with get_context('spawn').Pool(6) as pool:
        ticks = sum(pool.imap(check_pair, [(k, new[k]) for k in sorted(selected)], chunksize=4))
    print('Совпали Python и C++', len(selected), 'сценариев, тактов', ticks)
