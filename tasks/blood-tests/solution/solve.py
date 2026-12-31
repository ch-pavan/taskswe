"""Reads every report, keeps the ones that count and writes results.csv in the units of tests.csv."""
import csv
import re
import subprocess
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path

LABS = Path("/home/user/labs")
me, born = (LABS / "me.txt").read_text().splitlines()[:2]
born = datetime.strptime(born[5:], "%d %B %Y").date()
tests = []
for t in csv.DictReader((LABS / "tests.csv").open()):
    other, factor = re.match(r"(\S+) x (\S+) =", t["convert"]).groups()
    for name in [t["test"], *t["other_names"].split("; ")]:
        tests.append((name, t["test"], t["unit"], other, D(factor)))
tests.sort(key=lambda t: -len(t[0]))
DAY = r"(\d{1,2} [A-Z][a-z]+ \d{4}|\d{4}-\d\d-\d\d|\d\d\.\d\d\.\d{4})"


def day(s):
    for form in ("%d %B %Y", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, form).date()
        except ValueError:
            pass


def plain(s):
    return " " + re.sub(r"[:,()]+(?= |$)|\(", " ", s.strip()).replace("  ", " ").strip() + " "


def read(p):
    return subprocess.run(["tesseract", str(p), "-", "--psm", "6"] if p.suffix == ".jpg" else ["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout


reports, replaced = [], set()
for p in sorted((LABS / "reports").iterdir()):
    t = read(p)
    flat = re.sub(r"\s+", " ", t)
    if day(re.search(r"(?:Born:|[Dd]ate of birth:?) " + DAY, flat).group(1)) != born:
        continue
    if m := re.search(r"Replaces report (\d{4}-\d{5})", flat):
        replaced.add(m.group(1))
        flat = flat.replace(m.group(0), "")
    number = re.search(r"(?:Report number:|Report|No\.) (\d{4}-\d{5})", flat).group(1)
    taken = day(re.search(r"(?:Blood taken:|collected|Collection date:) " + DAY, flat).group(1))
    reports.append((number, taken, t))
out = []
for number, taken, text in reports:
    if number in replaced:
        continue
    for line in text.splitlines():
        line = plain(re.sub(r"(?<=\d),(?=\d)", ".", line))
        hit = next((t for t in tests if plain(t[0]) in line), None)
        if not hit or "not ready" in line:
            continue
        name, test, unit, other, factor = hit
        used = unit if f" {unit} " in line else other
        k = D(1) if used == unit else factor
        rest = line.replace(plain(name), " ", 1).replace(f" {used} ", " | ", 1)
        if m := re.search(r"(\d+(?:\.\d+)?) (?:-|to) (\d+(?:\.\d+)?)", rest):
            low, high = D(m.group(1)), D(m.group(2))
        else:
            m = re.search(r"up to (\d+(?:\.\d+)?)", rest)
            low, high = None, D(m.group(1))
        value = D(re.search(r"\d+(?:\.\d+)?", rest.replace(m.group(0), " ")).group(0))
        flag = "low" if low is not None and value < low else "high" if value > high else "normal"
        show = lambda x: "" if x is None else str(round(x * k, 3))
        out.append([taken, test, show(value), unit, show(low), show(high), flag])
with (LABS / "results.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "test", "value", "unit", "low", "high", "flag"])
    w.writerows(sorted(out, key=lambda r: (r[0], r[1])))
