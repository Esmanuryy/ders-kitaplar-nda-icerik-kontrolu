# Ders Kitabı Denetleyici

[![Testler](https://github.com/Esmanuryy/ders-kitaplar-nda-icerik-kontrolu/actions/workflows/testler.yml/badge.svg)](https://github.com/Esmanuryy/ders-kitaplar-nda-icerik-kontrolu/actions/workflows/testler.yml)

Ders kitaplarında içerik ve tutarlılık hatalarının otomatik tespiti. Yazılım Geliştirme I dersi dönem projesi.

PDF formatındaki bir ders kitabını okur. Argo ifadeleri, yazım hatalarını ve noktalama hatalarını sayfa numarası, açıklama ve düzeltme önerisiyle listeler; kitabın hata oranını hesaplayıp 100 üzerinden puanlar.

![Ana sayfa](docs/ana_sayfa.png)

## Neleri bulur?

| Kriter | Nasıl bakılır | Örnek |
|---|---|---|
| **Argo / uygunsuz ifade** | TDK Güncel Türkçe Sözlük'teki "argo" ve "kaba" etiketleri, argo listesi | salak, kanka |
| **Yazım** | Hunspell Türkçe sözlüğü, Zemberek, TDK, sık yapılan yanlışlar listesi | guzel → güzel, herkez → herkes, Keşistir → Kesiştir |
| **Büyük/küçük harf, kesme işareti** | Yazım kuralları | ankarada → Ankara'da, okul'da → okulda |
| **Noktalama** | TDK Yazım Kılavuzu'na dayalı kurallar | gitti.Sonra, kalem ,silgi, okula okula |

## Doğruluk

`olcum.py`, hatasız bir metne türü ve yeri bilinen 206 hata yerleştirip programın bunların kaçını bulduğunu ölçer (TDK kapalı):

| | Yakalama oranı | İsabet oranı | Hatasız metinde yanlış alarm |
|---|---|---|---|
| Yapıştırılan metin | **%94** | **%100** | 0 |
| PDF | **%93** | **%100** | 0 |

- **Yakalama oranı:** yerleştirilen hataların yüzde kaçı bulundu.
- **İsabet oranı:** programın gösterdiği bulguların yüzde kaçı gerçekten hataydı.

Hata türlerine göre ayrıntılı sonuç: [testler/olcum_sonucu.md](testler/olcum_sonucu.md). Kaçırılan hataların çoğu başka geçerli bir kelimeye dönüşen yanlışlardır (deste → destek gibi); bunlar anlama bakılmadan bulunamaz.

## Özellikler

- **Kitap türü:** Kitap yüklenmeden önce seçilmesi zorunludur.
  - **Sözel ders** (Türkçe, tarih, coğrafya, hayat bilgisi…): bütün kurallar uygulanır.
  - **Sayısal ders** (matematik, fizik, kimya, biyoloji…): formüller, işaretler ve değişkenler hata sayılmaz; örnek çözümler, uygulamalar ve alıştırmalar atlanır.
  - **İngilizce ders:** Türkçe kurallar ve TDK yerine İngilizce sözlük ve İngilizce kurallar kullanılır. Yazım hataları, büyük harf (Monday, English, I), a/an, noktalama ve argo denetlenir. Amerikan ve İngiliz yazımlarının ikisi de doğru sayılır; Türkçe paragraflar ve "Find the mistakes" gibi alıştırmalar atlanır.
- **Etkinlikleri atlama:** "1. ETKİNLİK", "Sıra Sizde", "Ölçme ve Değerlendirme" gibi bölümler atlanır; bu bölümlerdeki yanlışlar öğrenci bulsun diye bilerek yazılır.
- **Sayfa aralığı:** Kitabın tamamı yerine yalnızca bir ünite (örneğin 20–45. sayfalar) denetlenebilir.
- **Tarama özeti:** Kaç kelimenin tarandığı, kaç hata bulunduğu ve o an listede kaçının gösterildiği yazar; süzgeç ya da arama kullanılınca yenilenir.
- **Hata tespit oranı ve değerlendirme:** 1000 kelimedeki hata, hatasız kelime oranı, 100 üzerinden puan ve "Çok iyi / İyi / Orta / Zayıf" değerlendirmesi.
- **Sayfalara göre hata dağılımı:** Hataların hangi sayfalarda yoğunlaştığını gösteren grafik; çubuğa tıklayınca liste o sayfalara süzülür.
- **Sayfa görüntüleyici:** Sayfa numarasına tıklanınca kitabın o sayfası açılır ve hatalı kelime sarıyla işaretlenir.
- **"Bu hata değil":** Yanlış çıkan bir kelime tek tıkla izinli kelimelere eklenir ve bir daha hata sayılmaz; "Geri al" ile vazgeçilebilir.
- **Raporlar:** PDF (puanlı, sayfa numaralı), HTML ve Excel (CSV).
- **Son denetimler:** Denetlenen kitapların puanları ana sayfada listelenir.
- **Özel isimler** (Newton, Ankara, Dr. Gülbike YILDIRIM, Weser (Viza)) ayrılır ve hata sayılmaz.
- **Emin olunamayan yerde hata yazılmaz:** alıntılardaki eski yazımlar, açıklaması verilen terimler ("sıçgan (sıçan)"), ad listeleri ve PDF'te bölünmüş kelime parçaları hata sayılmaz.
- **Karanlık tema**, telefon uyumlu tasarım, geçiş animasyonları (bilgisayarda "hareketi azalt" ayarı açıksa kapanır).

![Denetim sonucu](docs/sonuc.png)

## Nasıl çalışır?

```mermaid
flowchart LR
    A[PDF / metin] --> B[PDF okuma<br/>bozuk harf, sütun, tire,<br/>süslü başlık, formül]
    B --> C[Etkinlik ve alıştırmaları atla]
    C --> D[Özel isimleri ayır]
    D --> E[Her kelimeyi denetle<br/>argo · yazım · noktalama]
    E --> F[Sözlükler<br/>Hunspell · Zemberek · TDK]
    E --> G[Bulgular]
    G --> H[Hata oranı ve puan]
    G --> I[Site · PDF · HTML · CSV]
```

## Kurulum

Python 3.12 gerekir (Zemberek yeni Python sürümleriyle uyumsuzdur).

```
py -3.12 -m pip install -r requirements.txt
```

## Kullanım

**Web sitesi:** `Siteyi Ac.bat` dosyasına (ya da masaüstündeki kısayola) çift tıklayın. Site açılır ve tarayıcıda kendiliğinden gösterilir. Kapatmak için siyah pencereyi kapatın. Ana sayfadaki "Örnek bir denetimi deneyin" bağlantısı hazır bir örneği denetler.

Komut satırından açmak için:
```
py -3.12 app.py
```
Adres: `http://127.0.0.1:5000`

**Komut satırı:**
```
py -3.12 denetle.py kitap.pdf                 # TDK ile
py -3.12 denetle.py kitap.pdf --cevrimdisi    # TDK'ye bağlanmadan
py -3.12 denetle.py kitap.pdf --etkinlikleri-denetle   # etkinlik bölümlerini de denetle
py -3.12 denetle.py kitap.pdf --tur sayisal   # matematik, fizik gibi sayısal ders kitabı
py -3.12 denetle.py kitap.pdf --tur ingilizce # İngilizce ders kitabı
```
Çıktı: `rapor.csv` ve `rapor.html`

**Örnek PDF:** `ornek_kitap.pdf` içinde bilerek bırakılmış hatalar var. Yeniden üretmek için: `py -3.12 ornek_pdf_olustur.py`

## İnternette yayınlama

Site bir sunucuda da çalışabilir. [Render](https://render.com) için `render.yaml` hazırdır:

1. Render'da bir hesap açın ve "New → Blueprint" ile bu GitHub deposunu seçin.
2. Render `render.yaml` dosyasını okuyup siteyi kurar ve bir adres verir.

Başka bir sunucuda: `pip install -r requirements.txt`, sonra `gunicorn --workers 1 --threads 4 --timeout 900 --bind 0.0.0.0:$PORT app:app`.
Kendi bilgisayarınızda ağdaki diğer cihazlara açmak için `DENETLEYICI_HOST=0.0.0.0` ortam değişkeniyle `py -3.12 app.py` çalıştırın.

Not: Yayındaki sitede "Bu hata değil" ile eklenen kelimeler ve son denetimler sunucuda tutulur ve siteyi kullanan herkes için geçerlidir; ücretsiz sunucularda site yeniden başlayınca sıfırlanır.

## Proje yapısı

```
app.py                  Web sitesi (Flask)
denetle.py              Komut satırı
olcum.py                Doğruluk ölçümü
denetim/                Denetim kodu
  denetleyici.py          Hepsini birleştiren Denetleyici sınıfı
  pdf.py                  PDF'ten paragraf çıkarma (bozuk harf, sütun, tireleme, formül düzeltmeleri)
  kelime.py               Argo ve yazım denetimi, düzeltme önerileri
  buyuk_kucuk.py          Büyük / küçük harf hataları
  noktalama.py            Noktalama ve tekrar kuralları
  ozel_isim.py            Özel isimleri ayırma
  ingilizce.py            İngilizce kitapların denetimi (Türkçe denetimden ayrı çalışır)
  degerlendirme.py        Hata oranı, puan ve değerlendirme
  sozluk.py               Zemberek ve Hunspell
  tdk.py                  TDK sözlük istemcisi (önbellekli)
  metin.py                Türkçe harf ve kelime yardımcıları
  rapor.py                Bulgu kaydı, CSV, HTML ve PDF rapor
veri/                   Kelime listeleri
  argo_listesi.txt        Argo ve uygunsuz kelimeler
  yaygin_yanlislar.txt    Sık yapılan yazım yanlışları (yanlış=doğru)
  ozel_isimler.txt        Büyük harfle başlaması gereken özel isimler
  izinli_kelimeler.txt    Sözlükte olmayan ama doğru kelimeler ("Bu hata değil" ile eklenenler dahil)
  *_en.txt                İngilizce kitaplar için aynı listeler
sozluk/                 Türkçe Hunspell sözlüğü
templates/, static/     Sitenin sayfası, görünümü ve davranışı
testler/                Otomatik testler ve doğruluk ölçümü metni
docs/                   README ekran görüntüleri
.github/workflows/      GitHub'da her gönderimde çalışan testler
```

## Testler

```
py -3.12 -m unittest discover -s testler -v
py -3.12 olcum.py
```
Testler hatalı cümlelerde hatanın bulunduğunu, doğru cümlelerde yanlış alarm çıkmadığını, PDF okumayı, kitap türünü, sayfa aralığını, PDF raporu ve "Bu hata değil" özelliğini kontrol eder. `test_site.py` siteyi de dener: sayfanın açılması, metin ve PDF gönderme, hatalı dosya uyarıları, raporların inmesi, iki baskının karşılaştırılması, puan hesabı, geçmiş ve TDK'ye ulaşılamaması. Yardım penceresinin sitedeki düğme ve seçenekleri anlattığını da kontrol eder. GitHub'a her gönderimde testler ve doğruluk ölçümü kendiliğinden çalışır (yukarıdaki "Testler" rozeti).

## Bilinen sınırlar

- Her kelime kendi başına denetlenir; kelimeler birleştirilip anlam aranmaz. Bu yüzden anlam gerektiren hatalar ("bende geldim", "bir kaç" yerine "birkaç") ve başka geçerli bir kelimeye dönüşen yanlışlar bulunamaz.
- Fazladan boşluklar hata sayılmaz.
- İngilizce kitaplarda dil bilgisi (zamanlar, "she go" gibi özne-yüklem uyumu) denetlenmez; doğruluk oranları yalnızca Türkçe denetim için ölçülmüştür.
- TDK kapalıyken eski Türkçe terimler (bodun, toygun) ve bazı bilimsel terimler sözlükte bulunmadığı için hata olarak çıkabilir. TDK açıkken bu durum azalır; "Bu hata değil" düğmesiyle de listeye eklenebilir.
- Sayısal kitaplarda "ÖRNEK" ya da "Uygulama" başlığından sonra sayfanın kalanı atlanır; bölümün nerede bittiği anlaşılamaz.
- Metni PDF'ten bozuk çıkan paragraflar denetlenmez; site bu sayfaları ayrıca bildirir.
- Yüklenen PDF, sayfaları gösterilebilsin diye yalnızca bu bilgisayarda geçici klasörde tutulur; site kapanınca silinir.
- Taranmış (resim) PDF'ler okunamaz; önce OCR gerekir.
- TDK sitesi yoğun istekte cevap vermeyebilir. Cevaplar `veri/tdk_onbellek.json` dosyasına kaydedilir; aynı kitabın ikinci taraması çok daha hızlıdır.

## Kaynaklar

- İngilizce Hunspell sözlüğü (en_US): [spylls](https://github.com/zverok/spylls) paketiyle gelir
- Türkçe Hunspell sözlüğü: [tdd-ai/hunspell-tr](https://github.com/tdd-ai/hunspell-tr) (MPL-2.0, `sozluk/LICENSE`)
- Argo listesinin bir bölümü: [ooguz/turkce-kufur-karaliste](https://github.com/ooguz/turkce-kufur-karaliste) (CC BY-SA 4.0)
- Zemberek (zemberek-python), PyMuPDF, spylls, Flask, TDK sözlük servisi (sozluk.gov.tr)

## Geliştirici

Esmanur Yılmaz - 24130781
