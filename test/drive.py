# Drives the real window with X input on a virtual display and reads what the app
# reports (SHEETS_DUMP). Used by test/window.py. Needs libXtst.
import ctypes as C, os, time, subprocess, signal
X=C.CDLL('libX11.so.6'); T=C.CDLL('libXtst.so.6'); P=C.c_void_p; L=C.c_ulong
X.XOpenDisplay.restype=P; X.XOpenDisplay.argtypes=[C.c_char_p]; X.XSync.argtypes=[P,C.c_int]
X.XStringToKeysym.restype=L; X.XStringToKeysym.argtypes=[C.c_char_p]; X.XKeysymToKeycode.restype=C.c_ubyte; X.XKeysymToKeycode.argtypes=[P,L]
X.XInternAtom.restype=L; X.XInternAtom.argtypes=[P,C.c_char_p,C.c_int]; X.XSendEvent.argtypes=[P,L,C.c_int,C.c_long,P]
for f,a in (("XTestFakeKeyEvent",[P,C.c_uint,C.c_int,L]),("XTestFakeButtonEvent",[P,C.c_uint,C.c_int,L]),("XTestFakeMotionEvent",[P,C.c_int,C.c_int,C.c_int,L])):
    getattr(T,f).argtypes=a
NAMES={"-":"minus",".":"period"," ":"space","=":"equal",",":"comma","/":"slash","_":"underscore"}
SHIFTED={"(":"9",")":"0",":":"semicolon","+":"equal","*":"8",'"':"apostrophe","!":"1","$":"4","%":"5","&":"7","<":"comma",">":"period","_":"minus"}
class Display:
    def __init__(self, num):
        self.name=":%d"%num
        self.x=subprocess.Popen(["Xvfb",self.name,"-screen","0","1280x760x24"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            self.d=X.XOpenDisplay(self.name.encode())
            if self.d: break
            time.sleep(0.1)
        assert self.d, "no display"
    def sync(self,t=0.02): X.XSync(self.d,0); time.sleep(t)
    def code(self,n): return X.XKeysymToKeycode(self.d,X.XStringToKeysym(n.encode()))
    def down(self,n): T.XTestFakeKeyEvent(self.d,self.code(n),1,0); self.sync(0.01)
    def up(self,n): T.XTestFakeKeyEvent(self.d,self.code(n),0,0); self.sync(0.01)
    def key(self,*names,wait=0.12):
        """key("Control_L","s")"""
        for n in names: self.down(n)
        for n in reversed(names): self.up(n)
        time.sleep(wait)
    def type(self,s,wait=0.25):
        for ch in s:
            if ch in SHIFTED: self.key("Shift_L",SHIFTED[ch],wait=0.02)
            elif ch.isupper(): self.key("Shift_L",ch.lower(),wait=0.02)
            else: self.key(NAMES.get(ch,ch),wait=0.02)
        time.sleep(wait)
    def move(self,x,y): T.XTestFakeMotionEvent(self.d,-1,x,y,0); self.sync(0.08)
    def click(self,x,y,button=1,wait=0.35):
        self.move(x,y); T.XTestFakeButtonEvent(self.d,button,1,0); self.sync(0.08); T.XTestFakeButtonEvent(self.d,button,0,0); self.sync(0.02); time.sleep(wait)
    def drag(self,x0,y0,x1,y1):
        self.move(x0,y0); T.XTestFakeButtonEvent(self.d,1,1,0); self.sync(0.15)
        for i in range(1,6): self.move(x0+(x1-x0)*i//5, y0+(y1-y0)*i//5)
        T.XTestFakeButtonEvent(self.d,1,0,0); self.sync(0.3)
    def shot(self,path): subprocess.run(["import","-window","root",path],env=dict(os.environ,DISPLAY=self.name),check=True)
    def windows(self):
        out=subprocess.run(["xwininfo","-root","-tree"],env=dict(os.environ,DISPLAY=self.name),capture_output=True,text=True).stdout
        return [l for l in out.splitlines() if "sheets" in l.lower() and '(has no name)' not in l]
    def window_id(self):
        for l in self.windows():
            if '"sheets' in l and "x" in l: return int(l.split()[0],16)
    def focus(self):
        """no window manager here: hand the keyboard back to the window left"""
        X.XSetInputFocus.argtypes=[P,L,C.c_int,L]
        X.XSetInputFocus(self.d,self.window_id(),1,0); self.sync(0.3)
    def close_button(self):
        """what a window manager sends for the window's close button"""
        wid=self.window_id()
        class CM(C.Structure): _fields_=[("type",C.c_int),("serial",L),("send_event",C.c_int),("display",P),("window",L),("message_type",L),("format",C.c_int),("data",C.c_long*5)]
        class Ev(C.Union): _fields_=[("c",CM),("pad",C.c_long*24)]
        e=Ev(); c=e.c; c.type=33; c.window=wid; c.format=32
        c.message_type=X.XInternAtom(self.d,b"WM_PROTOCOLS",0); c.data[0]=X.XInternAtom(self.d,b"WM_DELETE_WINDOW",0)
        X.XSendEvent(self.d,wid,0,0,C.byref(e)); self.sync(0.8)
    def stop(self): self.x.terminate(); self.x.wait()

class App:
    def __init__(self, disp, binary, home, arg=None, spots=True):
        # the dump goes to memory: a slow disk write would stall frames
        self.dump="/dev/shm/sheets-test-%d.txt"%os.getpid()
        if os.path.exists(self.dump): os.remove(self.dump)
        env=dict(os.environ,DISPLAY=disp.name,HOME=home,XDG_DATA_HOME=home+"/data",SHEETS_DUMP=self.dump,MFL_ARENA_WARN_MB="0")
        if spots: env["SHEETS_SPOTS"]="1"
        else: env.pop("SHEETS_SPOTS",None)
        env.pop("WAYLAND_DISPLAY",None); env.pop("MACHIN_SHEETS_RECOVERY",None)
        self.log=open(home+"/app.log","a")
        self.p=subprocess.Popen([binary]+([arg] if arg else []),env=env,stdout=self.log,stderr=self.log)
        for _ in range(150):
            if os.path.exists(self.dump): break
            time.sleep(0.1)
        time.sleep(1.0)
    def alive(self): return self.p.poll() is None
    def state(self):
        for _ in range(30):
            try:
                s=open(self.dump).read()
                if "\nproblem " in s: return s
            except FileNotFoundError: pass
            time.sleep(0.05)
        return ""
    def line(self,key):
        for l in self.state().splitlines():
            if l.startswith(key+" "): return l[len(key)+1:]
        return ""
    def has(self,text): return text in self.state()
    def wait(self,t=5):
        try: return self.p.wait(t)
        except subprocess.TimeoutExpired: return None
    def kill(self):
        if self.alive(): self.p.kill(); self.p.wait()
