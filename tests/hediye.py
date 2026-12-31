"""Hediyeler sayfası: anahtar, oyun içi hediye ve deneme sürümü ayrımı; eski kodlar elenir, Bedava sayfası etkilenmez."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, opener, sources
app.DATA = Path(sys.argv[2]) / "hediye"; app.DATA.mkdir(); app.toast = lambda *a: None
day = lambda n: (datetime.now(timezone.utc) - timedelta(days=n)).strftime("%Y-%m-%d %H:%M:%S")
row = lambda title, plats, type="DLC", ago=5, **k: {"title": title, "platforms": plats, "type": type, "worth": "$5", "open_giveaway_url": "https://g/", "published_date": day(ago), **k}
sources.fetch = lambda url, retries=2: [
    row("Oyun (Steam) Key Giveaway", "PC, Steam", "Game", 9), row("Kilic Paketi (Steam) DLC Giveaway", "PC", ago=2), row("Deneme Playtest Steam Key Giveaway", "PC, Steam", "Early Access", 1),
    row("Eski Kod Key Giveaway", "PC", ago=900), row("Bitmis Paket Giveaway", "PC", end_date="2020-12-30 00:00:00"), row("Eklenti Giveaway", "PC", "Other"),
    row("Konsol Paketi Giveaway", "Xbox One"), row("Tarihsiz Paket Giveaway", "PC", published_date=None), row("Epicten (Epic Games) Giveaway", "PC, Epic Games Store", "Game"), row("Eski Oyun (GOG) Giveaway", "PC, GOG", "Game", 900)]
s = app.STORE = app.Store(); s.offers = {"GamerPower": sources.gamerpower_free()}; s.rebuild()
ask = lambda **p: [(g["title"], g["gift"]) for g in app.query(s.games, p, s.me())["games"]]
want = [("Deneme Playtest", "beta"), ("Kilic Paketi", "item"), ("Oyun", "key"), ("Tarihsiz Paket", "item")]
assert ask(view="hediye") == want, ask(view="hediye")
assert app.Handler.status(None)["gifts"] == 4
assert sorted(t for t, _ in ask(view="bedava")) == ["Epicten", "Eski Oyun"], "küçük mağaza ayarı kapalıyken anahtarlar yalnızca Hediyeler'de"
# Aldım denince kalkar; önceki sürümden kalan kayıtta yeni alanlar yoktur
i = next(g["id"] for g in s.games if g["title"] == "Oyun"); s.set_claims([{"id": i}], True); assert len(ask(view="hediye")) == 3
for o in s.offers["GamerPower"]: o.pop("gift"); o.pop("at")
s.rebuild(); assert ("Kilic Paketi", "") in ask(view="hediye")
# Steam'in kod penceresi
name, scheme, pattern, address = opener.APPS[0]; m = pattern.fullmatch("https://store.steampowered.com/account/registerkey"); assert address(m) == "steam://open/activateproduct"
assert not pattern.fullmatch("https://store.steampowered.com/account/registerkey?key=AAAA")
print("hediye TAMAM")
