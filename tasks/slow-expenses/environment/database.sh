#!/bin/bash
# database.sh SEED PEOPLE : fills PostgreSQL with data.py, as the database server_copy. Runs once, while the image is built
set -euo pipefail
here=$(dirname "$0")
echo "host all all 127.0.0.1/32 trust
local all all trust" > /etc/postgresql/15/main/pg_hba.conf
service postgresql start > /dev/null
createuser -U postgres expenses
createdb -U postgres -O expenses expenses
export PGUSER=expenses DATABASE_URL=postgresql://expenses@127.0.0.1/expenses
cd "$here/first" && python3 -c "from app import create_app; create_app()"
python3 "$here/data.py" "$1" "$2"
psql -q -d expenses -c "select setval('users_id_seq', (select max(id) from users)); select setval('expenses_id_seq', (select max(id) from expenses)); select setval('user_settings_id_seq', (select max(id) from user_settings)); select setval('category_budgets_id_seq', (select max(id) from category_budgets));" > /dev/null
psql -q -U postgres -d expenses -c "vacuum analyze"
psql -q -U postgres -d postgres -c "alter database expenses rename to server_copy"
service postgresql stop > /dev/null
