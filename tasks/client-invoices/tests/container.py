#!/usr/bin/env python3
"""Runs a project's Dockerfile on a computer without Docker and without internet.

container up      builds the image from ~/pocketwatch/Dockerfile and starts it at http://localhost (port 80),
                  as `docker compose up -d --build` does on the server: only the folder `data` is kept
container down    stops it
container sh CMD  runs a command inside it, e.g. container sh "tail /var/log/nginx/error.log"

The first stage of the Dockerfile is always `npm test && npm run build` in webapp. In the last stage it knows RUN, COPY, ENV,
WORKDIR, USER, EXPOSE, VOLUME, HEALTHCHECK, ENTRYPOINT and CMD. `apk add` has nginx, sqlite and the php85 packages.
"""
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(os.environ.get("CONTAINER_PROJECT", "/home/user/pocketwatch"))
HOME = Path(os.environ.get("CONTAINER_HOME", "/opt/container"))
MODULES = Path(os.environ.get("CONTAINER_MODULES", PROJECT / "webapp/node_modules"))
BUILDER = None  # the user who builds the web page
BASE, PACKAGES = Path("/opt/base"), Path("/opt/packages")  # a clean alpine:3.24 and the packages for it
ROOT, PID, DATA = HOME / "root", HOME / "pid", "var/www/html/data"
PATHS = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def stop(message):
    sys.exit(f"container: {message}")


def steps(text):
    """the instructions of a Dockerfile, one per step, as (word, rest)"""
    text = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    text = re.sub(r"\\\s*\n", " ", text)
    return [(line.split(None, 1)[0].upper(), line.split(None, 1)[1].strip()) for line in text.splitlines() if line.strip()]


def inside(command, env, workdir="/", user=None, **more):
    """runs a command in the container"""
    def enter():
        os.chroot(ROOT)
        os.chdir(workdir)
        if user:
            os.setgid(user[1])
            os.setuid(user[0])
    return subprocess.Popen(command, preexec_fn=enter, env={"PATH": PATHS, "HOME": "/root", **env}, **more)


def under(path):
    return ROOT / str(path).lstrip("/")


def copy(rest, workdir, dist):
    options = dict(re.findall(r"--(\w+)=(\S+)", rest))
    *sources, target = json.loads(rest[rest.index("["):]) if "[" in rest else shlex.split(re.sub(r"--\w+=\S+\s*", "", rest))
    goal = under(target if target.startswith("/") else f"{workdir}/{target}")
    for source in sources:
        if "from" in options:
            if not source.startswith("/app"):
                stop(f"the first stage has no {source}")
            found = [dist / source.removeprefix("/app").lstrip("/")]
        else:
            found = sorted(PROJECT.glob(source.removeprefix("./").strip("/"))) if source.strip("./") else [PROJECT]
        if not found or not found[0].exists():
            stop(f"COPY {rest}: there's no {source}")
        for one in found:
            if one.is_dir():
                shutil.copytree(one, goal, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "data", ".git"))
                made = [goal, *goal.rglob("*")]
            else:
                to = goal / one.name if target.endswith("/") or goal.is_dir() or len(sources) > 1 else goal
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(one, to)
                made = [to]
            for path in made:
                if "chmod" in options:
                    path.chmod(int(options["chmod"], 8))
                if "chown" in options:
                    os.chown(path, *ids(options["chown"]))


def ids(text):
    name, _, group = text.partition(":")
    find = lambda file, n: int(n) if n.isdigit() else next(int(l.split(":")[2]) for l in under(file).read_text().splitlines() if l.split(":")[0] == n)
    user = find("/etc/passwd", name)
    return user, find("/etc/group", group) if group else next((int(l.split(":")[3]) for l in under("/etc/passwd").read_text().splitlines() if l.split(":")[0] == name), user)


def program():
    """the first stage: the finished web page"""
    work = HOME / "stage"
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(PROJECT / "webapp", work, ignore=shutil.ignore_patterns("node_modules", "dist"))
    (work / "node_modules").symlink_to(MODULES.resolve())
    if BUILDER:
        subprocess.run(["chown", "-Rh", str(BUILDER), work], check=True)
    done = subprocess.run("npm test && npm run build", shell=True, cwd=work, user=BUILDER, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "NO_COLOR": "1", "npm_config_update_notifier": "false"})
    if done.returncode:
        stop("`npm test && npm run build` failed\n" + done.stdout[-6000:])
    return work


def build():
    if not (PROJECT / "Dockerfile").exists():
        stop(f"there's no {PROJECT}/Dockerfile")
    HOME.mkdir(parents=True, exist_ok=True)
    stage = program()
    kept = HOME / "data"
    if (ROOT / DATA).is_dir() and not kept.exists():
        shutil.move(ROOT / DATA, kept)
    shutil.rmtree(ROOT, ignore_errors=True)
    subprocess.run(["cp", "-a", BASE, ROOT], check=True)
    for name, minor in (("null", 3), ("zero", 5), ("random", 8), ("urandom", 9)):
        if not (ROOT / "dev" / name).exists():
            os.mknod(ROOT / "dev" / name, 0o666 | stat.S_IFCHR, os.makedev(1, minor))
            (ROOT / "dev" / name).chmod(0o666)
    (ROOT / "etc/apk/repositories").write_text("/packages/main\n/packages/community\n")
    subprocess.run(["cp", "-al", PACKAGES, ROOT / "packages"], check=True)
    env, workdir, user, entry, command = {}, "/", None, [], []
    found = steps((PROJECT / "Dockerfile").read_text())
    last = max((i for i, (word, _) in enumerate(found) if word == "FROM"), default=-1)
    listed = lambda rest: json.loads(rest) if rest.startswith("[") else ["/bin/sh", "-c", rest]
    for word, rest in found[last + 1:]:
        if word == "RUN":
            done = inside(["/bin/sh", "-c", rest], env, workdir, user, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True)
            said, _ = done.communicate()
            if done.returncode:
                stop(f"RUN {rest}\nfailed:\n{said[-3000:]}")
        elif word == "COPY":
            copy(rest, workdir, stage)
        elif word == "ENV":
            env.update(p.split("=", 1) for p in shlex.split(rest)) if "=" in rest.split()[0] else env.update([rest.split(None, 1)])
        elif word == "WORKDIR":
            workdir = rest if rest.startswith("/") else f"{workdir.rstrip('/')}/{rest}"
            under(workdir).mkdir(parents=True, exist_ok=True)
        elif word == "USER":
            user = ids(rest)
        elif word == "ENTRYPOINT":
            entry = listed(rest)
        elif word == "CMD":
            command = listed(rest)
        elif word not in ("EXPOSE", "VOLUME", "HEALTHCHECK", "LABEL", "STOPSIGNAL"):
            stop(f"this tool doesn't know {word}")
    shutil.rmtree(ROOT / "packages")
    (HOME / "start.json").write_text(json.dumps([entry + command, env, workdir, user]))


def start(extra=None):
    """a new container from the image, with the old `data`"""
    if (HOME / "data").exists():
        shutil.rmtree(ROOT / DATA, ignore_errors=True)
        (ROOT / DATA).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(HOME / "data", ROOT / DATA)
    (ROOT / DATA).mkdir(parents=True, exist_ok=True)
    command, env, workdir, user = json.loads((HOME / "start.json").read_text())
    with open(HOME / "log", "w") as log:
        run = inside(command, {**env, **(extra or {})}, workdir, user, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    PID.write_text(str(run.pid))
    for _ in range(100):
        time.sleep(0.1)
        if run.poll() is not None:
            break
        try:
            urllib.request.urlopen("http://localhost/", timeout=2)
            return
        except urllib.error.HTTPError:
            return
        except OSError:
            pass
    down()
    stop("it doesn't answer at http://localhost\n" + (HOME / "log").read_text()[-3000:])


def down():
    """stops everything that runs inside, also what has left the group"""
    for _ in range(50):
        here = []
        for p in Path("/proc").iterdir():
            try:
                if p.name.isdigit() and Path(os.readlink(p / "root")) == ROOT and "Z" not in (p / "stat").read_text().rsplit(")", 1)[1].split()[0]:
                    here.append(int(p.name))
            except OSError:
                pass
        if not here:
            break
        for pid in here:
            try:
                os.kill(pid, signal.SIGTERM if _ < 20 else signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.1)
    PID.unlink(missing_ok=True)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "up":
        down()
        build()
        start()
        print("it runs at http://localhost")
    elif what == "down":
        down()
    elif what == "sh" and len(sys.argv) > 2:
        sys.exit(inside(["/bin/sh", "-c", " ".join(sys.argv[2:])], {}).wait())
    else:
        print(__doc__)
