import sys,time,threading
from pathlib import Path
sys.dont_write_bytecode=True; sys.path.insert(0,sys.argv[1]); import app,desktop,update
app.DATA=Path(sys.argv[2])/"t9"; app.DATA.mkdir(exist_ok=True)
for f in app.DATA.glob("*.json"): f.unlink()
app.save("update.json",{"version":app.VERSION,"at":0})
toasts=[]; app.toast=lambda *a:toasts.append(a); update.cleanup=lambda:None
real=time.sleep; desktop.time.sleep=lambda s:real(min(s,.1))
D=desktop.Desktop; d=D.__new__(D); d.quitting=False; d.visible=True; d.opened=0; d.prefs={}; d.check=threading.Event(); done=[]
d.update=lambda:done.append(1)
res=iter([None,RuntimeError("x"),"9.9.9"]); calls=[]
def fetch():
    calls.append(app.UPDATE["state"]); r=next(res)
    if isinstance(r,Exception): raise r
    return r
update.fetch=fetch
threading.Thread(target=d.watch_updates,daemon=True).start()
real(.5); assert app.UPDATE["state"]=="current" and app.UPDATE["checked"] and len(toasts)==1, (app.UPDATE,toasts)
d.request_check(); real(.3); assert app.UPDATE["state"]=="error"
d.request_check(); real(.3); assert app.UPDATE["ready"]=="9.9.9" and not done, "pencere acikken kurmamali"
d.request_check(); real(.2); assert len(calls)==3
d.visible=False; d.check.set(); real(.3); assert done, "kapaliyken kurmali"
d.tell_updated(); assert len(toasts)==1
# açılışta bulunan güncelleme sormadan kurulur
app.UPDATE.update(ready=None,state=None,checked=None); e=D.__new__(D); e.quitting=False; e.visible=True; e.opened=time.time(); e.prefs={"version":app.VERSION}; e.check=threading.Event(); states=[]
e.update=lambda:states.append(app.UPDATE["state"]); update.fetch=lambda:"9.9.9"
threading.Thread(target=e.watch_updates,daemon=True).start(); real(.8); assert states==["installing"],states
# gizliyken açılınca eski denetim tazelenir
desktop.FROZEN=True; e.visible=False; e.check.clear(); app.UPDATE.update(ready=None,checked=0); e.window=type("W",(),{"show":lambda s:None,"native":None})(); e.show(); assert e.check.is_set() and time.time()-e.opened<2
print("guncelleme akisi TAMAM", toasts)
