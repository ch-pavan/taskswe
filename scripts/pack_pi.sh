#!/bin/zsh
# pack_pi.sh : installs Node and Pi once in an empty container and packs them as harness/pi-VERSION-CHIP.tar.gz.
# run_pi.sh then copies that into every task, so that no try waits for a download and all of them use the same Pi.
here=${0:a:h}; version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' $here/harness/pi_agent.py)
docker run --rm -i -v $here/harness:/out -e V=$version -e OWNER=$(id -u):$(id -g) python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 bash -s <<'IN'
set -e; apt-get update -qq; apt-get install -y -qq curl xz-utils > /dev/null
again() { for i in 1 2 3 4 5 6; do timeout 90 bash -c "$1" > /tmp/log 2>&1 && return; echo "try $i failed"; done; tail -5 /tmp/log; exit 1; }
again 'curl -m 20 -fsSo- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.2/install.sh | bash && [ -s ~/.nvm/nvm.sh ]'
again '. ~/.nvm/nvm.sh; nvm install 22 && nvm cache clear'
again ". ~/.nvm/nvm.sh; npm install -g @earendil-works/pi-coding-agent@$V && pi --version"
f=/out/pi-$V-$(uname -m).tar.gz; tar -czf $f -C ~ .nvm; chown $OWNER $f; ls -lh $f | awk '{print $5, $9}'
IN
