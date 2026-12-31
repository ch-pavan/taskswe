#!/bin/bash
# Makes the database as the site itself makes it at its first start, without anybody in it yet: create.sh PROJECT
set -e
mkdir -p /opt/site/db /tmp/stub /var/www/html
chown mysql /opt/site/db
mariadb-install-db --no-defaults --user=mysql --datadir=/opt/site/db --skip-test-db --auth-root-authentication-method=normal >/dev/null
mariadbd --no-defaults --user=mysql --datadir=/opt/site/db --socket=/tmp/sock --bind-address=127.0.0.1 --port=3306 --innodb-log-file-size=16M \
    --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci --default-time-zone=+00:00 &
until mariadb --socket=/tmp/sock -uroot -e 'SELECT 1' >/dev/null 2>&1; do sleep 0.2; done
mariadb --socket=/tmp/sock -uroot -e "CREATE DATABASE cookslate_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; CREATE USER cookslate@'%' IDENTIFIED BY 'cookslate'; GRANT ALL ON cookslate_db.* TO cookslate@'%'"
cp -r "$1" /tmp/first
for part in api database; do ln -sfn /tmp/first/$part /var/www/html/$part; done
mkdir -p /var/www/html/uploads
printf '#!/bin/sh\nexit 0\n' >/tmp/stub/apache2-foreground; chmod 755 /tmp/stub/apache2-foreground
DB_HOST=127.0.0.1 DB_PORT=3306 DB_NAME=cookslate_db DB_USER=cookslate DB_PASS=cookslate PATH=/tmp/stub:$PATH bash /tmp/first/docker/entrypoint.sh
mariadb --socket=/tmp/sock -uroot cookslate_db -e 'SHOW TABLES; SHOW COLUMNS FROM grocery_items; SHOW COLUMNS FROM users'
mariadb-admin --socket=/tmp/sock -uroot shutdown
wait
rm -rf /tmp/first /tmp/stub /var/www/html/*
