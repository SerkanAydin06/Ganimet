import sys,time,shutil,threading
from pathlib import Path
sys.dont_write_bytecode=True; sys.path.insert(0,sys.argv[1]); import app
D=app.DATA=Path(sys.argv[2])/"t15"; shutil.rmtree(D,ignore_errors=True); D.mkdir()
app.save("x.json",{"a":0}); f=open(D/"x.json"); threading.Timer(.6,f.close).start(); t=time.time(); app.save("x.json",{"a":1}); assert app.load("x.json",0)=={"a":1} and time.time()-t>.4
ts=[threading.Thread(target=lambda i=i:[app.save("x.json",{"a":i}) for _ in range(20)]) for i in range(8)]
[x.start() for x in ts]
while any(x.is_alive() for x in ts): app.load("x.json",0)
assert app.load("x.json",0); print("kayit testi TAMAM")
