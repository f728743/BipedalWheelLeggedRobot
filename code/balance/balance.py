"""Продольный баланс без проскальзывания. СИ, момент на одно колесо."""
import csv
import math
import mujoco as mj
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = .098665
DT = .005


def model(total, h, offset=0, incline=0, *, inertia=None):
    slope = math.radians(incline)
    m = total - .9
    i = m * .13**2 if inertia is None else inertia
    return mj.MjModel.from_xml_string(f"""
    <mujoco>
      <option timestep="{DT}" integrator="RK4"/>
      <worldbody>
        <body pos="0 0 {R}">
          <joint type="slide" axis="{math.cos(slope)} 0 {math.sin(slope)}" armature=".25"/>
          <inertial pos="0 0 0" mass=".9" diaginertia=".01 .01 .01"/>
          <body>
            <joint type="hinge" axis="0 1 0"/>
            <inertial pos="{offset} 0 {h}" mass="{m}" diaginertia="{i} {i} {i}"/>
          </body>
        </body>
      </worldbody>
    </mujoco>""")


def step(m, d, u, *, radius=R):
    d.qfrc_applied[:] = (2*u/radius, -2*u)
    mj.mj_step(m, d)
    return (*d.qpos, *d.qvel)


def gain(m, weights=(10, 100, 4, 1)):
    def column(z):
        d = mj.MjData(m)
        d.qpos[:] = z[:2]
        d.qvel[:] = z[2:4]
        return np.array(step(m, d, z[4])) / 1e-6

    ab = np.column_stack([column(z) for z in np.eye(5)*1e-6])
    a, b = ab[:, :4], ab[:, 4:]
    q = np.diag(weights)
    p = q
    for _ in range(5000):
        k = (b.T @ p @ a) / (1 + b.T @ p @ b)
        new = q + a.T @ p @ (a - b @ k)
        if np.max(abs(new-p)) < 1e-8:
            assert max(abs(np.linalg.eigvals(a-b@k))) < 1
            return tuple(k[0])
        p = new
    raise RuntimeError("DARE")


def run(m, k, angle=3, cap=.4, delay=0, quantum=0, seconds=5):
    d = mj.MjData(m)
    d.qpos[1] = math.radians(angle)
    x, p, v, w = 0, d.qpos[1], 0, 0
    queue = [0.] * (delay//5)
    trace = []
    ok = True
    for n in range(seconds*200):
        u = -(k[0]*x + k[1]*p + k[2]*v + k[3]*w)
        if quantum:
            u = round(u/quantum)*quantum
        queue.append(max(-cap, min(cap, u)))
        applied = queue.pop(0)
        x, p, v, w = step(m, d, applied)
        deg = math.degrees(p)
        trace.append(((n+1)*DT, x, deg, v, applied, int(abs(applied)>=cap)))
        if abs(deg) >= 30:
            return False, np.array(trace)
        if n >= 599 and (abs(deg)>1 or abs(x)>.1 or abs(v)>.05):
            ok = False
    return ok, np.array(trace)


if __name__ == "__main__":
    fig, axes = plt.subplots(4, 1, sharex=True, figsize=(8, 7))
    with open("results.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("pack h_m angle_deg cap_Nm delay_ms step_Nm seconds pass peak_deg peak_m peak_Nm".split())
        for pack, mass in [('Tattu', 3.867), ('Molicel', 4.512)]:
            k = gain(model(mass, .18))
            for h in [.18, .13, .23]:
                m = model(mass, h)

                def trial(a=3, c=.4, l=0, s=0, t=5):
                    ok, tr = run(m, k, a, c, l, s, t)
                    out.writerow([pack,h,a,c,l,s,t,int(ok),*np.max(abs(tr[:,[2,1,4]]),axis=0).round(6)])
                    return ok, tr

                for a in [1,3,5,8]:
                    for c in [.096,.15,.2,.25,.3,.4,.6,.8,1,1.5,2]:
                        trial(a,c)
                if h != .18:
                    continue
                assert run(m,k,0)[0] and not run(m,k,3,0)[0]
                for l in range(5,105,5):
                    trial(l=l)
                    trial(c=.096,l=l,t=30)
                for s in [.001,.005,.01,.02,.04,.08,.1,.2]:
                    trial(s=s)
                for c in [.096,.4]:
                    ok, tr = trial(c=c,t=30)
                    print(pack,c,ok,tr[-1,0])
                    for ax,j in zip(axes,[2,3,4,5]):
                        ax.plot(tr[:,0],tr[:,j],label=f"{pack}  {c} Н·м")
    for ax,label in zip(axes,["Наклон, °","Скорость, м/с","Момент, Н·м","Насыщение"]):
        ax.set_ylabel(label)
        ax.grid(alpha=.25)
    axes[0].legend(ncol=2)
    axes[-1].set(xlim=(0,2),xlabel="Время, с")
    fig.suptitle("Отклонение 3° • без задержки • первые 2 с или до отсечки 30°")
    fig.tight_layout()
    fig.savefig("balance.png",dpi=140)
