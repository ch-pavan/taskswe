"""The `home` command."""
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from house import DAYS, Problem, check, moment, parse_do, parse_when, play, sunset

HELP = """home - our house

Look
  home status                  what everything is set to right now
  home rules                   all rules
  home preview DATE [--outside DEGREES@23:00-07:00] [--window 14:00-15:00]
                               what the house would do on that day, with everything you have set up so far.
                               You can try out a cold night or an open window. A time after midnight is on the next day.

Change
  home set DEVICE=VALUE        sets a device right now
  home add --name TEXT --when WHEN --do DEVICE=VALUE[,DEVICE=VALUE...]
           [--days mon,tue,...] [--start "2026-05-31 14:30"] [--until "2026-05-31 14:30"]
                               adds a rule; it only works from --start and up to --until
  home change RULE [--name] [--when] [--do] [--days] [--start] [--until]
  home pause RULE --start "2026-05-31 14:30" --until "2026-05-31 14:30"
                               the rule does nothing in that time and works again after it
  home resume RULE             takes away all pauses of a rule
  home delete RULE

WHEN is one of
  06:30                        every day at this time
  sunset, sunset+00:20, sunset-01:00
  "2026-05-31 14:30"           once
  "window opens", "window closes"
  "outside below -5", "outside above 0"    at the moment the temperature crosses this value

A device keeps its value until something changes it. If two rules work in the same minute, the one further down the list wins."""


def new_state():
    return json.loads((Path(__file__).parent / "data.json").read_text())


def line(r):
    w = r["when"]
    when = {"time": lambda: f"{w['minute'] // 60:02d}:{w['minute'] % 60:02d}", "sunset": lambda: "sunset" + (f"{'+' if w['offset'] > 0 else '-'}{abs(w['offset']) // 60:02d}:{abs(w['offset']) % 60:02d}" if w["offset"] else ""),
            "once": lambda: w["at"], "window": lambda: f"window {w['to']}", "outside": lambda: f"outside {w['side']} {w['limit']}"}[w["kind"]]()
    days = "" if len(r["days"]) == 7 else " on " + ",".join(r["days"])
    span = (f" from {r['start']}" if r["start"] else "") + (f" until {r['until']}" if r["until"] else "")
    pauses = "".join(f"  [paused {a} to {b}]" for a, b in r["pauses"])
    return f"{r['id']:<4} {r['name']}: {when}{days}{span} -> " + ", ".join(f"{k}={v}" for k, v in r["do"].items()) + pauses


def options(rest, known):
    out, i = {}, 0
    while i < len(rest):
        name, eq, val = rest[i].partition("=") if rest[i].startswith("--") else (rest[i], "", "")
        if not name.startswith("--") or name[2:] not in known:
            raise Problem(f"unknown option {rest[i]}")
        if not eq:
            i += 1
            if i >= len(rest):
                raise Problem(f"{name} needs a value")
            val = rest[i]
        out[name[2:]] = val
        i += 1
    return out


def days(text):
    out = [d.strip().lower()[:3] for d in text.split(",") if d.strip()]
    if not out or any(d not in DAYS for d in out):
        raise Problem("--days takes mon,tue,wed,thu,fri,sat,sun")
    return [d for d in DAYS if d in out]


def span(text, day):
    m = re.fullmatch(r"(\d\d):(\d\d)-(\d\d):(\d\d)", text)
    if not m:
        raise Problem("write a time span like 14:00-15:30")
    a, b, c, d = map(int, m.groups())
    start = day + timedelta(minutes=a * 60 + b)
    stop = day + timedelta(minutes=c * 60 + d)
    return start, stop if stop > start else stop + timedelta(1)


def run(args, state):
    if not args or args[0] in ("help", "--help", "-h") or "--help" in args:
        return HELP, 0
    cmd, rest = args[0], args[1:]
    devices, rules = state["devices"], state["rules"]

    def rule():
        for r in rules:
            if rest and r["id"].lower() == rest[0].lower():
                return r
        raise Problem("give a rule from `home rules`, such as R1")

    def fill(r, o):
        if "name" in o:
            r["name"] = o["name"]
        if "when" in o:
            r["when"] = parse_when(o["when"])
        if "do" in o:
            r["do"] = parse_do(o["do"], devices)
        if "days" in o:
            r["days"] = days(o["days"])
        for k in ("start", "until"):
            if k in o:
                r[k] = f"{moment(o[k]):%Y-%m-%d %H:%M}" if o[k] else None

    if cmd == "status":
        return f"Now: {moment(state['now']):%A} {state['now']}\n" + "\n".join(f"{k:<16} {state['values'][k]:<8} ({'5-28 degrees' if v == 'degrees' else ' / '.join(v)})" for k, v in devices.items()), 0
    if cmd == "rules":
        return "\n".join(map(line, rules)), 0
    if cmd == "set":
        if len(rest) != 1:
            raise Problem("home set DEVICE=VALUE")
        new = parse_do(rest[0], devices)
        state["values"].update(new)
        return "Set.", 0
    if cmd == "add":
        o = options(rest, ("name", "when", "do", "days", "start", "until"))
        if "when" not in o or "do" not in o:
            raise Problem("a rule needs --when and --do")
        state["count"] += 1
        r = dict(id=f"R{state['count']}", name="rule", when=None, do=None, days=DAYS[:], start=None, until=None, pauses=[])
        fill(r, o)
        rules.append(r)
        return "Added.\n" + line(r), 0
    if cmd == "change":
        r = rule()
        fill(r, options(rest[1:], ("name", "when", "do", "days", "start", "until")))
        return "Changed.\n" + line(r), 0
    if cmd == "pause":
        r, o = rule(), options(rest[1:], ("start", "until"))
        if len(o) != 2:
            raise Problem("a pause needs --start and --until")
        a, b = moment(o["start"]), moment(o["until"])
        if a >= b:
            raise Problem("--until must be later than --start")
        r["pauses"].append([f"{a:%Y-%m-%d %H:%M}", f"{b:%Y-%m-%d %H:%M}"])
        return "Paused.\n" + line(r), 0
    if cmd == "resume":
        r = rule()
        r["pauses"] = []
        return "The rule works again.\n" + line(r), 0
    if cmd == "delete":
        rules.remove(rule())
        return "Deleted.", 0
    if cmd == "preview":
        if not rest:
            raise Problem("home preview 2026-05-31")
        day, o, now = moment(rest[0] + " 00:00"), options(rest[1:], ("outside", "window")), moment(state["now"])
        if not now.date() <= day.date() <= (now + timedelta(60)).date():
            raise Problem("the preview works from today up to 60 days ahead")
        cold = window = None
        if "outside" in o:
            m = re.fullmatch(r"(-?\d+)@(.+)", o["outside"])
            if not m:
                raise Problem("write --outside like -8@23:00-07:00")
            a, b = span(m.group(2), day)
            cold = lambda t: int(m.group(1)) if a <= t < b else 4
        if "window" in o:
            c, d = span(o["window"], day)
            window = lambda t: c <= t < d
        end = day + timedelta(1)
        if "outside" in o:
            end = max(end, b + timedelta(minutes=1))
        out, last = [f"{day:%A} {day:%Y-%m-%d}, sunset {sunset(day):%H:%M}"], None
        for t, s, fired in play(devices, rules, state["values"], now, end, cold, window):
            if t < day:
                last = dict(s)
                continue
            if last is None or t == day or (t == now and last is None):
                out.append(f"{t:%H:%M}  " + ", ".join(f"{k}={v}" for k, v in (last or s).items()))
                last = last or dict(s)
            if fired:
                new = {k: v for k, v in s.items() if last.get(k) != v}
                out.append(f"{t:%H:%M}{'' if t.date() == day.date() else ' (next day)'}  {', '.join(f'{k}={v}' for k, v in new.items()) or 'no change'}  ({', '.join(fired)})")
            last = dict(s)
        return "\n".join(out), 0
    raise Problem(f"unknown command {cmd}; try `home --help`")
