import sys,time
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.dont_write_bytecode=True; sys.path.insert(0,sys.argv[1]); import app,sources,desktop
app.DATA=Path(sys.argv[2])
iso=lambda s:(datetime.now(timezone.utc)+timedelta(seconds=s)).isoformat()
O=sources.offer
a=O("Deneme Oyunu","Steam",5.0,10.0,"https://a/")
b=O("Deneme Oyunu","Epic Games",0.0,0.0,"https://b/",pct=100,start=iso(2),end=iso(4),endExact=True)
s=app.Store(); s.offers={"GOG":[a,b]}; s.rebuild(); g=s.games[0]
assert (g["offers"][0]["store"],g["price"],g["soon"],g["upcoming"])==("Steam",5.0,False,True)
y=app.query(s.current(),{"view":"yakinda"})["games"]; assert len(y)==1 and y[0]["soon"] and y[0]["offers"][0]["store"]=="Epic Games"
r=s.rev; time.sleep(2.2); assert s.current()[0]["free"] and s.rev==r+1, "baslayan kampanya"
time.sleep(2); g=s.current()[0]; assert not g["free"] and len(g["offers"])==1, "biten kampanya"
assert app.query(s.games,{"offset":"inf","limit":"nan"})["total"]==1
print("arka uc TAMAM; calisma alani", desktop.work_area())
