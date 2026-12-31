import csv
from pathlib import Path

DATA = Path(__file__).with_name("readings.csv")

totals = {}
counts = {}

with open(DATA) as f:
    for row in csv.DictReader(f):
        room = row["room"]
        temp = float(row["temp"])
        totals[room] = totals.get(room, 0) + temp
        counts[room] = counts.get(room, 0) + 1

for room in sorted(totals):
    average = totals[room] / counts[room]
    print(f"{room}: {average:.1f}")
