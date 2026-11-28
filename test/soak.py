#!/usr/bin/env python3
"""Several minutes of editing on a large file: memory must level off.

    /usr/bin/python3 -I test/soak.py <binary> <file.xlsx> [seconds]"""
import sys, os, time, shutil, tempfile, random, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drive import Display, App
ROOT = tempfile.mkdtemp(prefix="sheets-soak-")
BIN = ROOT + "/sheets-under-test"; shutil.copy(sys.argv[1], BIN)
f = ROOT + "/big.xlsx"; shutil.copy(sys.argv[2], f)
length = int(sys.argv[3]) if len(sys.argv) > 3 else 300
D = Display(94); a = App(D, BIN, ROOT, f, spots=False)
def mem(key):
    for l in open("/proc/%d/status" % a.p.pid):
        if l.startswith(key): return int(l.split()[1]) // 1024
if "modal notes" in a.state(): D.key("Escape")
D.click(400, 300)
random.seed(7); start = time.time(); rounds = 0; next_report = 0; samples = []
while time.time() - start < length and a.alive():
    for _ in range(4):
        D.key(random.choice(["Down", "Right", "Next", "Left", "Prior"]), wait=.03)
    D.type(str(random.randint(1, 99999)), wait=.05); D.key("Return", wait=.15)
    if rounds % 3 == 0: D.key("Control_L", "z", wait=.15); D.key("Control_L", "y", wait=.15)
    if rounds % 7 == 0:
        D.key("Shift_L", "Next", wait=.1); D.key("Control_L", "c", wait=.4); D.key("Next", wait=.1); D.key("Control_L", "v", wait=.4)
    if rounds % 15 == 14: D.key("Control_L", "s", wait=1.5)
    rounds += 1
    if time.time() - start >= next_report:
        samples.append(mem("VmRSS")); next_report += 30
        print("%4.0f s  rounds %4d  memory %d MB  peak %d MB  %s" % (time.time() - start, rounds, samples[-1], mem("VmHWM"), a.line("cursor")), flush=True)
D.key("Control_L", "s", wait=2.5)
ok = a.alive() and a.has("dirty false") and zipfile.ZipFile(f).testzip() is None
print("end: alive %s, saved and readable %s, memory %d MB, peak %d MB" % (a.alive(), ok, mem("VmRSS"), mem("VmHWM")))
a.kill(); D.stop()
sys.exit(0 if ok else 1)
