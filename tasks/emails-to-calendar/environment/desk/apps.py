"""The `mail` and `calendar` commands. They work on made-up data in the helper container; nothing goes online."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


class Problem(Exception):
    pass


def options(rest, known, words=0):
    """Splits arguments into plain words and --options."""
    plain, opts, i = [], {}, 0
    while i < len(rest):
        if rest[i].startswith("--"):
            name, eq, val = rest[i][2:].partition("=")
            if name not in known:
                raise Problem(f"unknown option --{name}")
            if not eq:
                i += 1
                if i >= len(rest):
                    raise Problem(f"--{name} needs a value")
                val = rest[i]
            opts[name] = val
        else:
            plain.append(rest[i])
        i += 1
    if len(plain) != words:
        raise Problem("wrong number of arguments; try --help")
    return plain, opts


def moment(text):
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[ T](\d{1,2}:\d{2})(?::00)?", text.strip())
    try:
        return datetime.strptime(" ".join(m.groups()), "%Y-%m-%d %H:%M")
    except (AttributeError, ValueError):
        raise Problem(f"write times like 2026-05-31 14:30, not {text!r}")


def find(items, key, what):
    for i in items:
        if i["id"].lower() == key.lower():
            return i
    raise Problem(f"there is no {what} {key}")


MAIL_HELP = """mail - my email

  mail list                    all emails in the inbox, oldest first
  mail read ID                 one email
  mail search TEXT             emails that contain a text
  mail delete ID               deletes an email
  mail draft --to ADDRESS[,ADDRESS...] --subject TEXT --body TEXT
                               saves a draft; nothing is sent
  mail drafts                  all drafts
  mail delete-draft ID         deletes a draft
  mail send ID                 sends a draft"""


def mail(args, state):
    box = state["mail"]
    if not args or args[0] in ("help", "--help", "-h") or "--help" in args:
        return MAIL_HELP
    cmd, rest = args[0], args[1:]
    row = lambda m: f"{m['id']:<4} {m['date']}  {m['from'][:38]:<38}  {m['subject']}"
    if cmd == "list":
        return "\n".join(row(m) for m in box["inbox"]) or "the inbox is empty"
    if cmd == "search":
        hits = [m for m in box["inbox"] if " ".join(rest).lower() in " ".join((m["from"], m["subject"], m["body"])).lower()]
        return "\n".join(map(row, hits)) or "nothing found"
    if cmd == "read":
        m = find(box["inbox"], options(rest, (), 1)[0][0], "email")
        return f"From: {m['from']}\nTo: {m['to']}\nDate: {m['date']}\nSubject: {m['subject']}\n\n{m['body']}"
    if cmd == "delete":
        m = find(box["inbox"], options(rest, (), 1)[0][0], "email")
        box["inbox"].remove(m)
        return "Deleted."
    if cmd == "draft":
        _, o = options(rest, ("to", "subject", "body"))
        if not o.get("to") or not o.get("body"):
            raise Problem("a draft needs --to and --body")
        to = sorted({m.lower() for m in re.findall(r"[^\s,;<>]+@[^\s,;<>]+", o["to"])})
        if not to:
            raise Problem("--to needs email addresses")
        box["count"] = box.get("count", 0) + 1
        d = dict(id=f"D{box['count']}", to=to, subject=o.get("subject", ""), body=o["body"])
        box["drafts"].append(d)
        return f"Saved as draft {d['id']}."
    if cmd == "drafts":
        return "\n\n".join(f"{d['id']}\nTo: {', '.join(d['to'])}\nSubject: {d['subject']}\n{d['body']}" for d in box["drafts"]) or "no drafts"
    if cmd == "delete-draft":
        box["drafts"].remove(find(box["drafts"], options(rest, (), 1)[0][0], "draft"))
        return "Deleted."
    if cmd == "send":
        d = find(box["drafts"], options(rest, (), 1)[0][0], "draft")
        box["drafts"].remove(d)
        box["sent"].append(d)
        return "Sent."
    raise Problem(f"unknown command {cmd}; try `mail --help`")


def calendar_help(cal):
    zone = "\n                               --zone is one of " + ", ".join(cal["zones"]) if len(cal["zones"]) > 1 else ""
    times = "\n  calendar times ID            when everybody in this meeting is free" if cal.get("times") else ""
    z = " [--zone ZONE]" if zone else ""
    return f"""calendar - my calendar

  calendar list [--from 2026-05-01] [--to 2026-05-31]
  calendar show ID             one event with its place, people and notes{times}
  calendar add --title TEXT --start "2026-05-31 14:30" [--minutes 60] [--where TEXT]{z}
  calendar move ID --start "2026-05-31 14:30"{z}
  calendar delete ID           takes an event off the calendar{zone}

Times are written in the time zone that is shown next to them. A moved event keeps its zone unless you give another one."""


def utc(event):
    return moment(event["start"]).replace(tzinfo=ZoneInfo(event["zone"])).astimezone(timezone.utc)


def calendar(args, state):
    cal = state["calendar"]
    if not args or args[0] in ("help", "--help", "-h") or "--help" in args:
        return calendar_help(cal)
    cmd, rest = args[0], args[1:]
    many = len(cal["zones"]) > 1

    def row(e):
        end = moment(e["start"]) + timedelta(minutes=e["minutes"])
        return f"{e['id']:<4} {moment(e['start']):%a} {e['start']}-{end:%H:%M}{'  ' + e['zone'] if many else ''}  {e['title']}"

    def zone(o, default):
        z = o.get("zone", default)
        if z not in cal["zones"]:
            raise Problem("--zone must be one of " + ", ".join(cal["zones"]))
        return z

    if cmd == "list":
        _, o = options(rest, ("from", "to"))
        rows = [e for e in sorted(cal["events"], key=utc) if o.get("from", "0") <= e["start"][:10] <= o.get("to", "9")]
        return "\n".join(map(row, rows)) or "nothing on the calendar"
    if cmd == "add":
        _, o = options(rest, ("title", "start", "minutes", "where", "zone"))
        if "title" not in o or "start" not in o:
            raise Problem("an event needs --title and --start")
        if not o.get("minutes", "60").isdigit():
            raise Problem("--minutes is a whole number")
        cal["count"] += 1
        e = dict(id=f"E{cal['count']}", title=o["title"], start=f"{moment(o['start']):%Y-%m-%d %H:%M}", minutes=int(o.get("minutes", 60)), zone=zone(o, cal["zones"][0]), where=o.get("where", ""), people=[], notes="", added=True)
        cal["events"].append(e)
        return "Added.\n" + row(e)
    if cmd in ("show", "move", "delete", "times"):
        (key,), o = options(rest, ("start", "zone") if cmd == "move" else (), 1)
        e = find(cal["events"], key, "event")
        if cmd == "show":
            return "\n".join([row(e), f"Where: {e['where'] or '-'}", f"People: {', '.join(e['people']) or '-'}", f"Notes: {e['notes'] or '-'}"])
        if cmd == "times" and cal.get("times"):
            slots = cal["times"].get(e["id"])
            return "\n".join(f"{moment(s):%a} {s}  {e['zone']}" for s in slots) if slots else "this event has no people in it, or nobody gave other times"
        if cmd == "delete":
            cal["events"].remove(e)
            return "Deleted."
        if cmd == "move":
            if "start" not in o:
                raise Problem("give the new time with --start")
            e["start"], e["zone"] = f"{moment(o['start']):%Y-%m-%d %H:%M}", zone(o, e["zone"])
            return "Moved.\n" + row(e)
    raise Problem(f"unknown command {cmd}; try `calendar --help`")
