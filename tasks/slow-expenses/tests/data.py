"""data.py SEED PEOPLE : fills the empty database `expenses` with years of made-up expenses. Three people have a lot of them."""
import random
import subprocess
import sys
from datetime import date, timedelta

CATEGORIES = ["Accommodation", "Groceries", "Utilities", "Transport", "Entertainment", "Healthcare", "Education", "Clothes", "Eating out", "Gifts", "Travel", "Other"]
THINGS = {"Accommodation": ["Rent", "Repairs", "Furniture"], "Groceries": ["Supermarket", "Bakery", "Market", "Corner shop"], "Utilities": ["Electricity", "Water", "Internet", "Phone"],
          "Transport": ["Bus ticket", "Fuel", "Train", "Taxi", "100% electric car share"], "Entertainment": ["Cinema", "Concert", "Streaming", "Books"], "Healthcare": ["Pharmacy", "Dentist", "Gym"],
          "Education": ["Course", "Exam fee", "Notebooks"], "Clothes": ["Shoes", "Jacket", "Socks_and_shirts"], "Eating out": ["Café", "Lunch", "Pizza", "Dinner"], "Gifts": ["Flowers", "Birthday present"],
          "Travel": ["Hotel", "Flight", "Museum"], "Other": ["Bank fee", "Post office", "Haircut", "Key"]}


def main(seed, people):
    import bcrypt
    rng = random.Random(seed)
    today = date.today()
    first = today.replace(year=today.year - 7, day=1)
    span = (today - first).days
    password = bcrypt.hashpw(b"expenses", bcrypt.gensalt(4)).decode()
    names = ["sam", "kim", "alex"] + [f"person{i}" for i in range(4, people + 1)] + ["nina", "omar"]  # nina is new, omar only has plans
    copy = lambda table, columns, lines: subprocess.run(["psql", "-q", "-d", "expenses", "-c", f"copy {table} ({columns}) from stdin"], input="".join(lines).encode(), check=True)
    copy("users", "id, username, email, password_hash", [f"{i}\t{n}\t{n}@example.org\t{password}\n" for i, n in enumerate(names, 1)])
    copy("user_settings", "user_id, salary", [f"{i}\t{rng.randint(1800, 5200)}\n" for i in range(1, len(names) + 1) if names[i - 1] != "nina"])
    copy("category_budgets", "user_id, category, amount", [f"{i}\t{c}\t{rng.randint(4, 60) * 10}\n" for i in range(1, people + 1) for c in rng.sample(CATEGORIES + ["Pets"], 4)])
    days = [(first + timedelta(d)).isoformat() for d in range(span + 45)]  # a few are in the future
    firsts = [d for d, day in enumerate(days) if day.endswith("-01")]
    summers = [d for d, day in enumerate(days[:span - 26]) if day.endswith("-07-01")]
    pool = [(c, t) for c in CATEGORIES for t in THINGS[c] if t != "Rent"]
    rows = []
    for user in range(1, people + 1):
        many = user <= 3
        mine = rng.sample(pool, len(pool) if many else 20)
        rent = rng.randint(400, 1100) * 100
        rows += [(user, "Rent", "Accommodation", rent, d) for d in firsts]
        for day in summers:  # a category that only this year has
            rows += [(user, rng.choice(("Hotel", "Flight", "Museum", "Ice cream")), "Summer " + days[day][:4], rng.randint(400, 60000), day + rng.randint(0, 25)) for _ in range(rng.randint(3, 8))]
        for _ in range(rng.randint(5500, 7000)):
            c, t = mine[int(rng.random() ** 1.5 * len(mine))]
            day = int(rng.random() * (span + 40))
            cents = int(rng.random() ** 2 * 18000) + 90
            if rng.random() < 0.06:  # many equal amounts, so that some look as if they were entered twice
                cents = rng.choice((450, 990, 1250, 2000))
            twice = rng.random() < 0.012
            if twice and rng.random() < 0.3:  # an amount from another currency, with a third decimal
                cents = cents // 10 * 10 + 9.4
            rows.append((user, t, c, cents, day))
            if twice:
                rows.append((user, rng.choice((t, t.upper(), t + " ", t.lower())), rng.choice((c, c, "Other")), cents + 0.4 * (cents % 1 > 0), min(day + rng.randint(0, 5), span + 40)))
    rows += [(people + 2, "Flight", "Travel", 41200, span + 20), (people + 2, "Hotel", "Travel", 30550, span + 22)]
    rng.shuffle(rows)
    copy("expenses", "user_id, description, category, amount, expense_date, created_at", (f"{u}\t{t}\t{c}\t{round(a / 100, 3)}\t{days[d]}\t{days[d]} 12:00:00\n" for u, t, c, a, d in rows))
    print(len(rows), "expenses of", len(names), "people")


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
