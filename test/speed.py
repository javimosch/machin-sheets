#!/usr/bin/env python3
"""Open time, key-to-screen delay, save time and peak memory on large files.

    /usr/bin/python3 -I test/speed.py <binary> <file.xlsx> [more files]"""
import sys, os, time, shutil, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drive import Display, App, T, X
X.XFlush.argtypes = [__import__("ctypes").c_void_p]
ROOT = tempfile.mkdtemp(prefix="sheets-speed-")
BIN = ROOT + "/sheets-under-test"; shutil.copy(sys.argv[1], BIN)
D = Display(99)
def mem(pid, key):
    for l in open("/proc/%d/status" % pid):
        if l.startswith(key): return int(l.split()[1]) // 1024
def wait_for(a, pred, limit=60):
    t = time.time()
    while time.time() - t < limit:
        if pred(a.state()): return time.time() - t
        time.sleep(0.002)
    raise SystemExit("timed out: " + a.state()[:600])
for src in sys.argv[2:]:
    home = tempfile.mkdtemp(dir=ROOT); f = home + "/" + os.path.basename(src); shutil.copy(src, f)
    t0 = time.time(); a = App(D, BIN, home, f)
    # App() waits a second after the first frame; time the load separately
    a.kill(); os.remove(a.dump)
    import subprocess
    env = dict(os.environ, DISPLAY=D.name, HOME=home, XDG_DATA_HOME=home + "/data", SHEETS_DUMP=a.dump, MFL_ARENA_WARN_MB="0")
    t0 = time.time(); a.p = subprocess.Popen([BIN, f], env=env, stdout=a.log, stderr=a.log)
    wait_for(a, lambda s: "loaded 1" in s); opened = time.time() - t0
    time.sleep(1)
    if "modal notes" in a.state(): D.key("Escape")
    D.click(400, 300)
    delays = []
    for i in range(30):
        cur = a.line("cursor").split()[0]
        want = cur[0] + str(int(cur[1:]) + 1)
        k = D.code("Down")
        t = time.time()
        T.XTestFakeKeyEvent(D.d, k, 1, 0); X.XFlush(D.d)
        wait_for(a, lambda s: ("cursor " + want + " ") in s)
        delays.append((time.time() - t) * 1000)
        T.XTestFakeKeyEvent(D.d, k, 0, 0); X.XFlush(D.d)
        time.sleep(0.05)
    delays.sort()
    D.type("12345"); D.key("Return", wait=1)
    saves = []
    for i in range(6):
        D.type(str(i + 1)); D.key("Return", wait=.5)
        D.down("Control_L"); D.down("s"); t = time.time(); D.up("s"); D.up("Control_L")
        saves.append(wait_for(a, lambda s: "dirty false" in s)); time.sleep(0.8)
    print("%s: open %.2f s | key to screen median %.0f ms, worst %.0f ms | save %.2f-%.2f s | memory now %d MB, peak %d MB | alive %s" % (
        os.path.basename(src), opened, delays[len(delays)//2], delays[-1], min(saves), max(saves), mem(a.p.pid, "VmRSS"), mem(a.p.pid, "VmHWM"), a.alive()), flush=True)
    zipfile.ZipFile(f).testzip()
    a.kill()
D.stop()
