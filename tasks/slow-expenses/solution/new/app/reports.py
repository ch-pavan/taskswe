# reports.py
# The numbers behind the pages Year, History and Entered Twice, and behind
# "Compared with others" on the dashboard. The pages themselves are in routes.py.

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy import func
from .models import db, Expense
from .data import get_categories, load_data


def compared_with_others(user_id: int, year: int, month: int, category_totals: dict) -> list[dict]:
    """
    For each category a user spent money on in this month: what the others spent
    on it, on average. Only people who spent something on it count.
    """
    last_day = date(year, month, monthrange(year, month)[1])
    per_person = (
        db.session.query(Expense.category, func.sum(Expense.amount).label('total'))
        .filter(Expense.expense_date.between(date(year, month, 1), last_day))
        .filter(Expense.user_id != user_id)
        .filter(Expense.category.in_(category_totals))
        .group_by(Expense.category, Expense.user_id)
        .subquery()
    )
    others = {
        category: (average, people)
        for category, average, people in
        db.session.query(per_person.c.category, func.avg(per_person.c.total), func.count())
        .group_by(per_person.c.category)
    }
    rows = []
    for category, mine in category_totals.items():
        average, people = others.get(category, (0.0, 0))
        rows.append({'category': category, 'mine': mine, 'average': average, 'people': people})
    return rows


def year_overview(user_id: int, year: int) -> list[dict]:
    """
    One row per category: the total of each month, of the year and of the year
    before, and the largest expense (the earliest one if several are equal).
    Categories without expenses in both years are left out.
    """
    names = get_categories(user_id)
    found = {name: {'months': [0.0] * 12, 'before': 0.0, 'largest': None, 'any': False} for name in names}
    expenses = (
        Expense.query.filter_by(user_id=user_id)
        .filter(Expense.expense_date.between(date(year - 1, 1, 1), date(year, 12, 31)))
        .order_by(Expense.expense_date.asc(), Expense.id.asc())
    )
    for e in expenses:
        row = found[e.category]
        row['any'] = True
        if e.expense_date.year < year:
            row['before'] += e.amount
            continue
        row['months'][e.expense_date.month - 1] += e.amount
        if row['largest'] is None or e.amount > row['largest'].amount:
            row['largest'] = e
    rows = [
        {
            'category': name,
            'months': row['months'],
            'total': sum(row['months']),
            'before': row['before'],
            'largest': row['largest'].to_dict() if row['largest'] else None,
        }
        for name, row in found.items() if row['any']
    ]
    return sorted(rows, key=lambda r: (-round(r['total'], 2), r['category'].lower()))


def balance_history(user_id: int) -> dict:
    """
    One row per month from the first expense until today, newest first: what was
    spent, the balance at the end, and the lowest balance with its first day.
    Expenses in the future don't count yet.
    """
    data = load_data(user_id)
    today = date.today()
    spent_on = defaultdict(float)
    for e in data['expenses']:
        if e['expense_date'] <= today.isoformat():
            spent_on[date.fromisoformat(e['expense_date'])] += e['amount']
    if not spent_on:
        return {'rows': [], 'salary': data['salary']}

    # The salary comes on the first of each month, starting with the first month that has an expense
    rows, balance, day = [], 0.0, min(spent_on).replace(day=1)
    while day <= today:
        if day.day == 1:
            balance += data['salary']
            rows.append({'month': day.strftime('%Y-%m'), 'spent': 0.0, 'lowest': None})
        row = rows[-1]
        balance -= spent_on.get(day, 0.0)
        row['spent'] += spent_on.get(day, 0.0)
        row['balance'] = balance
        if row['lowest'] is None or round(balance, 2) < row['lowest']:
            row['lowest'], row['lowest_day'] = round(balance, 2), day.isoformat()
        day += timedelta(days=1)
    return {'rows': rows[::-1], 'salary': data['salary']}


def entered_twice(user_id: int) -> list[dict]:
    """
    Pairs of expenses that may be the same one: the same amount, the same
    description apart from capitals and spaces around it, and at most three days
    apart. Newest first.
    """
    expenses = load_data(user_id)['expenses']
    days = [date.fromisoformat(e['expense_date']) for e in expenses]
    names = [e['description'].strip().lower() for e in expenses]
    pairs = []
    for i, a in enumerate(expenses):
        # they are in the order of their dates, so the ones that matter come right after this one
        for j in range(i + 1, len(expenses)):
            apart = (days[j] - days[i]).days
            if apart > 3:
                break
            if names[i] == names[j] and abs(a['amount'] - expenses[j]['amount']) < 0.005:
                pairs.append({'first': a, 'second': expenses[j], 'days': apart})
    return pairs[::-1]
