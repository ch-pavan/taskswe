"""First process of the new server. Starts what the machine starts at boot, and can restart the machine."""
import os
import signal
import socket
import subprocess
import threading
import time

wake = threading.Event()


def boot():
    os.makedirs("/run/sshd", exist_ok=True)
    os.makedirs("/run/postgresql", exist_ok=True)
    subprocess.run(["chown", "postgres:postgres", "/run/postgresql"])
    for command in (["/usr/sbin/sshd"], ["/usr/sbin/cron"], ["/usr/bin/supervisord", "-c", "/etc/supervisor/supervisord.conf"]):
        subprocess.Popen(command, stdin=subprocess.DEVNULL, start_new_session=True)


def others():
    return [int(p) for p in os.listdir("/proc") if p.isdigit() and int(p) != 1 and open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"]


def send(pids, sig):
    for p in pids:
        try:
            os.kill(p, sig)
        except ProcessLookupError:
            pass


def alive():
    try:
        return others()
    except (FileNotFoundError, ProcessLookupError):
        return [0]


def restart():
    main = [p for p in alive() if p and b"supervisord" in open(f"/proc/{p}/cmdline", "rb").read()]
    send(main, signal.SIGTERM)
    for _ in range(100):
        time.sleep(0.1)
        if not any(os.path.exists(f"/proc/{p}/exe") for p in main):
            break
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
        send(alive(), sig)
        end = time.time() + wait
        while alive() and time.time() < end:
            time.sleep(0.1)
    subprocess.run("rm -rf /tmp/* /run/crond* /run/sshd.pid /run/supervisor* /run/postgresql/.s* /run/postgresql/*", shell=True)
    boot()


def control():
    s = socket.create_server(("0.0.0.0", 9))
    while True:
        c, _ = s.accept()
        with c:
            if c.recv(20).strip() == b"restart":
                wake.set()


signal.signal(signal.SIGCHLD, lambda *a: None)
threading.Thread(target=control, daemon=True).start()
boot()
while True:
    if wake.wait(0.5):
        wake.clear()
        restart()
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
    except ChildProcessError:
        pass
