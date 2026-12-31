"""Canlı arama: fiyatı olmayan oyun ancak gerçekten ücretsizse öyle yazılır."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources
app.DATA = Path(sys.argv[2]) / "arama"; app.DATA.mkdir()
item = lambda i, n, p=None: {"id": i, "name": n} | ({"price": {"initial": p, "final": p}} if p else {})
found = [item(1, "Hep Ucretsiz"), item(2, "Cikmamis"), item(3, "Ucretli", 999), item(4, "Yakinda Ucretsiz")]
info = [{"appid": 1, "is_free": True, "release": {}}, {"appid": 2, "release": {"is_coming_soon": True}}, {"appid": 4, "is_free": True, "release": {"is_coming_soon": True}}]
down = False
def fetch(url, retries=2):
    if "storesearch" in url: return {"items": found}
    if "GetItems" in url:
        if down: raise OSError
        return {"response": {"store_items": info}}
    if "cheapshark" in url: return [{"title": "Cikmamis", "storeID": "15", "salePrice": "8", "normalPrice": "10", "dealID": "d", "steamAppID": "2"}]
    return {"products": []}
sources.fetch = fetch
rows, errors = sources.live_search("x"); assert not errors
assert {o["title"]: o.get("unpriced", False) for o in rows if o["store"] == "Steam"} == {"Hep Ucretsiz": False, "Cikmamis": True, "Ucretli": False, "Yakinda Ucretsiz": True}
g = {x["title"]: x for x in app.group_offers(rows, {})}
assert g["Cikmamis"]["price"] == 8 and [o["store"] for o in g["Cikmamis"]["offers"]] == ["Fanatical", "Steam"], "satışta olan mağaza öne geçer"
assert g["Yakinda Ucretsiz"]["offers"][0]["unpriced"] and "unpriced" not in g["Hep Ucretsiz"]["offers"][0]
down = True; assert {o["title"] for o in sources.live_search("x")[0]} == {"Ucretli", "Cikmamis"}
# pakette indirimli görünen ücretsiz oyun indirim listesine girmez
sources.fetch = lambda url, r=2: {"1": {"success": True, "data": []}, "2": {"success": False}}
rows = [sources.offer(t, "Steam", 5., 10., "https://a/", appid=i, bundle=True) for i, t in ((1, "a"), (2, "b"))]
assert [o["pct"] for o in sources._own_prices(rows)] == [0, 50]
print("arama TAMAM")
