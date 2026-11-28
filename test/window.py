#!/usr/bin/env python3
"""End to end through the real window on a virtual display.

    /usr/bin/python3 -I test/window.py <built binary>

Needs Xvfb, libXtst, xwininfo, xclip. Every saved file is read back with
Python's own zip and XML readers, not with Sheets' code."""
import sys, os, time, shutil, tempfile, zipfile, re, signal, subprocess, glob
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drive import Display, App
BIN = os.path.abspath(sys.argv[1])
ROOT = tempfile.mkdtemp(prefix="sheets-window-")
BIN_COPY = ROOT + "/sheets-under-test"
shutil.copy(BIN, BIN_COPY)
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  [" + str(detail)[:600] + "]"), flush=True)
    return ok

def cells(path):
    z = zipfile.ZipFile(path); assert z.testzip() is None
    sst = []
    if "xl/sharedStrings.xml" in z.namelist():
        sst = ["".join(t.text or "" for t in si.iter(NS+"t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(NS+"si")]
    out = {}
    for c in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(NS+"c"):
        t = c.get("t"); f = c.find(NS+"f"); v = c.find(NS+"v")
        if f is not None: out[c.get("r")] = "=" + (f.text or "")
        elif t == "s": out[c.get("r")] = sst[int(v.text)]
        elif t == "inlineStr": out[c.get("r")] = "".join(x.text or "" for x in c.iter(NS+"t"))
        elif v is not None: out[c.get("r")] = v.text
    return out

_wiggle = [0]
def spots(a):
    # a position is known from the second drawing of a thing: nudge the mouse
    _wiggle[0] ^= 1
    D.move(1270 + _wiggle[0], 715); D.move(1268 + _wiggle[0], 716); time.sleep(0.2)
    out = {}
    for l in a.state().splitlines():
        m = re.match(r"at (\d+) (\d+) (.*)$", l)
        if m: out.setdefault(m.group(3), (int(m.group(1)), int(m.group(2))))
    return out

def press(a, name, button=1, wait=0.6):
    for _ in range(20):
        s = spots(a)
        if name in s:
            D.click(*s[name], button=button, wait=wait); return True
        time.sleep(0.15)
    check("'%s' is on screen" % name, False, a.state()); return False

def journals(home): return glob.glob(home + "/data/machin-sheets/recovery/*.journal")

def others(arg):
    """processes of the app under test started with this argument"""
    found = []
    for p in glob.glob("/proc/[0-9]*/cmdline"):
        try: parts = open(p, "rb").read().split(b"\0")
        except OSError: continue
        if parts and parts[0].decode(errors="replace") == BIN_COPY and arg.encode() in parts:
            found.append(int(p.split("/")[2]))
    return found

def new_home(name):
    h = ROOT + "/" + name; os.makedirs(h + "/Documents"); return h

D = Display(97)
apps = []
def start(home, arg=None):
    a = App(D, BIN_COPY, home, arg); apps.append(a); return a

def budget(a):
    D.type("Item"); D.key("Tab"); D.type("Amount"); D.key("Return", wait=.3)
    D.key("Home"); D.type("Paper"); D.key("Tab"); D.type("24,90"); D.key("Return", wait=.3)
    D.key("Home"); D.type("Trains"); D.key("Tab"); D.type("1250"); D.key("Return", wait=.3)
    D.key("Home"); D.type("00042"); D.key("Tab"); D.type("=SUM(B2:B3)"); D.key("Return", wait=.5)

try:
    # ---- new, type, save under a name, reopen ----
    home = new_home("a"); docs = home + "/Documents"; budget_path = docs + "/budget.xlsx"
    a = start(home)
    check("starts on the start screen", a.line("screen").startswith("start"), a.state())
    press(a, "New sheet", wait=1)
    budget(a)
    check("typing fills the cells", a.has("A2=t:Paper") and a.has("B2=n:24.90") and a.has("B4=f:SUM(B2:B3)") and a.has("A4=t:00042"), a.state())
    D.key("Control_L", "s", wait=.8)
    check("first save asks for a name", "modal picker" in a.line("screen"), a.state())
    D.type("budget"); D.key("Return", wait=1.2)
    check("saved as .xlsx in Documents", os.path.exists(budget_path), os.listdir(docs))
    if os.path.exists(budget_path):
        c = cells(budget_path)
        check("the file holds what was typed", c.get("A2") == "Paper" and c.get("B2") == "24.90" and c.get("B4") == "=SUM(B2:B3)" and c.get("A4") == "00042", c)
    check("no unsaved changes after saving", a.has("dirty false"), a.state())
    check("no recovery journal after saving", not journals(home), journals(home))

    # ---- the close warning ----
    D.click(*spots(a)["cell C1"]); D.type("note"); D.key("Return", wait=.4)
    D.close_button()
    check("closing with changes asks first", a.alive() and "modal close" in a.line("screen"), a.state())
    D.shot(ROOT + "/close.png")
    press(a, "Keep editing")
    check("Keep editing keeps the window and the change", a.alive() and a.has("C1=t:note") and "modal close" not in a.line("screen"), a.state())
    D.close_button(); press(a, "Close without saving", wait=1)
    check("Close without saving closes", a.wait() is not None, a.state())
    check("and leaves the file as it was", "C1" not in cells(budget_path), cells(budget_path))
    check("and no journal", not journals(home), journals(home))

    a = start(home, budget_path)
    check("a file given on the command line opens", a.has("loaded 1") and a.has("path " + budget_path), a.state())
    D.click(*spots(a)["cell C1"]); D.type("kept")
    D.close_button()                       # while still typing
    check("closing while typing asks too", a.alive() and "modal close" in a.line("screen"), a.state())
    press(a, "Save and close", wait=1.5)
    check("Save and close saves and closes", a.wait() is not None and cells(budget_path).get("C1") == "kept", cells(budget_path))
    check("the first overwrite keeps the original", os.path.exists(docs + "/budget (original).xlsx") and "C1" not in cells(docs + "/budget (original).xlsx"), os.listdir(docs))

    # ---- recovery after the program is killed ----
    a = start(home, budget_path)
    D.click(*spots(a)["cell D1"]); D.type("unsaved work"); D.key("Return", wait=1)
    a.p.kill(); a.p.wait()
    check("a killed window leaves a journal", len(journals(home)) == 1, journals(home))
    check("and the saved file is untouched", "D1" not in cells(budget_path))
    a = start(home)
    D.shot(ROOT + "/start-recover.png")
    press(a, "Restore", wait=1.5)
    check("Restore brings the work back", a.has("D1=t:unsaved work") and a.has("dirty true") and a.has("path " + budget_path), a.state())
    check("the journal now belongs to this window", journals(home) == [home + "/data/machin-sheets/recovery/%d.journal" % a.p.pid], journals(home))
    D.key("Control_L", "s", wait=1.5)
    check("and it saves into the file", cells(budget_path).get("D1") == "unsaved work", cells(budget_path))

    # ---- the file changed behind the window ----
    data = open(budget_path, "rb").read(); shutil.copy(docs + "/budget (original).xlsx", budget_path)
    D.click(*spots(a)["cell E1"]); D.type("x"); D.key("Return", wait=.4); D.key("Control_L", "s", wait=1)
    check("a change on disk is noticed before overwriting", "modal moved" in a.line("screen"), a.state())
    press(a, "Cancel")
    check("Cancel leaves the other version", "E1" not in cells(budget_path))

    # ---- clipboard with other programs ----
    env = dict(os.environ, DISPLAY=D.name)
    D.click(*spots(a)["cell A1"]); D.key("Shift_L", "Down"); D.key("Shift_L", "Right"); D.key("Control_L", "c", wait=.6)
    got = subprocess.run(["xclip", "-selection", "clipboard", "-o"], env=env, capture_output=True, text=True, timeout=10).stdout
    check("another program receives the copied block", got == "Item\tAmount\nPaper\t24.90", repr(got))
    p = subprocess.Popen(["xclip", "-selection", "clipboard", "-i"], env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.stdin.write("from\toutside\n=1+1\t7,5\n".encode()); p.stdin.close(); time.sleep(0.5)
    D.click(*spots(a)["cell A8"]); D.key("Control_L", "v", wait=1)
    check("a block from another program pastes, formulas as text", a.has("A8=t:from") and a.has("B8=t:outside") and a.has("A9=t:=1+1") and a.has("B9=n:7.5"), a.state())

    # ---- right-click menu, undo ----
    press(a, "cell A8", button=3)
    D.shot(ROOT + "/menu.png")
    press(a, "menu Cut")
    check("right-click then Cut clears the cell", a.has("A8=c:"), a.state())
    D.key("Control_L", "z", wait=.5)
    check("Ctrl+Z brings it back", a.has("A8=t:from"), a.state())

    # ---- column width by dragging ----
    x, y = spots(a)["column A"]
    D.drag(x + 56, y, x + 156, y)
    check("dragging a header edge widens the column", a.has("width A=w:212"), a.state())

    # ---- a click elsewhere keeps what was typed ----
    D.click(*spots(a)["cell C5"]); D.type("half typed"); D.click(*spots(a)["cell C7"], wait=.6)
    check("clicking another cell keeps the typed text", a.has("C5=t:half typed"), a.state())

    # ---- Open from a document: another window, this one untouched ----
    D.key("Control_L", "o", wait=1)
    press(a, "row budget (original).xlsx", wait=2.5)
    pids = others(docs + "/budget (original).xlsx")
    check("Open starts a second window for that file", len(pids) == 1 and a.alive(), pids)
    for pid in pids: os.kill(pid, signal.SIGKILL)
    time.sleep(0.8)
    # the second window shared the test log and took the keyboard: come back
    D.focus(); D.click(*spots(a)["cell A1"])
    check("and the first window still has its own file", a.has("path " + budget_path), a.state())
    D.key("Control_L", "n", wait=2.5)
    pids = others("--new")
    check("New starts a second, blank window", len(pids) == 1 and a.alive(), pids)
    for pid in pids: os.kill(pid, signal.SIGKILL)
    a.kill()
    for j in journals(home): os.remove(j)

    # ---- Open from the start screen, recent files ----
    a = start(home)
    press(a, "Open a file", wait=.8)
    D.shot(ROOT + "/open.png")
    press(a, "row budget.xlsx", wait=2)
    check("Open a file from the start screen", a.has("loaded 1") and a.has("path " + budget_path), a.state())
    a.kill()
    a = start(home)
    press(a, "recent budget.xlsx", wait=2)
    check("a recent file opens", a.has("path " + budget_path), a.state())
    a.kill()

    # ---- CSV: preview, edit, save keeps the rest byte for byte ----
    home = new_home("csv"); path = home + "/Documents/contacts.csv"
    here = os.path.dirname(os.path.abspath(__file__))
    shutil.copy(here + "/samples/contacts-tricky.csv", path)
    before = open(path, "rb").read()
    a = start(home, path)
    check("a CSV is previewed first", a.line("screen").startswith("csv"), a.state())
    D.shot(ROOT + "/csv.png")
    press(a, "Open", wait=1.5)
    D.click(*spots(a)["cell B3"]); D.key("Down", wait=.3)
    D.type("newcell"); D.key("Return", wait=.4); D.key("Control_L", "s", wait=1.5)
    after = open(path, "rb").read()
    old = before.split(b"\r\n"); new = after.split(b"\r\n")
    changed = [(o, n) for o, n in zip(old, new) if o != n]
    check("only the edited CSV line changes", b"newcell" in after and len(changed) == 1 and len(new) == len(old), (before, after))
    check("the CSV original is kept", open(home + "/Documents/contacts (original).csv", "rb").read() == before)
    press(a, "Bold"); D.key("Control_L", "s", wait=1)
    check("saving formatting to CSV warns", "modal csvloss" in a.line("screen"), a.state())
    press(a, "Cancel")
    a.kill()
    for j in journals(home): os.remove(j)

    # ---- files that need a warning, and files that are broken ----
    home = new_home("odd"); two = home + "/Documents/two-sheets.xlsx"
    src = zipfile.ZipFile(budget_path)
    with zipfile.ZipFile(two, "w", zipfile.ZIP_DEFLATED) as z:
        for n in src.namelist():
            body = src.read(n)
            if n == "xl/workbook.xml": body = body.replace(b"</sheets>", b'<sheet name="Second" sheetId="2" r:id="rId9"/></sheets>')
            if n == "xl/_rels/workbook.xml.rels": body = body.replace(b"</Relationships>", b'<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/></Relationships>')
            z.writestr(n, body)
        z.writestr("xl/worksheets/sheet2.xml", src.read("xl/worksheets/sheet1.xml"))
    two_bytes = open(two, "rb").read()
    a = start(home, two)
    check("a second sheet is announced", "modal notes" in a.line("screen"), a.state())
    D.shot(ROOT + "/notes.png")
    press(a, "Look only")
    D.click(*spots(a)["cell C1"]); D.type("nope"); D.key("Return"); D.key("Delete"); D.key("Control_L", "s", wait=.8)
    check("Look only changes nothing", a.has("changes 0") and open(two, "rb").read() == two_bytes, a.state())
    a.kill()
    a = start(home, two); press(a, "Work on a copy")
    D.click(*spots(a)["cell C1"]); D.type("copy"); D.key("Return"); D.key("Control_L", "s", wait=.8)
    check("a copy asks where to save", "modal picker" in a.line("screen"), a.state())
    D.key("Return", wait=1.5)
    cp = home + "/Documents/two-sheets (copy).xlsx"
    check("the copy is saved and the original is unchanged", os.path.exists(cp) and cells(cp).get("C1") == "copy" and open(two, "rb").read() == two_bytes, os.listdir(home + "/Documents"))
    check("the copy still has the second sheet", os.path.exists(cp) and "xl/worksheets/sheet2.xml" in zipfile.ZipFile(cp).namelist())
    a.kill()
    for name, body in (("empty.xlsx", b""), ("junk.xlsx", os.urandom(4000)), ("cut.xlsx", two_bytes[: len(two_bytes) // 2])):
        open(home + "/Documents/" + name, "wb").write(body)
        a = start(home, home + "/Documents/" + name)
        check(name + " is refused with a message, no crash", a.alive() and a.has("loaded 0") and a.has("problem Could not open " + name), a.state())
        a.kill()

    # ---- replacing, and a save that cannot happen ----
    home = new_home("rep"); taken = home + "/Documents/taken.xlsx"; shutil.copy(budget_path, taken); keep = open(taken, "rb").read()
    a = start(home); press(a, "New sheet", wait=1); D.type("mine"); D.key("Return")
    D.key("Control_L", "s", wait=.8); D.type("taken"); D.key("Return", wait=.8)
    check("saving over another file asks", "modal replace" in a.line("screen") and open(taken, "rb").read() == keep, a.state())
    press(a, "Cancel")
    os.chmod(home + "/Documents", 0o500)
    D.key("Control_L", "s", wait=.8); D.type("blocked"); D.key("Return", wait=1.2)
    os.chmod(home + "/Documents", 0o700)
    D.shot(ROOT + "/failed-save.png")
    check("a save that fails says so and keeps the changes", a.has("Your file was not saved") and a.has("dirty true") and not os.path.exists(home + "/Documents/blocked.xlsx"), a.state())
    a.p.send_signal(signal.SIGTERM); time.sleep(1)
    check("SIGTERM with unsaved work asks too", a.alive() and "modal close" in a.line("screen"), a.state())
    a.kill()
finally:
    for a in apps: a.kill()
    D.stop()
bad = [n for n, ok in results if not ok]
print("\n%d checks, %d failed. Screenshots in %s" % (len(results), len(bad), ROOT))
sys.exit(1 if bad else 0)
