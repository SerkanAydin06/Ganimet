import sys,time,shutil,threading
from pathlib import Path
sys.dont_write_bytecode=True; sys.path.insert(0,sys.argv[1]); import app
D=app.DATA=Path(sys.argv[2])/"t14"; shutil.rmtree(D,ignore_errors=True); D.mkdir()
A=app.account; A.wishlist=lambda i:[]; A.wishlist_offers=lambda i:[]; s=app.STORE=app.Store(); s.resync=lambda:None
A.profile=lambda i:None; s.login("1"); assert s.account["name"]=="Steam hesabı"
A.profile=lambda i:("Ad","https://x/a.jpg"); s.sync_account(); assert (s.account["name"],s.account["avatar"])==("Ad","https://x/a.jpg")
A.profile=lambda i:None; s.sync_account(); s.login("1"); assert s.account["name"]=="Ad"
print("hesap testi TAMAM")
# eşitleme sürerken anahtar silinirse kütüphane geri gelmez; çıkınca hata kaydı kalmaz
s.account.update(key="K",owned=[],games=[]); A.unseal=lambda k:k
def slow(i,k): s.account["key"]=None; return [{"appid":1,"title":"x","mins":0}]
A.owned=slow; s.sync_account(); assert s.account["games"]==[] and s.account["owned"]==[]
def other(i,k): s.account={"steamid":"2","name":"Yeni","avatar":""}; return []
s.account["key"]="K"; A.owned=other; s.sync_account(); assert s.account["steamid"]=="2" and s.account["synced"]
s.errors[app.WISHLIST]="x"; s.logout(); assert not s.errors and s.sync_account()==[]
print("hesap degisim testi TAMAM")
