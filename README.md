# Ganimet

Steam, Epic Games, GOG ve diğer mağazalardaki bedava ve indirimli oyunları tek ekranda toplayan Windows uygulaması. Kendi penceresinde çalışır, kapatınca saatin yanındaki simgeden taramayı sürdürür.

## Özellikler

- Şu an bedava olan ve yakında bedava olacak oyunlar, bitiş süreleriyle
- Aynı oyunun farklı mağazalardaki fiyatlarını karşılaştırma
- Mağaza, indirim, fiyat, puan ve türe göre filtreleme
- İndirimde olmayan oyunlar için de mağazalarda canlı arama
- Steam ile giriş: istek listendeki indirimler, isteğe bağlı olarak sahip olduğun oyunlar
- Yeni bedava oyunlar ve istek listesi indirimleri için Windows bildirimi
- USD ve yaklaşık TL fiyat, açık ve koyu tema

## Kurulum

Windows 10/11 ve [Python 3](https://www.python.org/downloads/) gerekir (Windows 11 ve Python 3.13 ile denendi).

**Uygulama olarak:** Bu repoyu indir ve `paketle.bat` dosyasını çalıştır. Uygulama `dist\Ganimet\Ganimet.exe` olarak oluşur. Klasörün tamamını istediğin yere taşıyabilirsin. Windows ile başlatma seçeneği tepsi simgesinin menüsündedir.

**Tarayıcıda, paket kurmadan:** `baslat.bat` dosyasına çift tıkla. Sayfa `http://127.0.0.1:8787` adresinde açılır. Kapatmak için `durdur.bat` dosyasını çalıştır.

Mağazaların istek sınırları olduğu için ilk tarama parça parça ilerler. Bedava oyunlar hemen gelir, bütün indirimlerin dolması yarım saat kadar sürebilir. Bildirimler yalnızca program açıkken çalışır.

## Gizlilik

- Sunucu yalnızca kendi bilgisayarından erişilebilir (`127.0.0.1`).
- Steam girişi Steam'in kendi sayfasında yapılır. Şifre uygulamaya gelmez.
- Steam API anahtarı isteğe bağlıdır, Windows'un şifrelemesiyle (DPAPI) `data/` klasöründe saklanır (uygulamada `%LOCALAPPDATA%\Ganimet`).
- `data/` klasörü repoya eklenmez.

## Veri kaynakları

Steam, GOG, Epic Games, [CheapShark](https://www.cheapshark.com), [GamerPower](https://www.gamerpower.com) ve [ExchangeRate-API](https://www.exchangerate-api.com). Bazı mağaza adresleri resmi olarak belgelenmemiştir ve değişebilir. CheapShark'tan gelen fiyatlar ABD fiyatıdır.

Bu proje adı geçen mağazalarla bağlantılı değildir.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `desktop.py` | Uygulama penceresi, tepsi simgesi, Windows ile başlatma |
| `paketle.bat` | Ganimet.exe dosyasını üretir |
| `app.py` | Yerel sunucu, tarama zamanlaması, bildirimler |
| `sources.py` | Mağaza kaynakları |
| `account.py` | Steam girişi ve istek listesi |
| `web/` | Arayüz |
