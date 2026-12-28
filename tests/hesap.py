import sys,time,shutil,threading
from pathlib import Path
sys.dont_write_bytecode=True; sys.path.insert(0,sys.argv[1]); import app
D=app.DATA=Path(sys.argv[2])/"t14"; shutil.rmtree(D,ignore_errors=True); D.mkdir()
A=app.account; A.wishlist=lambda i:[]; A.wishlist_offers=lambda i:[]; s=app.STORE=app.Store(); s.resync=lambda:None
A.profile=lambda i:None; s.login("1"); assert s.account["name"]=="Steam hesabı"
A.profile=lambda i:("Ad","https://x/a.jpg"); s.sync_account(); assert (s.account["name"],s.account["avatar"])==("Ad","https://x/a.jpg")
A.profile=lambda i:None; s.sync_account(); s.login("1"); assert s.account["name"]=="Ad"
print("hesap testi TAMAM")
