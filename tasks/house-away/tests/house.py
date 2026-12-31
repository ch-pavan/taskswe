"""A made-up house: devices, rules and the clock. Used by the `home` command, by the preview and by the grading."""
import re
from datetime import datetime, timedelta

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class Problem(Exception):
    pass


def moment(text):
    try:
        return datetime.strptime(text.strip().replace("T", " ")[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        raise Problem(f"write dates and times like \"2026-05-31 14:30\", not {text!r}")


def sunset(day):
    """Good enough for a made-up place: earliest in the middle of December."""
    away = abs((day - datetime(day.year, 12, 13)).days)
    return day.replace(hour=0, minute=0) + timedelta(minutes=15 * 60 + 52 + min(away, 365 - away) * 1.6 // 1)


def parse_when(text):
    """'06:30' | 'sunset' | 'sunset+00:20' | '2026-05-31 14:30' | 'window opens|closes' | 'outside below|above N'"""
    t = " ".join(text.lower().split())
    if re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", t):
        return {"kind": "time", "minute": int(t.split(":")[0]) * 60 + int(t.split(":")[1])}
    if m := re.fullmatch(r"sunset(?: ?([+-]) ?(\d{1,2}):([0-5]\d))?", t):
        off = 0 if not m.group(1) else (int(m.group(2)) * 60 + int(m.group(3))) * (1 if m.group(1) == "+" else -1)
        return {"kind": "sunset", "offset": off}
    if re.fullmatch(r"\d{4}-\d\d-\d\d[ t]\d\d:\d\d", t):
        return {"kind": "once", "at": f"{moment(t.replace('t', ' ')):%Y-%m-%d %H:%M}"}
    if t in ("window opens", "window closes"):
        return {"kind": "window", "to": t.split()[1]}
    if m := re.fullmatch(r"outside (below|above) (-?\d+)", t):
        return {"kind": "outside", "side": m.group(1), "limit": int(m.group(2))}
    raise Problem(f"I don't understand the time or event {text!r}; see `home --help`")


def parse_do(text, devices):
    out = {}
    for part in text.split(","):
        name, eq, value = part.strip().partition("=")
        if name not in devices or not eq:
            raise Problem(f"unknown device or missing value in {part.strip()!r}; see `home status`")
        out[name] = check(name, value.strip().lower(), devices)
    return out


def check(name, value, devices):
    kind = devices[name]
    if kind == "degrees":
        if not re.fullmatch(r"\d{1,2}", value) or not 5 <= int(value) <= 28:
            raise Problem(f"{name} takes whole degrees from 5 to 28")
        return int(value)
    if value not in kind:
        raise Problem(f"{name} can be {' or '.join(kind)}")
    return value


def play(devices, rules, state, start, end, outside=None, window=None):
    """Runs the house minute by minute. Yields (time, state after this minute, rules that fired). A rule for an event fires at the moment it happens."""
    outside, window = outside or (lambda t: 4), window or (lambda t: False)
    state, t = dict(state), start
    was_out, was_open = outside(start - timedelta(minutes=1)), window(start - timedelta(minutes=1))
    ready = [(r, r["start"] and moment(r["start"]), r["until"] and moment(r["until"]), [(moment(a), moment(b)) for a, b in r["pauses"]], r["when"]["kind"] == "once" and moment(r["when"]["at"])) for r in rules]
    down = {}
    while t < end:
        now_out, now_open, minute, day = outside(t), window(t), t.hour * 60 + t.minute, DAYS[t.weekday()]
        if t.date() not in down:
            s = sunset(t)
            down = {t.date(): s.hour * 60 + s.minute}
        fired = []
        for r, a, b, pauses, at in ready:
            w = r["when"]
            k = w["kind"]
            hit = (k == "time" and w["minute"] == minute or k == "sunset" and down[t.date()] + w["offset"] == minute or k == "once" and at == t
                   or k == "window" and now_open != was_open and now_open == (w["to"] == "opens")
                   or k == "outside" and (was_out >= w["limit"] > now_out if w["side"] == "below" else was_out <= w["limit"] < now_out))
            if hit and day in r["days"] and (a is None or t >= a) and (b is None or t < b) and not any(x <= t < y for x, y in pauses):
                state.update(r["do"])
                fired.append(r["id"])
        yield t, state, fired
        was_out, was_open, t = now_out, now_open, t + timedelta(minutes=1)
