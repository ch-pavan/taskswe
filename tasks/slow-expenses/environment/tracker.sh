#!/bin/bash
# tracker up|down|fresh|log : runs the expense tracker as on the server
export DATABASE_URL=postgresql://expenses@127.0.0.1/expenses WEB_CONCURRENCY=2 PORT=${PORT:-5001} PGUSER=postgres
project=${PROJECT:-/home/user/expenses}
stop() { pkill -f "[g]unicorn.*app:create_app" && sleep 1; }
database() { service postgresql status > /dev/null || service postgresql start > /dev/null; until pg_isready -q; do sleep 0.2; done; }
fresh() { dropdb --if-exists --force expenses 2> /dev/null; createdb -O expenses -T server_copy -S file_copy expenses; }
case $1 in
  up)
    database; psql -lqt | cut -d '|' -f 1 | grep -qw expenses || fresh
    stop; cd "$project" && setsid bash -c "$(sed -n 's/^web: *//p' Procfile)" > /tmp/tracker.log 2>&1 &
    for i in $(seq 600); do
      sleep 0.2; curl -s -o /dev/null "http://127.0.0.1:$PORT/login" && echo "http://localhost:$PORT" && exit 0
      [ $i -gt 10 ] && ! pgrep -f "[g]unicorn.*app:create_app" > /dev/null && break
    done
    echo "It doesn't start. The last lines of tracker log:"; tail -5 /tmp/tracker.log; exit 1;;
  down) stop; true;;
  fresh) database; stop; fresh; echo "The database is as on the server again. Start the app with: tracker up";;
  log) cat /tmp/tracker.log;;
  *) cat <<'END'
tracker up      starts PostgreSQL, and the app with the line in Procfile and two processes. Start it again after a change
tracker fresh   stops the app and puts the database back to the copy from the server
tracker down    stops the app
tracker log     what the app printed

The database: psql -h 127.0.0.1 -U expenses expenses
END
  ;;
esac
