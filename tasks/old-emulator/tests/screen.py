"""A screen without a monitor: starts a program on it, presses keys, looks at the window and closes it, as a person would."""
import os
import pty
import shutil
import signal
import subprocess
import threading
import time
from ctypes import CDLL, CFUNCTYPE, POINTER, Structure, Union, byref, c_char_p, c_int, c_long, c_uint, c_ulong, c_void_p, string_at


class Attributes(Structure):
    _fields_ = [("x", c_int), ("y", c_int), ("width", c_int), ("height", c_int), ("border", c_int), ("depth", c_int), ("visual", c_void_p), ("root", c_ulong), ("cls", c_int), ("bit_gravity", c_int), ("win_gravity", c_int),
                ("backing", c_int), ("planes", c_ulong), ("pixel", c_ulong), ("save_under", c_int), ("colormap", c_ulong), ("installed", c_int), ("map_state", c_int), ("rest", c_long * 8)]


class Image(Structure):
    _fields_ = [("width", c_int), ("height", c_int), ("xoffset", c_int), ("format", c_int), ("data", c_void_p), ("byte_order", c_int), ("unit", c_int), ("bit_order", c_int), ("pad", c_int), ("depth", c_int), ("bytes_per_line", c_int),
                ("bits_per_pixel", c_int)]


class Message(Structure):
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int), ("display", c_void_p), ("window", c_ulong), ("message_type", c_ulong), ("format", c_int), ("data", c_long * 5)]


class Event(Union):
    _fields_ = [("message", Message), ("pad", c_long * 24)]


def library():
    x, t = CDLL("libX11.so.6"), CDLL("libXtst.so.6")
    for f, result, args in (
        (x.XOpenDisplay, c_void_p, [c_char_p]), (x.XDefaultRootWindow, c_ulong, [c_void_p]), (x.XSync, c_int, [c_void_p, c_int]), (x.XCloseDisplay, c_int, [c_void_p]),
        (x.XQueryTree, c_int, [c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_ulong), POINTER(POINTER(c_ulong)), POINTER(c_uint)]), (x.XFree, c_int, [c_void_p]),
        (x.XGetWindowAttributes, c_int, [c_void_p, c_ulong, POINTER(Attributes)]), (x.XGetImage, POINTER(Image), [c_void_p, c_ulong, c_int, c_int, c_uint, c_uint, c_ulong, c_int]), (x.XDestroyImage, c_int, [POINTER(Image)]),
        (x.XSetInputFocus, c_int, [c_void_p, c_ulong, c_int, c_ulong]), (x.XInternAtom, c_ulong, [c_void_p, c_char_p, c_int]), (x.XSendEvent, c_int, [c_void_p, c_ulong, c_int, c_long, POINTER(Event)]),
        (x.XStringToKeysym, c_ulong, [c_char_p]), (x.XKeysymToKeycode, c_int, [c_void_p, c_ulong]), (t.XTestFakeKeyEvent, c_int, [c_void_p, c_uint, c_int, c_ulong]),
    ):
        f.restype, f.argtypes = result, args
    return x, t


ERROR_HANDLER = None


class Screen:
    def __init__(self):
        global ERROR_HANDLER
        self.x, self.t = library()
        if not ERROR_HANDLER:  # a window that closes while we look at it must not end the grader
            ERROR_HANDLER = CFUNCTYPE(c_int, c_void_p, c_void_p)(lambda d, e: 0)
            self.x.XInitThreads()
            self.x.XSetErrorHandler(ERROR_HANDLER)
        r, w = os.pipe()
        self.server = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "800x600x24", "-nolisten", "tcp", "-ac", "r", "-noreset"], pass_fds=[w], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(w)
        with os.fdopen(r) as f:
            self.name = ":" + f.readline().strip()
        self.display = self.x.XOpenDisplay(self.name.encode())
        self.root = self.x.XDefaultRootWindow(self.display)
        self.program = self.window = None
        self.text = ""

    def start(self, args, folder, env, rights):
        """the program gets a terminal of its own"""
        ours, theirs = pty.openpty()
        if rights:
            shutil.chown(os.ttyname(theirs), rights["user"])
        self.text, self.window = "", None
        self.program = subprocess.Popen(["setsid", "--ctty", *args], cwd=folder, env={**env, "DISPLAY": self.name, "TERM": "xterm"}, stdin=theirs, stdout=theirs, stderr=theirs, **rights)
        os.close(theirs)

        def listen():
            while True:
                try:
                    data = os.read(ours, 65536)
                except OSError:
                    break
                if not data:
                    break
                if len(self.text) < 1_000_000:
                    self.text += data.decode(errors="replace")
            os.close(ours)

        self.listener = threading.Thread(target=listen, daemon=True)
        self.listener.start()

    def running(self):
        return self.program.poll() is None

    def find(self):
        """the program's window: the first one on the screen that is big enough to be one"""
        root, parent, children, count = c_ulong(), c_ulong(), POINTER(c_ulong)(), c_uint()
        self.x.XQueryTree(self.display, self.root, byref(root), byref(parent), byref(children), byref(count))
        found = [children[i] for i in range(count.value)]
        if found:
            self.x.XFree(children)
        for w in found:
            a = Attributes()
            if self.x.XGetWindowAttributes(self.display, w, byref(a)) and a.map_state == 2 and a.width >= 64 and a.height >= 64:
                if w != self.window:
                    self.x.XSetInputFocus(self.display, w, 1, 0)
                    self.x.XSync(self.display, 0)
                self.window = w
                return a
        return None

    def picture(self):
        """width, height and the colours in the window, three bytes each"""
        a = self.find()
        if not a:
            return None
        image = self.x.XGetImage(self.display, self.window, 0, 0, a.width, a.height, 0xFFFFFFFF, 2)
        if not image:
            return None
        i = image.contents
        raw = string_at(i.data, i.bytes_per_line * i.height)
        size, line = (i.width, i.height), i.bytes_per_line
        self.x.XDestroyImage(image)
        out = bytearray(size[0] * size[1] * 3)
        rows = raw if line == size[0] * 4 else b"".join(raw[y * line:y * line + size[0] * 4] for y in range(size[1]))
        out[0::3], out[1::3], out[2::3] = rows[2::4], rows[1::4], rows[0::4]
        return (*size, bytes(out))

    def press(self, keys, seconds=0.1):
        """like "z" or "Shift_L+F5" """
        end = time.monotonic() + 5
        while not self.find() and self.running() and time.monotonic() < end:
            time.sleep(0.05)
        codes = [self.x.XKeysymToKeycode(self.display, self.x.XStringToKeysym(k.encode())) for k in keys.split("+")]
        for code in codes:
            self.t.XTestFakeKeyEvent(self.display, code, 1, 0)
        self.x.XSync(self.display, 0)
        time.sleep(seconds)
        for code in reversed(codes):
            self.t.XTestFakeKeyEvent(self.display, code, 0, 0)
        self.x.XSync(self.display, 0)
        time.sleep(seconds)

    def close(self, seconds=10):
        """clicks the window away. Returns what went wrong or None"""
        if self.running() and self.find():
            e = Event()
            e.message.type, e.message.window, e.message.format = 33, self.window, 32
            e.message.message_type = self.x.XInternAtom(self.display, b"WM_PROTOCOLS", 0)
            e.message.data[0] = self.x.XInternAtom(self.display, b"WM_DELETE_WINDOW", 0)
            self.x.XSendEvent(self.display, self.window, 0, 0, byref(e))
            self.x.XSync(self.display, 0)
        try:
            code = self.program.wait(seconds)
        except subprocess.TimeoutExpired:
            self.kill()
            return "it goes on running after its window is closed"
        self.listener.join(2)
        return f"it crashed at the end ({signal.Signals(-code).name})" if code < 0 else None

    def kill(self):
        if self.program and self.running():
            os.killpg(self.program.pid, signal.SIGKILL)
            self.program.wait()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kill()
        self.x.XCloseDisplay(self.display)
        self.server.terminate()
        self.server.wait()
