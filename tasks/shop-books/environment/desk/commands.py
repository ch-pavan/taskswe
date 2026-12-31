"""The `books` command. It keeps the entries and never says whether one is right."""
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

ACCOUNTS = {
    "bank": "money at the bank", "cash": "money in the till and the box", "cards": "card sales that the card company still has to pay out", "owed": "what we owe our suppliers", "sales": "what we sold", "refunds": "money given back to customers",
    "goods": "things we sell", "packaging": "bags, boxes, tape, labels", "shipping": "stamps and parcels", "equipment": "large things for the shop", "office": "small things for the shop", "rent": "rent", "power": "electricity", "phone": "phone and internet",
    "insurance": "insurance", "repairs": "repairs", "advertising": "advertising", "fees": "bank and card fees", "discounts": "discounts from suppliers", "start": "carried over from the archive",
}
HELP = """books - the books of the shop

Look
  books list [--from 2025-11-01] [--to 2025-11-30] [--account NAME] [--text WORDS] [--csv]
                             entries, cancelled ones are marked
  books show NUMBER          one entry with everything that was changed
  books accounts             all accounts and what they are for
  books balance [DATE]       what is on each account at the end of that day
  books changes              all changes so far

Change
  books fix NUMBER --rule RULE --doc FILE [--date 2025-11-30] [--from ACCOUNT] [--to ACCOUNT] [--amount 12.30] [--text TEXT]
  books cancel NUMBER --rule RULE --doc FILE
  books restore NUMBER       takes back a cancellation
  books add --date 2025-11-30 --from ACCOUNT --to ACCOUNT --amount 12.30 --text TEXT --rule RULE --doc FILE
  books open NUMBER          marks a payment that is not on the bank statement yet
  books not-open NUMBER      takes the mark away
  books close                closes November; nothing can be changed after this

In an entry, money goes from one account to another: a sale by card goes from sales to cards, a payment from bank to owed.
--rule is one rule number from rules.pdf, --doc is the file that proves the change, or two files with a comma between them."""


class Problem(Exception):
    pass


def new_state():
    return json.loads((Path(__file__).parent / "data.json").read_text())


def options(rest, known, count):
    opts, plain, i = {}, [], 0
    while i < len(rest):
        if rest[i].startswith("--"):
            name, eq, val = rest[i][2:].partition("=")
            if name not in known:
                raise Problem(f"unknown option --{name}")
            if name == "csv":
                opts[name] = True
                i += 1
                continue
            if not eq:
                i += 1
                if i >= len(rest):
                    raise Problem(f"--{name} needs a value")
                val = rest[i]
            opts[name] = val
        else:
            plain.append(rest[i])
        i += 1
    if len(plain) != count:
        raise Problem("give one entry number" if count else f"I don't understand {' '.join(plain)!r}")
    return plain, opts


def day(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise Problem(f"write dates like 2025-11-30, not {text!r}")


def cents(text):
    try:
        c = Decimal(text) * 100
        assert c.is_finite() and c == int(c) and 0 < c < 10**9
        return int(c)
    except (InvalidOperation, AssertionError):
        raise Problem(f"write amounts like 123.45, not {text!r}")


def account(text):
    if text not in ACCOUNTS:
        raise Problem(f"unknown account {text!r}; see `books accounts`")
    return text


def reason(o, files):
    if "rule" not in o or "doc" not in o:
        raise Problem("every change needs --rule and --doc")
    if not re.fullmatch(r"\d{1,2}\.\d{1,2}", o["rule"].strip()):
        raise Problem("--rule must be one rule number such as 2.1")
    docs = sorted({d.strip().rsplit("/", 1)[-1] for d in o["doc"].split(",") if d.strip()})
    if not 1 <= len(docs) <= 2:
        raise Problem("--doc takes one or two files")
    for d in docs:
        if d not in files:
            raise Problem(f"there is no file {d} in the books folder")
    return dict(rule=o["rule"].strip(), docs=docs)


def row(e):
    mark = "  CANCELLED" if e["cancelled"] else "  open" if e["open"] else ""
    return f"{e['id']}  {e['date']}  {e['frm']:>9} to {e['to']:<11} {e['cents'] / 100:>10.2f}  {e['text']}{mark}"


def balances(state, until):
    sums = {a: 0 for a in ACCOUNTS}
    for e in state["entries"]:
        if not e["cancelled"] and e["date"] <= until:
            sums[e["to"]] += e["cents"]
            sums[e["frm"]] -= e["cents"]
    return sums


def run(args, state):
    if not args or args[0] in ("help", "--help", "-h") or "--help" in args:
        return HELP, 0
    cmd, rest = args[0], args[1:]
    entries = state["entries"]

    def find(key):
        for e in entries:
            if e["id"] == key:
                return e
        raise Problem(f"there is no entry {key}")

    if cmd == "list":
        _, o = options(rest, ("from", "to", "account", "text", "csv"), 0)
        a, b, words = day(o["from"]) if "from" in o else "", day(o["to"]) if "to" in o else "9", o.get("text", "").lower()
        acc = account(o["account"]) if "account" in o else None
        some = [e for e in sorted(entries, key=lambda e: (e["date"], int(e["id"]))) if a <= e["date"] <= b and words in e["text"].lower() and (not acc or acc in (e["frm"], e["to"]))]
        if "csv" in o:
            quote = lambda t: '"' + t.replace('"', '""') + '"'
            return "\n".join(["number,date,from,to,amount,text,cancelled,open"] + [f"{e['id']},{e['date']},{e['frm']},{e['to']},{e['cents'] / 100:.2f},{quote(e['text'])},{'yes' if e['cancelled'] else ''},{'yes' if e['open'] else ''}" for e in some]), 0
        return "\n".join([row(e) for e in some] + [f"{len(some)} entries"]), 0
    if cmd == "show":
        (key,), _ = options(rest, (), 1)
        e = find(key)
        done = [f"  {c['what']}: rule {c['rule']}, {', '.join(c['docs'])}" for c in state["changes"] if c["id"] == key]
        return "\n".join([row(e)] + ([f"  {e['note']}"] if e["note"] else []) + done), 0
    if cmd == "accounts":
        return "\n".join(f"{k:<12} {v}" for k, v in ACCOUNTS.items()), 0
    if cmd == "balance":
        until = day(rest[0]) if rest else "2025-11-30"
        return f"At the end of {until}\n" + "\n".join(f"{k:<12} {v / 100:>12.2f}" for k, v in balances(state, until).items()), 0
    if cmd == "changes":
        return "\n".join(f"{c['what']:<8} {c['id']}  rule {c['rule']}, {', '.join(c['docs'])}" for c in state["changes"]) or "nothing was changed", 0
    if cmd in ("fix", "cancel", "restore", "add", "open", "not-open", "close") and state["closed"]:
        raise Problem("November is closed, nothing can be changed")
    if cmd == "add":
        _, o = options(rest, ("date", "from", "to", "amount", "text", "rule", "doc"), 0)
        lost = [f"--{k}" for k in ("date", "from", "to", "amount", "text") if k not in o]
        if lost:
            raise Problem("missing " + ", ".join(lost))
        why = reason(o, state["files"])
        e = dict(id=str(state["next"]), date=day(o["date"]), frm=account(o["from"]), to=account(o["to"]), cents=cents(o["amount"]), text=o["text"], note="", cancelled=False, open=False)
        if e["frm"] == e["to"]:
            raise Problem("the two accounts must be different")
        state["next"] += 1
        entries.append(e)
        state["changes"].append(dict(what="add", id=e["id"], **why))
        return "Added.\n" + row(e), 0
    if cmd == "fix":
        (key,), o = options(rest, ("date", "from", "to", "amount", "text", "rule", "doc"), 1)
        e, why = find(key), reason(o, state["files"])
        if not set(o) - {"rule", "doc"}:
            raise Problem("say what should change: --date, --from, --to, --amount or --text")
        new = dict(e, date=day(o["date"]) if "date" in o else e["date"], frm=account(o["from"]) if "from" in o else e["frm"], to=account(o["to"]) if "to" in o else e["to"], cents=cents(o["amount"]) if "amount" in o else e["cents"], text=o.get("text", e["text"]))
        if new["frm"] == new["to"]:
            raise Problem("the two accounts must be different")
        if e["cancelled"]:
            raise Problem("this entry is cancelled")
        e.update(new)
        state["changes"].append(dict(what="fix", id=key, **why))
        return "Changed.\n" + row(e), 0
    if cmd == "cancel":
        (key,), o = options(rest, ("rule", "doc"), 1)
        e, why = find(key), reason(o, state["files"])
        e.update(cancelled=True, open=False)
        state["changes"].append(dict(what="cancel", id=key, **why))
        return "Cancelled.\n" + row(e), 0
    if cmd in ("restore", "open", "not-open"):
        (key,), _ = options(rest, (), 1)
        e = find(key)
        if cmd == "restore":
            e["cancelled"] = False
        elif cmd == "open" and (e["cancelled"] or "bank" not in (e["frm"], e["to"])):
            raise Problem("only entries of the bank account can be open")
        else:
            e["open"] = cmd == "open"
        return row(e), 0
    if cmd == "close":
        waiting = sum(e["cents"] * ((e["to"] == "bank") - (e["frm"] == "bank")) for e in entries if e["open"] and not e["cancelled"] and e["date"] <= "2025-11-30")
        have = balances(state, "2025-11-30")["bank"] - waiting
        if have != state["statement"]:
            raise Problem(f"the bank account does not match the statement. Without the open payments the books say {have / 100:.2f}, the statement says {state['statement'] / 100:.2f}, difference {(have - state['statement']) / 100:.2f}. Not closed.")
        state["closed"] = True
        return "November is closed.", 0
    raise Problem(f"unknown command {cmd}; try `books --help`")
