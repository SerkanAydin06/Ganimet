# Ganimet

Steam, Epic Games, GOG ve diğer mağazalardaki bedava ve indirimli oyunları tek ekranda toplayan yerel uygulama.

## Özellikler

- Şu an bedava olan ve yakında bedava olacak oyunlar, bitiş süreleriyle
- Aynı oyunun farklı mağazalardaki fiyatlarını karşılaştırma
- Mağaza, indirim, fiyat, puan ve türe göre filtreleme
- İndirimde olmayan oyunlar için de mağazalarda canlı arama
- Steam ile giriş: istek listendeki indirimler, isteğe bağlı olarak sahip olduğun oyunlar
- Yeni bedava oyunlar ve istek listesi indirimleri için Windows bildirimi
- USD ve yaklaşık TL fiyat, açık ve koyu tema

## Kurulum

Windows ve [Python 3](https://www.python.org/downloads/) gerekir (Python 3.13 ile denendi). Ek paket gerekmez.

1. Bu repoyu indir.
2. `baslat.bat` dosyasına çift tıkla. Sayfa `http://127.0.0.1:8787` adresinde açılır.
3. Kapatmak için `durdur.bat` dosyasını çalıştır.

Mağazaların istek sınırları olduğu için ilk tarama parça parça ilerler. Bedava oyunlar hemen gelir, bütün indirimlerin dolması yarım saat kadar sürebilir. Bildirimler yalnızca program açıkken çalışır.

## Gizlilik

- Sunucu yalnızca kendi bilgisayarından erişilebilir (`127.0.0.1`).
- Steam girişi Steam'in kendi sayfasında yapılır. Şifre uygulamaya gelmez.
- Steam API anahtarı isteğe bağlıdır, Windows'un şifrelemesiyle (DPAPI) `data/` klasöründe saklanır.
- `data/` klasörü repoya eklenmez.

## Veri kaynakları

Steam, GOG, Epic Games, [CheapShark](https://www.cheapshark.com), [GamerPower](https://www.gamerpower.com) ve [ExchangeRate-API](https://www.exchangerate-api.com). Bazı mağaza adresleri resmi olarak belgelenmemiştir ve değişebilir. CheapShark'tan gelen fiyatlar ABD fiyatıdır.

Bu proje adı geçen mağazalarla bağlantılı değildir.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `app.py` | Yerel sunucu, tarama zamanlaması, bildirimler |
| `sources.py` | Mağaza kaynakları |
| `account.py` | Steam girişi ve istek listesi |
| `web/` | Arayüz |
