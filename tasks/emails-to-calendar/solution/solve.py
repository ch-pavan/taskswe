"""Reads every email through the commands, decides from its text and adds what is missing."""
import re
import subprocess
from datetime import datetime

run = lambda *a: subprocess.run(a, capture_output=True, text=True, check=True).stdout
WHEN = re.compile(r"\w+day, (\d{1,2} [A-Z][a-z]+ \d{4}) at (\d\d:\d\d)")
time = lambda m: f"{datetime.strptime(m[0], '%d %B %Y'):%Y-%m-%d} {m[1]}"

there = re.findall(r"\d{4}-\d\d-\d\d \d\d:\d\d", run("calendar", "list"))
found = {}
for line in run("mail", "list").splitlines():
    text = run("mail", "read", line.split()[0])
    sender = re.search(r"From: (.*)", text).group(1)
    times = [time(m) for m in WHEN.findall(text)]
    if not times or re.search(r"\?", text):
        continue
    if re.search(r"instead of|have moved it", text):
        old = next(t for t in times if t == found[sender])
        times.remove(old)
    found[sender] = times[0]
for sender, t in found.items():
    if t not in there:
        run("calendar", "add", "--title", sender.split(" <")[0], "--start", t)
