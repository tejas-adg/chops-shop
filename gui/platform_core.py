"""Read-only local instrument measurements; the kernel retains fan control."""
from pathlib import Path

SYS=Path("/sys/class")
def string(p):
    try:return p.read_text().strip()
    except (OSError,UnicodeError):return None

def number(p):
    try:return int(string(p))
    except (TypeError,ValueError):return None

def find(root,key,valid):
    for p in root.glob("*"):
        if string(p/key) in valid:
            return p
    return None

class Sensors:
    def __init__(self):
        self.old=None
        self.cpu=None
        self.zone=find(SYS/"thermal","type",{"cpu-thermal","cpu_thermal"})
        self.cool=find(SYS/"thermal","type",{"pwm-fan","pwmfan"})
        self.fan=find(SYS/"hwmon","name",{"pwmfan","pwm-fan"})

    def sample(self):
        line=(string(Path("/proc/stat")) or "").splitlines()
        try:
            v=list(map(int,line[0].split()[1:9]))
            now=sum(v),v[3]+v[4]
            if self.old and now[0]>self.old[0]:
                self.cpu=max(0.,min(100.,100*(1-(now[1]-self.old[1])/(now[0]-self.old[0]))))
            self.old=now
        except (ValueError,IndexError):pass
        t=number(self.zone/"temp") if self.zone else None
        rpm=number(self.fan/"fan1_input") if self.fan else None
        state=number(self.cool/"cur_state") if self.cool else None
        limit=number(self.cool/"max_state") if self.cool else None
        return (self.cpu, t/1000 if t is not None else None, rpm, state, limit)
