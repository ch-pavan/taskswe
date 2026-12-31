"""Reads each contract and writes cancel_dates.csv."""
import csv
import re
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path("/home/user/contracts")
DAY = r"(\d{1,2} [A-Z][a-z]+ \d{4}|[A-Z][a-z]+ \d{1,2}, \d{4})"
WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()


def day(s):
    for form in ("%d %B %Y", "%B %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, form).date()
        except ValueError:
            pass
    raise ValueError(s)


def months_before(end, n, on=None):
    y, m = divmod(end.year * 12 + end.month - 1 - n, 12)
    return date(y, m + 1, on or end.day)


def answer(raw):
    raw = re.sub(r"\n+[^\n]+\n+Page \d+\s*", "\n", raw)  # footers
    t = re.sub(r"\s+", " ", raw)
    part = re.sub(r"\s+", " ", re.search(r"The contract start(?:s|ed) on .*?(?=\n\n|$)", raw, re.S).group(0))
    if "until the date on the first page" in part:
        end = day(re.search(r"End of the current term " + DAY, t).group(1))
    else:
        end = day(re.search(r"runs until " + DAY, part).group(1))
    if re.search(r"sign a new contract|sign a new agreement|has no further effect", part):
        return "no", "none"
    number = r"(\d+|" + "|".join(WORDS) + ")"
    if m := re.search(r"(?:by|until) the (\d+)th of the month", part):
        return "yes", months_before(end, 1, int(m.group(1)))
    if m := re.search(number + r" (day|week|month)s?(?: to the day)? before", part):
        n = int(m.group(1)) if m.group(1).isdigit() else WORDS.index(m.group(1))
        return "yes", months_before(end, n) if m.group(2) == "month" else end - timedelta(n * (7 if m.group(2) == "week" else 1))
    return "yes", "not stated"


with open("/home/user/cancel_dates.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow(["file", "renews", "last_day"])
    for path in sorted(ROOT.glob("*.pdf")):
        text = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True, check=True).stdout
        out.writerow([path.name, *answer(text)])
