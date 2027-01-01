# Ganimet

Steam, Epic Games, GOG ve diğer mağazalardaki bedava ve indirimli oyunları tek ekranda toplayan Windows uygulaması. Kendi penceresinde çalışır, kapatınca saatin yanındaki simgeden taramayı sürdürür.

## Özellikler

- Bedava oyun takvimi: hangi oyun ne zaman bitiyor, sırada ne var
- Her zaman ücretsiz oyunlar: Counter-Strike 2, Dota 2, Fortnite gibi, yalnızca çok oynanan ya da sevilenler
- Hediyeler: Steam anahtarları, oyun içi hediyeler, deneme sürümleri, indirim kodu ve kart kampanyası sayfaları
- “Aldım” işareti: aldığın oyunlar listeden kalkar, toplam değeri görünür
- Almadığın bedava oyunlar bitmeden hatırlatma
- Aynı oyunun farklı mağazalardaki fiyatlarını karşılaştırma
- Mağaza, Türkçe desteği, indirim, fiyat, puan ve türe göre filtreleme
- İndirimde olmayan oyunlar için de mağazalarda canlı arama
- Steam ile giriş: istek listendeki indirimler, isteğe bağlı olarak sahip olduğun oyunlar
- Tek istek listesi: kalple eklediğin oyunlar ve Steam istek listen, bütün mağazalarda birlikte takip edilir
- Fragman ve ekran görüntüleri, oyunun ayrıntılarında
- Oyunun kayıtlı en düşük fiyatı (ABD mağazaları) ve hedef fiyata inince bildirim
- Steam ve Epic sayfaları tarayıcı yerine kendi uygulamasında açılır (Ayarlar’dan kapatılabilir)
- Ne oynasam?: kütüphanenden sana bir oyun önerir, önce hiç oynamadıkların gelir
- Kütüphanem: Steam ve Epic’te sahip olduğun bütün oyunlar ve oynama sürelerin tek sayfada
- Epic kütüphanendeki oyunları işaretleme: Epic Games Launcher’da giriş yapman yeterli, şifre istenmez
- Bu bilgisayarda kurulu Epic ve Steam oyunlarını işaretleme (dosyalar yalnızca okunur, bir yere gönderilmez)
- Yeni bedava oyunlar ve istek listesi indirimleri için Windows bildirimi
- USD ve yaklaşık TL fiyat, açık ve koyu tema

## Kurulum

Windows 11 ile denendi.

[**Ganimet-Kurulum.exe dosyasını indir**](https://github.com/SerkanAydin06/Ganimet/releases/latest/download/Ganimet-Kurulum.exe) ve çalıştır. Yönetici izni ya da başka bir program gerekmez. Dosya dijital olarak imzalı olmadığı için Windows uyarı gösterebilir.

Uygulama yeni sürümleri saatte bir denetler, kendisi indirir; açılışta ya da pencere kapalıyken sormadan kurar. Kullandığın sürüm ve güncel olup olmadığı sol altta yazar. Windows ile birlikte başlar; bunu Ayarlar'dan kapatabilirsin.

Başka bilgisayara geçerken Ayarlar'daki **Dosyaya kaydet** ile istek listeni ve aldıklarını taşıyabilirsin. Kaldırmak için Windows Ayarları > Uygulamalar > Yüklü uygulamalar listesinden Ganimet'i seç.

## Telefonda

[**serkanaydin06.github.io/Ganimet**](https://serkanaydin06.github.io/Ganimet/) adresini telefonda ya da tablette aç. Ana ekrana eklersen kendi simgesiyle, tam ekran çalışır.

- **Android (Chrome):** menüden “Ana ekrana ekle” ya da “Uygulamayı yükle”
- **iPhone ve iPad (Safari):** Paylaş düğmesi, sonra “Ana Ekrana Ekle”

Fiyatları GitHub saatte bir tarar, bilgisayarının açık olması gerekmez. İstek listen, hedef fiyatların ve aldıkların yalnızca telefonunda durur. Bilgisayardaki Ganimet'te Ayarlar'dan kaydettiğin dosyayı telefondaki Menü'den yükleyebilirsin. Telefonda bildirim, hesap bağlama, kütüphane ve fiyat geçmişi yoktur.

## Geliştirme

**Paketleme:** `paketle.bat`, uygulamayı ve kurulum dosyasını `dist` klasörüne üretir. Yayınlamak için `app.py` içindeki `VERSION` değerini artırıp aynı numarayla etiket gönder (`v1.2.3`); GitHub Actions testleri çalıştırır, paketin açıldığını denetler ve yayınlar.

**Testler:** `python -X utf8 tests/calistir.py`

**Telefon sürümü:** `python -X utf8 mobil.py sayfa` eldeki verilerle sayfayı `sayfa` klasörüne üretir, `--dakika 45` eklenirse önce mağazaları tarar. Yayını `.github/workflows/mobil.yml` yapar; depoda Settings > Pages > Source alanında "GitHub Actions" seçili olmalıdır.

**Paketlemeden, tarayıcıda:** [Python 3](https://www.python.org/downloads/) kuruluysa `baslat.bat` dosyasına çift tıkla. Sayfa `http://127.0.0.1:8787` adresinde açılır. Kapatmak için `durdur.bat` dosyasını çalıştır.

Mağazaların istek sınırları olduğu için ilk tarama parça parça ilerler. Bedava oyunlar hemen gelir, bütün indirimlerin dolması yarım saat kadar sürebilir. Bildirimler yalnızca program açıkken çalışır.

## Gizlilik

- Sunucu yalnızca kendi bilgisayarından erişilebilir (`127.0.0.1`).
- Steam girişi Steam'in kendi sayfasında yapılır. Şifre uygulamaya gelmez.
- Steam API anahtarı isteğe bağlıdır, Windows'un şifrelemesiyle (DPAPI) `data/` klasöründe saklanır (uygulamada `%LOCALAPPDATA%\Ganimet`).
- `data/` klasörü repoya eklenmez.

## Veri kaynakları

Steam, GOG, Epic Games, [CheapShark](https://www.cheapshark.com), [GamerPower](https://www.gamerpower.com) ve [ExchangeRate-API](https://www.exchangerate-api.com). Bazı mağaza adresleri resmi olarak belgelenmemiştir ve değişebilir. CheapShark'tan gelen fiyatlar ABD fiyatıdır.

Yazı tipi: [Archivo](https://github.com/Omnibus-Type/Archivo), SIL Open Font License 1.1 (`web/OFL.txt`).

Bu proje adı geçen mağazalarla bağlantılı değildir.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `desktop.py` | Uygulama penceresi, tepsi simgesi, Windows ile başlatma |
| `update.py` | Kendi kendini güncelleme |
| `kurulum.py` | Kurulum programı |
| `kaldir.py` | Kaldırma |
| `paketle.py` | Uygulamayı ve kurulum dosyasını üretir |
| `app.py` | Yerel sunucu, tarama zamanlaması, bildirimler |
| `sources.py` | Mağaza kaynakları |
| `account.py` | Steam girişi ve istek listesi |
| `library.py` | Bilgisayardaki Steam ve Epic kayıtları |
| `opener.py` | Mağaza sayfalarını kendi uygulamasında açar |
| `web/` | Arayüz |
| `mobil.py` | Telefon sürümünü üretir |
| `mobil/` | Telefon sürümüne özgü arayüz dosyaları |
| `tests/` | Testler; internete çıkmaz, kullanıcı verisine dokunmaz |
