"""Puts the finished app in place."""
import shutil
from pathlib import Path

if __name__ == "__main__":
    shutil.copytree(Path(__file__).parent / "club", "/home/user/club")
