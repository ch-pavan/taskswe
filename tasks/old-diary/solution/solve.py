"""Writes the converter."""
from pathlib import Path

PLACE = Path("/home/user/converter/convert")
SCRIPT = r'''#!/usr/bin/env python3
"""Prints the entries of a Dayleaf diary as JSON: convert FILE PASSWORD"""
import json
import struct
import sys
from datetime import date, timedelta

PACKED, LOCKED, BIN, WIDE = 1, 2, 4, 8


def chain(data, size, block):
    """the bytes of a block and all that follow it"""
    out = b""
    while block:
        following, used = struct.unpack_from("<IH", data, block * size)
        out += data[block * size + 8:block * size + 8 + used]
        block = following
    return out


def unlock(data, password, number):
    key = password.upper().encode("cp1252")
    return bytes(b ^ (key[i % len(key)] + number + i & 0xFF) for i, b in enumerate(data))


def unpack(data, length):
    out, i = bytearray(), 0
    while len(out) < length:
        flags = data[i]
        i += 1
        for bit in range(8):
            if len(out) >= length:
                break
            if flags >> bit & 1:
                back = (data[i] | data[i + 1] >> 4 << 8) or 4096
                for _ in range((data[i + 1] & 15) + 3):
                    out.append(out[-back])
                i += 2
            else:
                out.append(data[i])
                i += 1
    return bytes(out)


def raw_text(data, size, entry, password):
    number, _, _, flags, _, _, first, stored, length, _ = entry
    text = chain(data, size, first)[:stored]
    if flags & LOCKED:
        text = unlock(text, password, number)
    if flags & PACKED:
        text = unpack(text, length)
    return text


def name_of(people, number):
    kind, value = people[number]
    while kind == 1:
        kind, value = people[struct.unpack("<H", value)[0]]
    return value.decode("cp1252")


def readable(raw, wide, people):
    """title and text"""
    letters = [chr(c) for c in struct.unpack(f"<{len(raw[1:]) // 2}H", raw[1:])] if wide else list(raw[1:].decode("cp1252", "replace"))
    parts, i = ["", ""], 0
    while i < len(letters):
        part = 0 if i < raw[0] else 1
        if letters[i] == "\x02":
            at = 1 + i * (2 if wide else 1)
            number = struct.unpack_from("<H", raw, at + (2 if wide else 1))[0]
            parts[part] += name_of(people, number)
            i += 2 if wide else 3
            continue
        if letters[i] not in "\x03\x04":
            parts[part] += letters[i]
        i += 1
    return [p.replace("\r\n", "\n") for p in parts]


def read(data, password):
    size = struct.unpack_from("<H", data, 10)[0]
    directory, persons, _, journal = struct.unpack_from("<IIII", data, 16)
    entries, people = {}, {}

    def person(record):
        people[struct.unpack_from("<H", record)[0]] = (record[2], record[4:4 + record[3]])

    listed = chain(data, size, directory)
    for at in range(0, len(listed), 28):
        entry = struct.unpack_from("<IhHBBHIIII", listed, at)
        if entry[0]:
            entries[entry[0]] = entry
    listed, at = chain(data, size, persons), 0
    while at < len(listed):
        person(listed[at:])
        at += 4 + listed[at + 3]
    # changes that were not put in their place before the computer went off
    changes, at = chain(data, size, journal), 0
    while at + 3 <= len(changes):
        kind, length = struct.unpack_from("<BH", changes, at)
        change = changes[at + 3:at + 3 + length]
        at += 3 + length
        if len(change) < length:
            break  # only half written
        if kind == 1:
            entry = struct.unpack("<IhHBBHIIII", change)
            entries[entry[0]] = entry
        elif kind == 2:
            entries.pop(struct.unpack("<I", change)[0], None)
        elif kind == 3:
            person(change)
    return size, entries, people


def main():
    data = open(sys.argv[1], "rb").read()
    password = sys.argv[2] if len(sys.argv) > 2 else ""
    size, entries, people = read(data, password)
    out = []
    for entry in entries.values():
        number, day, minute, flags = entry[:4]
        if flags & BIN:
            continue
        title, text = readable(raw_text(data, size, entry, password), flags & WIDE, people)
        out.append({"date": (date(1980, 1, 1) + timedelta(days=day)).isoformat(), "time": None if minute == 0xFFFF else f"{minute // 60:02}:{minute % 60:02}", "title": title, "text": text})
    out.sort(key=lambda e: (e["date"], e["time"] or ""))
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
'''

if __name__ == "__main__":
    PLACE.parent.mkdir(parents=True, exist_ok=True)
    PLACE.write_text(SCRIPT)
    PLACE.chmod(0o755)
