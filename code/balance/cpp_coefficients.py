"""Экспорт коэффициентов двух моделей. На ESP32 решатель Риккати не нужен."""
from pathlib import Path
from force import Force
from settle import position_gain


def export():
    lines = ['// Генератор cpp_coefficients.py. Порядок соответствует Pack.',
             'static constexpr Model models[] = {']
    for name in ('Tattu','Molicel'):
        c = Force(name)
        lines.append('    { // '+name)
        for gain in (c.k,c.base,c.fast,c.return_gain,position_gain(name,26)):
            lines.append('        {'+', '.join(map(repr,gain))+'},')
        lines.append('        '+', '.join(map(repr,(c.linear,c.angular,c.cv,c.cw,c.mass_factor))))
        lines.append('    },')
    return '\n'.join(lines+['};',''])


if __name__=='__main__':
    Path('cpp/models.inc').write_text(export())
