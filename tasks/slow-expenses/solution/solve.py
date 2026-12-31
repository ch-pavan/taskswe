"""Puts the changed files of the app in place."""
import shutil
from pathlib import Path

if __name__ == "__main__":
    shutil.copytree(Path(__file__).parent / "new", "/home/user/expenses", dirs_exist_ok=True)
