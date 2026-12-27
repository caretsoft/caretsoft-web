# 프로그램을 영어·일본어로 띄워서 화면에 남은 한국어를 찾는다.
#   CARET_LANG=en xvfb-run python3 tools/i18n_audit.py caretzip [--shot out.png]
import os, re, sys, importlib, tkinter as tk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps'))
HAN = re.compile('[가-힣]')
name = sys.argv[1]
shot = sys.argv[sys.argv.index('--shot') + 1] if '--shot' in sys.argv else None
found = set()

def walk(w):
    try:
        for opt in ('text', 'label'):
            try:
                v = w.cget(opt)
                if isinstance(v, str) and HAN.search(v): found.add(v)
            except Exception: pass
        if isinstance(w, tk.Canvas):
            for it in w.find_all():
                try:
                    v = w.itemcget(it, 'text')
                    if HAN.search(v or ''): found.add(v)
                except Exception: pass
        if isinstance(w, tk.Menu):
            for i in range((w.index('end') or -1) + 1):
                try:
                    v = w.entrycget(i, 'label')
                    if HAN.search(v or ''): found.add(v)
                except Exception: pass
        if isinstance(w, (tk.Tk, tk.Toplevel)):
            t = w.title()
            if HAN.search(t): found.add('[title] ' + t)
    except Exception: pass
    for c in w.winfo_children(): walk(c)

def audit(root):
    root.update(); root.update_idletasks()
    walk(root)
    if shot:
        os.system(f'import -window root {shot} 2>/dev/null')
    for s in sorted(found): print('KO>', repr(s))
    print('TOTAL', len(found))
    os._exit(0)

orig = tk.Misc.mainloop
def ml(self, n=0):
    self.after(2500, lambda: audit(self))
    orig(self, n)
tk.Misc.mainloop = ml
sys.argv = [name, '--demo']
mod = importlib.import_module(name)
if '--installer' in sys.argv or os.environ.get('AUDIT_INSTALLER'):
    mod.ui.InstallerWindow(mod.SPEC).run()
else:
    mod.main()
