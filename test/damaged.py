#!/usr/bin/env python3
"""Opens many damaged workbooks and CSVs. Each must open or be refused with a
message; the window must never die or hang.

    /usr/bin/python3 -I test/damaged.py <binary> <good.xlsx> [count]"""
import sys, os, time, shutil, tempfile, zipfile, random, subprocess, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drive import Display
ROOT = tempfile.mkdtemp(prefix="sheets-damaged-")
BIN = ROOT + "/sheets-under-test"; shutil.copy(sys.argv[1], BIN)
good = zipfile.ZipFile(sys.argv[2]); parts = {n: good.read(n) for n in good.namelist()}
count = int(sys.argv[3]) if len(sys.argv) > 3 else 150
D = Display(93)
def damage(b, r):
    if not b: return b
    kind = r.randrange(7); i = r.randrange(len(b)); j = min(len(b), i + r.randrange(1, 200))
    if kind == 0: return b[:i]
    if kind == 1: return b[:i] + b[j:]
    if kind == 2: return b[:i] + b[i:j] * 20 + b[i:]
    if kind == 3: return b[:i] + bytes(r.randrange(256) for _ in range(j - i)) + b[j:]
    if kind == 4: return b[:i] + r.choice([b"<", b">", b'"', b"<c r=\"", b"</c>", b"<!--", b"<![CDATA[", b"&#x", b"<f t=\"shared\" si=\"999999999\"/>"]) + b[i:]
    nums = list(re.finditer(rb"\d+", b))
    if not nums: return b[:i]
    m = r.choice(nums)
    return b[:m.start()] + r.choice([b"0", b"-1", b"99999999999999999999", b"4294967296", b"20002", b"16384"]) + b[m.end():]
bad = []; opened = refused = 0
for case in range(count):
    r = random.Random(case)
    f = ROOT + "/case%d.%s" % (case, "xlsx" if case % 6 else "csv")
    if case % 6 == 0:
        text = b'a;b;"c\n1,5;00042;x\n' * 20
        for _ in range(r.randrange(1, 5)): text = damage(text, r)
        open(f, "wb").write(text)
    elif case % 6 == 1:
        data = open(sys.argv[2], "rb").read()
        for _ in range(r.randrange(1, 4)): data = damage(data, r)
        open(f, "wb").write(data)
    else:
        name = r.choice([n for n in parts if n.endswith(".xml") or n.endswith(".rels")] + ["xl/worksheets/sheet1.xml"] * 6)
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
            for n, b in parts.items():
                if n == name:
                    for _ in range(r.randrange(1, 4)): b = damage(b, r)
                z.writestr(n, b)
    dump = "/dev/shm/sheets-damaged-%d" % os.getpid()
    if os.path.exists(dump): os.remove(dump)
    env = dict(os.environ, DISPLAY=D.name, HOME=ROOT, XDG_DATA_HOME=ROOT + "/data", SHEETS_DUMP=dump, MFL_ARENA_WARN_MB="0")
    log = open(ROOT + "/log%d" % case, "w")
    p = subprocess.Popen([BIN, f], env=env, stdout=log, stderr=log)
    state = ""; t = time.time()
    while time.time() - t < 15 and p.poll() is None:
        try: state = open(dump).read()
        except FileNotFoundError: pass
        if "loaded 1" in state or "problem Could not" in state or state.startswith("screen csv"): break
        time.sleep(0.03)
    if state.startswith("screen csv") and p.poll() is None:
        D.key("Return", wait=1.0); state = open(dump).read()
    time.sleep(0.25)
    if p.poll() is not None: bad.append((case, "died with %s" % p.returncode))
    elif "loaded 1" in state: opened += 1
    elif "problem Could not" in state: refused += 1
    else: bad.append((case, "no answer: " + state[:100]))
    if p.poll() is None: p.kill(); p.wait()
D.stop()
print("%d damaged files: %d opened, %d refused with a message, %d crashed or hung" % (count, opened, refused, len(bad)))
for c, why in bad[:25]: print("  case", c, why)
print("files in", ROOT)
sys.exit(1 if bad else 0)
