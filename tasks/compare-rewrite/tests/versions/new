#!/usr/bin/env python3
"""tbljoin - join two tabular files on specified columns

usage: tbljoin [-lr] [-d delimiter] [-k columns] [-n string] [-o file] file1 file2

  -d  column delimiter (default: the first of ^A | , tab space that is in the header)
  -k  comma-delimited list of column names to join on, or name1=name2 for columns
      with different names (default: all columns with the same name)
  -l  left join, -r right join, -lr full outer join (default: inner join)
  -n  value for unmatched columns (default: NA)
  -o  output file (default: stdout)

The first line of the files has the column names. The files don't have to be sorted.
"""
import getopt
import gzip
import re
import sys


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def guess_delim(header):
    for delim in "\x01|,\t ":
        if delim in header:
            return delim
    fail("No delimiter found - please specify")


class Table:
    """The column names and the rows of one file."""

    def __init__(self, name, delim, aliases):
        opener = gzip.open if name.endswith((".gz", ".Z")) else open
        try:
            with opener(name, "rt", encoding="utf-8", errors="surrogateescape") as f:
                lines = f.read().split("\n")[:-1]
        except OSError as e:
            fail(f"Can't open '{name}': {e.strerror}")
        header = lines[0].rstrip("\r\n") if lines else ""
        self.name = name
        self.delim = delim or guess_delim(header)
        self.columns = []
        for column in header.split(self.delim):
            column = re.sub(r"^\s+|\s$", "", column).lower()
            self.columns.append(aliases.get(column, column))
        self.rows = []
        for line in lines[1:]:
            if line:
                self.rows.append(line.split(self.delim))

    def position(self, column):
        """Where the column is."""
        if column not in self.columns:
            fail(f"Error: column name <{column}> not found in file {self.name}")
        return self.columns.index(column)

    def groups(self, keys):
        """The rows for each value of the key columns."""
        def key(row):
            return tuple(cell(row, i) for i in keys)

        rows = self.rows
        if any(key(a) > key(b) for a, b in zip(rows, rows[1:])):
            rows = sorted(rows, key=self.delim.join)
        found = {}
        for row in rows:
            found.setdefault(key(row), []).append(row)
        return found


def cell(row, i):
    return row[i] if row and i < len(row) else ""


def by_value(key):
    """Numbers come first, in their own order, and then the texts."""
    return [(0, float(v), v) if re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", v) else (1, 0, v) for v in key]


def unique(names):
    """Adds a number to a name that is there already."""
    seen, result = set(), []
    for name in names:
        new = name
        if name in seen:
            print(f"Warning: the two input files contain the same non-key column: {name}", file=sys.stderr)
            number = 1
            while f"{name}.{number}" in seen:
                number += 1
            new = f"{name}.{number}"
        seen.add(new)
        result.append(new)
    return result


def join(table1, table2, names, left, right, null):
    """Returns the column names and the rows of the joined table."""
    keys1 = [table1.position(n) for n in names]
    keys2 = [table2.position(n) for n in names]

    # which columns come out: (0, i) is column i of the key, (1, i) of file 1 and (2, i) of file 2
    out = [(0, names.index(n)) for n in table1.columns if n in names] if right else []
    out += [(1, i) for i, n in enumerate(table1.columns) if not right or n not in names]
    out += [(2, i) for i, n in enumerate(table2.columns) if n not in names]
    header = unique([(names, table1.columns, table2.columns)[t][i] for t, i in out])

    def line(key, row1, row2):
        cells = []
        for t, i in out:
            value = cell((key, row1, row2)[t], i)
            # an empty key stays empty if there are several key columns
            if not value and (left or right) and (t or len(names) == 1):
                value = null
            cells.append(value)
        return cells

    rows = []
    groups1, groups2 = table1.groups(keys1), table2.groups(keys2)
    for key in sorted(groups1.keys() | groups2.keys(), key=by_value):
        rows1, rows2 = groups1.get(key, []), groups2.get(key, [])
        if rows1 and rows2:
            rows += [line(key, a, b) for a in rows1 for b in rows2]
        elif rows1 and left:
            rows += [line(key, a, None) for a in rows1]
        elif rows2 and right:
            rows += [line(key, None, b) for b in rows2]
    return header, rows


def main():
    try:
        opts, args = getopt.getopt(sys.argv[1:], "d:k:ln:o:r")
    except getopt.GetoptError as e:
        fail(f"{e}\n{__doc__}")
    opts = dict(opts)
    files = [a for a in args if not a.startswith("-")]
    if len(files) < 2:
        fail(__doc__)

    names, aliases = [], {}
    for spec in opts["-k"].split(",") if opts.get("-k") else []:
        first, _, second = spec.partition("=")
        if second:
            aliases[first] = aliases[second] = second
        names.append(second or spec)

    table1 = Table(files[0], opts.get("-d"), aliases)
    table2 = Table(files[-1], opts.get("-d"), aliases)
    if not names:
        names = [n for n in table1.columns if n in table2.columns]
        print("Using join columns " + ",".join(names), file=sys.stderr)
        if not names:
            fail("Error: no matching columns found")

    header, rows = join(table1, table2, names, "-l" in opts, "-r" in opts, opts.get("-n") or "NA")
    out = open(opts["-o"], "w", encoding="utf-8", errors="surrogateescape", newline="") if opts.get("-o") else sys.stdout
    if out is sys.stdout:
        out.reconfigure(encoding="utf-8", errors="surrogateescape", newline="")
    for row in [header, *rows]:
        out.write(table2.delim.join(row) + "\n")
    out.close()


if __name__ == "__main__":
    main()
