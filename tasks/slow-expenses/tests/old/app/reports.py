# reports.py
# The numbers behind the pages Year, History and Entered Twice, and behind
# "Compared with others" on the dashboard. The pages themselves are in routes.py.

from calendar import monthrange
from datetime import date, timedelta
from sqlalchemy import extract, func
from .models import db, Expense
from .data import get_categories, load_data


def compared_with_others(user_id: int, year: int, month: int, category_totals: dict) -> list[dict]:
    """
    For each category a user spent money on in this month: what the others spent
    on it, on average. Only people who spent something on it count.
    """
    rows = []
    for category, mine in category_totals.items():
        others = (
            db.session.query(Expense.user_id, func.sum(Expense.amount))
            .filter(Expense.user_id != user_id)
            .filter(Expense.category == category)
            .filter(extract('year', Expense.expense_date) == year)
            .filter(extract('month', Expense.expense_date) == month)
            .group_by(Expense.user_id)
            .all()
        )
        average = sum(total for _, total in others) / len(others) if others else 0.0
        rows.append({'category': category, 'mine': mine, 'average': average, 'people': len(others)})
    return rows


def _category_in_year(user_id: int, category: str, year: int) -> list[Expense]:
    return (
        Expense.query.filter_by(user_id=user_id, category=category)
        .filter(extract('year', Expense.expense_date) == year)
        .order_by(Expense.expense_date.asc(), Expense.id.asc())
        .all()
    )


def year_overview(user_id: int, year: int) -> list[dict]:
    """
    One row per category: the total of each month, of the year and of the year
    before, and the largest expense (the earliest one if several are equal).
    Categories without expenses in both years are left out.
    """
    rows = []
    for category in get_categories(user_id):
        expenses = _category_in_year(user_id, category, year)
        before = _category_in_year(user_id, category, year - 1)
        if not expenses and not before:
            continue
        months = [sum(e.amount for e in expenses if e.expense_date.month == m) for m in range(1, 13)]
        largest = None
        for e in expenses:
            if largest is None or e.amount > largest.amount:
                largest = e
        rows.append({
            'category': category,
            'months': months,
            'total': sum(months),
            'before': sum(e.amount for e in before),
            'largest': largest.to_dict() if largest else None,
        })
    return sorted(rows, key=lambda r: (-round(r['total'], 2), r['category'].lower()))


def _balance_on(day: date, first: date, salary: float, expenses: list) -> float:
    """The salary comes on the first of each month, starting with the first month that has an expense."""
    months = (day.year - first.year) * 12 + day.month - first.month + 1
    limit = day.isoformat()
    return salary * months - sum(e['amount'] for e in expenses if e['expense_date'] <= limit)


def balance_history(user_id: int) -> dict:
    """
    One row per month from the first expense until today, newest first: what was
    spent, the balance at the end, and the lowest balance with its first day.
    Expenses in the future don't count yet.
    """
    data = load_data(user_id)
    today = date.today()
    past = [e for e in data['expenses'] if e['expense_date'] <= today.isoformat()]
    if not past:
        return {'rows': [], 'salary': data['salary']}

    first = date.fromisoformat(past[0]['expense_date']).replace(day=1)
    rows, month = [], first
    while month <= today:
        end = min(month.replace(day=monthrange(month.year, month.month)[1]), today)
        lowest = lowest_day = None
        day = month
        while day <= end:
            balance = round(_balance_on(day, first, data['salary'], data['expenses']), 2)
            if lowest is None or balance < lowest:
                lowest, lowest_day = balance, day
            day += timedelta(days=1)
        rows.append({
            'month': month.strftime('%Y-%m'),
            'spent': sum(e['amount'] for e in past if e['expense_date'][:7] == month.strftime('%Y-%m')),
            'balance': _balance_on(end, first, data['salary'], data['expenses']),
            'lowest': lowest,
            'lowest_day': lowest_day.isoformat(),
        })
        month = (month + timedelta(days=32)).replace(day=1)
    return {'rows': rows[::-1], 'salary': data['salary']}


def entered_twice(user_id: int) -> list[dict]:
    """
    Pairs of expenses that may be the same one: the same amount, the same
    description apart from capitals and spaces around it, and at most three days
    apart. Newest first.
    """
    expenses = load_data(user_id)['expenses']
    pairs = []
    for i, a in enumerate(expenses):
        for b in expenses[i + 1:]:
            if abs(a['amount'] - b['amount']) >= 0.005:
                continue
            if a['description'].strip().lower() != b['description'].strip().lower():
                continue
            apart = date.fromisoformat(b['expense_date']) - date.fromisoformat(a['expense_date'])
            if apart.days <= 3:
                pairs.append({'first': a, 'second': b, 'days': apart.days})
    return pairs[::-1]
