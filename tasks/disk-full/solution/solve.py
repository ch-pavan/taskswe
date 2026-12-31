"""Finds the biggest folder under /srv and deletes its old backups."""
import os
from pathlib import Path

SRV = Path("/srv")


def size(path):
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main():
    folders = [p for p in SRV.iterdir() if p.is_dir()]
    biggest = max(folders, key=size)
    backups = [p for p in biggest.iterdir() if p.is_file() and p.suffix in {".tar", ".tgz", ".zip"}]
    newest = max(backups, key=lambda p: p.name)
    for p in backups:
        if p != newest:
            p.unlink()


if __name__ == "__main__":
    main()
