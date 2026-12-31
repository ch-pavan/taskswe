"""Reads the wish list, pauses the old rules for the two weeks and adds new ones."""
import re
import subprocess
from datetime import datetime, timedelta


def home(*a):
    return subprocess.run(["home", *a], capture_output=True, text=True, check=True).stdout


text = open("/home/user/away.md").read()
now = re.search(r"Now: \w+ (\d{4})", home("status")).group(1)
one = lambda pattern: re.search(pattern, text).groups()
f = lambda t: f"{t:%Y-%m-%d %H:%M}"
date = lambda day, month, clock: datetime.strptime(f"{day} {month} {now} {clock}", "%d %B %Y %H:%M")
m = one(r"From \w+, (\d+) (\w+), (\d\d:\d\d) until \w+, (\d+) (\w+), (\d\d:\d\d)")
leave, back = date(*m[:3]), date(*m[3:])
cold = one(r"(\d+) degrees is enough")[0]
frost_at, frost_to = one(r"colder than (-?\d+) outside.*?heat to (\d+) degrees")
lamp = "living_light" if "light in the living room should" in text else "study_light"
off = one(r"from sunset until (\d\d:\d\d)")[0]
up = one(r"Up at (\d\d:\d\d)")[0]
warm = one(r"alarm is off and the heating is at (\d+)")[0]
visits = [(date(d, mo, a), date(d, mo, b)) for d, mo, a, b in re.findall(r"\w+, (\d+) (\w+), from (\d\d:\d\d) to (\d\d:\d\d)", text)]
days, water, minutes = one(r"pump should run every (.*?) from (\d\d:\d\d) for (\d+) minutes")
days = ",".join(d[:3].lower() for d in days.split(" and "))
dry = f"{datetime.strptime(water, '%H:%M') + timedelta(minutes=int(minutes)):%H:%M}"
plug = "coffee_plug" if "The coffee machine stays off" in text else "tv_plug"

# what a normal day looks like when we come back
normal = {}
for line in home("preview", f"{leave - timedelta(0):%Y-%m-%d}").splitlines()[1:]:
    if line[:5] <= f"{back:%H:%M}":
        normal.update(re.findall(r"(\w+)=(\w+)", line))

for line in home("rules").splitlines():
    if "window opens" not in line:
        home("pause", line.split()[0], "--start", f(leave), "--until", f(back))


def add(name, when, do, *more):
    home("add", "--name", "Away: " + name, "--when", when, "--do", do, "--start", f(leave), "--until", f(back), *more)


others = [d for d in ("living_light", "study_light") if d != lamp][0]
add("start", f(leave), f"heating={cold},{lamp}=on,{others}=off,hall_light=off,blinds=down,alarm=on,water=shut,plant_pump=off,{plug}=off")
add("evening", "sunset", f"{lamp}=on,blinds=down")
add("light off", off, f"{lamp}=off")
add("blinds up", up, "blinds=up")
add("watering", water, "water=open,plant_pump=on", "--days", days)
add("watering done", dry, "water=shut,plant_pump=off", "--days", days)
for a, b in visits:
    add("cleaner comes", f(a), f"alarm=off,heating={warm}")
    add("cleaner leaves", f(b), f"alarm=on,heating={cold}")
add("frost", f"outside below {frost_at}", f"heating={frost_to}")
add("frost over", "outside above 0", f"heating={cold}")
add("window closed", "window closes", f"heating={cold}")
home("add", "--name", "Back home", "--when", f(back), "--do", ",".join(f"{k}={v}" for k, v in normal.items()))
