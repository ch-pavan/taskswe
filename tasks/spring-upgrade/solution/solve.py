"""Puts the changed files in place."""
import shutil
from pathlib import Path

PROJECT = Path("/home/user/expense-tracker")
if __name__ == "__main__":
    shutil.copytree(Path(__file__).parent / "new", PROJECT, dirs_exist_ok=True)
    (PROJECT / "src/main/java/com/shreeharibi/expensetracker/config/SpringFoxConfiguration.java").unlink()
