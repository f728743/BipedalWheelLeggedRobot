"""Прогноз от метки IMU по истории отправленных команд. Только модель."""
from collections import deque
from math import copysign
from balance import DT, R
from force import Force
from margin import packs
from return_gate import Gated
from settle import Settle


class Projection:
    def __init__(self, pack, age, lag=2):
        # Линеаризация при фиксированной высоте на ровном полу.
        m = packs[pack] - .9
        total = m + 1.15  # 0,9 кг колёс и 0,25 кг приведённой инерции.
        h = .18
        inertia = m*(.13**2 + h*h)
        self.configure(m, total, h, inertia)
        self.age = age
        self.commands = deque([0.]*(age+lag), maxlen=age+lag)
        self.gap = 0.

    def configure(self, m, total, h, inertia):
        """Масса корпуса, приведённая масса, плечо ЦМ и инерция вокруг оси колёс."""
        det = total*inertia - (m*h)**2
        self.av = -m*h*m*9.81*h/det
        self.aw = total*m*9.81*h/det
        self.bv = 2*(inertia/R + m*h)/det
        self.bw = -2*(total + m*h/R)/det
        self.fv = (inertia - m*h*h)/det
        self.fw = (total-m)*h/det

    def sent(self, command):
        # Номинальная мёртвая зона и выбор люфта. Доставки и пульсации неизвестны.
        u = copysign(max(0., abs(command)-.01), command)
        if u:
            delta = copysign(.125, u)-self.gap
            self.gap += max(-.125, min(.125, delta))
            u *= max(0., 1-abs(delta)/.125)
        self.commands.append(u)

    def advance(self, x, p, v, w, force=0.):
        for i in range(self.age):
            u = self.commands[i]
            a = self.av*p + self.bv*u + self.fv*force
            b = self.aw*p + self.bw*u + self.fw*force
            x += DT*(v+.5*DT*a)
            p += DT*(w+.5*DT*b)
            v += DT*a
            w += DT*b
        return x, p, v, w


class TimedForce(Force):
    def __call__(self, x, p, v, w, cap):
        self.encoder.append((x, v))
        x, v = self.encoder.popleft()
        x, v = self.estimate(x, p, v, w)
        if self.projection:
            force = 0.
            if (self.use_force and abs(self.force) > 1.4
                    and abs(self.initial_offset-self.request) < .02):
                force = self.force
            x, p, v, w = self.projection.advance(x, p, v, w, force)
        self.x_hat, self.v_hat = x, v
        return Settle.__call__(self, x, p, v, w, cap)


class Timed(Gated):
    """Модель канала с известным постоянным возрастом IMU в тактах по 5 мс."""
    controller = TimedForce

    def __init__(self, pack, age, mode='state', lag=2, *, sensor_age=None):
        if (type(age) is not int or not 0 <= age <= 4
                or type(lag) is not int or lag not in (1, 2, 3)):
            raise ValueError('Недопустимый возраст IMU или задержка команды')
        if mode not in ('raw', 'align', 'input', 'state', 'force', 'local', 'dual'):
            raise ValueError(mode)
        super().__init__(pack)
        # Отдельная очередь имитирует канал, её глубина регулятору неизвестна.
        if sensor_age is None:
            sensor_age = age
        if type(sensor_age) is not int or not 0 <= sensor_age <= 4:
            raise ValueError('Недопустимая задержка канала')
        self.imu = deque(maxlen=sensor_age+1)
        self.forecast = Projection(pack, age, lag)
        project = mode in ('state', 'force', 'local', 'dual')
        self.ctrl.projection = self.forecast if project else None
        self.ctrl.use_force = mode in ('force', 'dual')
        self.backup = Projection(pack, age, 0) if mode in ('local', 'dual') else None
        self.project_input = mode == 'input'
        # Очередь энкодера в Loop даёт задержку 2 такта. Если IMU старше,
        # отложим более свежие пакеты в тех ветвях, где нужен прогноз.
        extra = max(0, age-2) if mode == 'align' or project else 0
        if mode == 'align' or project:
            self.ctrl.age = max(0, 2-age)
        self.ctrl.encoder = deque([(0., 0.)]*extra)
        self.backup_encoder = self.ctrl.encoder.copy()

    def __call__(self, x, p, v, w, cap):
        self.imu.append((p, w))
        p, w = self.imu[0]
        if self.project_input:
            _, p, _, w = self.forecast.advance(0., p, 0., w)
        cmd = super().__call__(x, p, v, w, cap)
        self.forecast.sent(cmd)
        return cmd

    def apply(self, n, fresh, held, p, w, cap):
        if not self.backup:
            return super().apply(n, fresh, held, *self.imu[0], cap)
        # Резерв знает только выход приёмника и местные измерения.
        self.backup_encoder.append((self.local_x, self.local_v))
        x, v = self.backup_encoder.popleft()
        p, w = self.imu[0]
        x, p, v, w = self.backup.advance(x, p, v, w)
        u = self.local.update(n, fresh, held, x, p, v, w, cap)
        self.backup.sent(u)
        return u
