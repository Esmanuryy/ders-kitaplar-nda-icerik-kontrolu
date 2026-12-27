# Ders Kitabı Denetleyici

[![Testler](https://github.com/Esmanuryy/ders-kitaplar-nda-icerik-kontrolu/actions/workflows/testler.yml/badge.svg)](https://github.com/Esmanuryy/ders-kitaplar-nda-icerik-kontrolu/actions/workflows/testler.yml)

Ders kitaplarında içerik ve tutarlılık hatalarının otomatik tespiti. Yazılım Geliştirme I dersi dönem projesi.

PDF formatındaki bir ders kitabını okur. Argo ifadeleri, yazım hatalarını ve noktalama hatalarını sayfa numarası, açıklama ve düzeltme önerisiyle listeler; kitabın hata oranını hesaplayıp 100 üzerinden puanlar.

![Ana sayfa](docs/ana_sayfa.png)

**İçindekiler:** [Projenin amacı](#projenin-amacı) · [Kullanılan teknolojiler](#kullanılan-teknolojiler) · [Kurulum](#kurulum) · [Çalıştırma](#çalıştırma) · [Klasör yapısı](#klasör-yapısı) · [Projeyi geliştirmek](#projeyi-geliştirmek) · [Testler](#testler)

## Projenin amacı

Ders kitapları yüzlerce sayfadır ve yazım hatalarını gözle aramak uzun sürer. Bu proje, kitabı okuyan kişiye yardımcı olmak için kitabın tamamını tarar ve şüpheli yerleri sayfa numarasıyla gösterir. Kitabın dosyasını değiştirmez; son kararı kitabı inceleyen kişi verir.

Denetim yapay zekâ ile değil, sözlükler ve yazım kurallarıyla yapılır. Bu yüzden her bulgunun nedeni açıklanabilir.

## Kullanılan teknolojiler

| Teknoloji | Sürüm | Ne için kullanılıyor? |
|---|---|---|
| Python | 3.12 | Projenin programlama dili |
| Flask | 3.1.3 | Web sitesi |
| PyMuPDF | 1.28.2 | PDF'ten metin okuma, sayfa resmi ve PDF rapor |
| spylls | 0.1.7 | Hunspell yazım sözlüklerini kullanma (Türkçe ve İngilizce) |
| zemberek-python | 0.2.3 | Türkçe kelimelerin kökünü ve eklerini çözme |
| requests | 2.34.2 | TDK sözlük servisine bağlanma |
| HTML, CSS, JavaScript | - | Sitenin sayfası; ek bir kütüphane kullanılmaz |
| unittest | Python ile gelir | Otomatik testler |
| Git, GitHub Actions | - | Sürüm takibi ve testlerin her gönderimde çalışması |

**Veritabanı:** Projede veritabanı yoktur. Kelime listeleri ve son denetimler `veri/` klasöründe düz metin ve JSON dosyalarında tutulur, bu yüzden ayrıca bir veritabanı kurmak gerekmez.

## Neleri bulur?

| Kriter | Nasıl bakılır | Örnek |
|---|---|---|
| **Argo / uygunsuz ifade** | TDK Güncel Türkçe Sözlük'teki "argo" ve "kaba" etiketleri, argo listesi | salak, kanka |
| **Yazım** | Hunspell Türkçe sözlüğü, Zemberek, TDK, sık yapılan yanlışlar listesi | guzel → güzel, herkez → herkes, Keşistir → Kesiştir, okula okula → okula |
| **Büyük/küçük harf, kesme işareti** | Yazım kuralları | ankarada → Ankara'da, okul'da → okulda |
| **Noktalama** | TDK Yazım Kılavuzu'na dayalı kurallar | gitti.Sonra, kalem ,silgi |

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
  - **İngilizce ders:** Türkçe kurallar ve TDK yerine İngilizce sözlük ve İngilizce kurallar kullanılır. Yazım hataları, büyük harf (Monday, English, I), a/an, noktalama ve argo denetlenir. Amerikan ve İngiliz yazımlarının ikisi de doğru sayılır; Türkçe paragraflar atlanır. "Listen and fill in the blanks" gibi yönergelerle başlayan etkinlikler, kelime kutuları, şıklar ve öz değerlendirme tabloları da atlanır; aralarındaki okuma parçaları denetlenir.
- **Etkinlikleri atlama:** Etkinlik, alıştırma, kontrol noktası, çalışma yaprağı, performans görevi, ünite sonu soruları ve okuma metinlerinin çevresindeki soru bölümleri (Hazırlık, Metni Anlama ve Çözümleme, Fark Edelim…) atlanır. Başlığı olmayan sorular ("3. … neden önemlidir?"), yönergeler ("… açıklayınız.", "… boyayalım."), boşluk doldurmalar ve şıklar da metnin kendisinden tanınıp atlanır; bu bölümlerdeki yanlışlar öğrenci bulsun diye bilerek yazılır. Sonraki sayfaya taşan sorular da atlanır, yeni konu başlığından sonra denetim yeniden başlar.
- **Terimler:** sin, cos, kodon, elektroskop gibi terimler `veri/bilim_terimleri.txt` listesinden tanınır. Listede olmayan ama kitapta italik, kalın ya da birkaç kez aynı biçimde yazılan kelimeler terim sayılır ve ayrı bir kutuda gösterilir.
- **Sayfa aralığı:** Kitabın tamamı yerine yalnızca bir ünite (örneğin 20–45. sayfalar) denetlenebilir.
- **Tarama özeti:** Kaç kelimenin tarandığı, kaç hata bulunduğu ve o an listede kaçının gösterildiği yazar; süzgeç ya da arama kullanılınca yenilenir.
- **Haritalar ve eski metinler:** Harita üzerindeki yer adları hata sayılmaz, ayrılan özel isimlere yazılır. Eski şiir, mektup ya da eski Türkçe metin bulunan sayfalardaki eski sözler (unutduğum, kılgıl) terim kutusunda gösterilir. Yazım yanlışı bulduran alıştırmalar atlanır.
- **Taranan / tüm kelimeler:** Kitaptan okunan bütün kelimelerin kaçının denetlendiğini gösterir (örneğin 25.336 / 40.677). Aradaki fark atlanan etkinlikler ve düzgün okunamayan yerlerdir; hata oranı taranan kelimelere göre hesaplanır. Resimlerin içindeki yazılar sayılmaz.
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

Kurulum için internet bağlantısı gerekir. Adımlar Windows içindir; diğer sistemler aşağıda ayrıca yazıyor.

**1. Python 3.12'yi kurun.** [python.org/downloads](https://www.python.org/downloads/) sayfasından bir **3.12** sürümü indirin. Kurulumda "Add python.exe to PATH" kutusunu işaretleyin. Zemberek daha yeni Python sürümleriyle çalışmaz. Bilgisayarda başka bir Python sürümü varsa silmeniz gerekmez. Kurulduğunu kontrol etmek için:

```
py -3.12 --version
```

**2. Proje klasörünü açın.** ZIP dosyasını bir klasöre çıkarın. `app.py` dosyasının bulunduğu klasörde boş bir yere Shift tuşuyla sağ tıklayıp PowerShell'i açın. Projeyi GitHub'dan almak isterseniz:

```
git clone https://github.com/Esmanuryy/ders-kitaplar-nda-icerik-kontrolu.git
cd ders-kitaplar-nda-icerik-kontrolu
```

**3. Kütüphaneleri kurun.** Gereken bütün kütüphaneler sürümleriyle `requirements.txt` dosyasında yazar:

```
py -3.12 -m pip install -r requirements.txt
```

**4. Kurulumu deneyin.** Sonunda `OK` yazıyorsa kurulum tamamdır:

```
py -3.12 -m unittest discover -s testler
```

**macOS ve Linux:** Komutlarda `py -3.12` yerine `python3.12` yazın. `Siteyi Ac.bat` yalnızca Windows'ta çalışır; siteyi `python3.12 app.py` ile açın.

## Çalıştırma

**Web sitesi:** `Siteyi Ac.bat` dosyasına çift tıklayın. Site açılır ve tarayıcıda kendiliğinden gösterilir. Kapatmak için siyah pencereyi kapatın.

Komut satırından açmak için:
```
py -3.12 app.py
```
Sonra tarayıcıda `http://127.0.0.1:5000` adresini açın.

**İlk deneme:**
1. Ana sayfadaki "Örnek bir denetimi deneyin" bağlantısına basın; hazır bir metin denetlenir.
2. "Yeni denetim"e basıp kitap türünü seçin ve projeyle gelen `ornek_kitap.pdf` dosyasını yükleyin.
3. "Denetimi başlat"a basın. Düğmelerin ne işe yaradığı üstteki "Yardım" penceresinde yazar.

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

**Sık karşılaşılan sorunlar**

| Sorun | Çözüm |
|---|---|
| `No suitable Python runtime found` | Python 3.12 kurulu değildir; 1. adımı yapın. |
| `No module named 'typing.io'` | Program başka bir Python sürümüyle açılmıştır; komutu `py -3.12` ile başlatın. |
| `No module named 'flask'` ya da `'pkg_resources'` | Kütüphaneler eksiktir; 3. adımı yeniden yapın. |
| "TDK'ye ulaşılamadı" uyarısı | Denetim bilgisayardaki sözlükle devam eder. Sitede TDK seçeneğini kapatabilirsiniz. |
| Site açılmıyor, 5000 numaralı kapı dolu | Açık kalan eski site penceresini kapatıp yeniden deneyin. |

## İnternette yayınlama

Site bir sunucuda da çalışabilir. [Render](https://render.com) için `render.yaml` hazırdır:

1. Render'da bir hesap açın ve "New → Blueprint" ile bu GitHub deposunu seçin.
2. Render `render.yaml` dosyasını okuyup siteyi kurar ve bir adres verir.

Başka bir sunucuda: `pip install -r requirements.txt`, sonra `gunicorn --workers 1 --threads 4 --timeout 900 --bind 0.0.0.0:$PORT app:app`.
Kendi bilgisayarınızda ağdaki diğer cihazlara açmak için `DENETLEYICI_HOST=0.0.0.0` ortam değişkeniyle `py -3.12 app.py` çalıştırın.

Not: Yayındaki sitede "Bu hata değil" ile eklenen kelimeler ve son denetimler sunucuda tutulur ve siteyi kullanan herkes için geçerlidir; ücretsiz sunucularda site yeniden başlayınca sıfırlanır.

## Klasör yapısı

```
Siteyi Ac.bat           Çift tıklayınca siteyi açar (Windows)
requirements.txt        Gereken kütüphaneler ve sürümleri
app.py                  Web sitesi (Flask)
denetle.py              Komut satırı
olcum.py                Doğruluk ölçümü
ornek_kitap.pdf         Denemek için hatalı örnek kitap
ornek_pdf_olustur.py    Örnek kitabı üreten betik
render.yaml             İnternette yayınlama ayarları
denetim/                Denetim kodu
  denetleyici.py          Hepsini birleştiren Denetleyici sınıfı
  pdf.py                  PDF'ten paragraf çıkarma (bozuk harf, sütun, tireleme, formül düzeltmeleri)
  kelime.py               Argo ve yazım denetimi, düzeltme önerileri
  buyuk_kucuk.py          Büyük / küçük harf hataları
  noktalama.py            Noktalama kuralları ve iki kez yazılmış kelimeler
  ozel_isim.py            Özel isimleri ayırma
  ingilizce.py            İngilizce kitapların denetimi (Türkçe denetimden ayrı çalışır)
  terim.py                Terim olabilecek kelimeleri ayırma
  sayfa_suzgeci.py        Harita adları, eski metin alıntıları ve süslü yazı tipleri (sayfanın bütününe bakar)
  karsilastirma.py        İki baskıyı karşılaştırma
  degerlendirme.py        Hata oranı, puan ve değerlendirme
  sozluk.py               Zemberek ve Hunspell
  tdk.py                  TDK sözlük istemcisi (önbellekli)
  metin.py                Türkçe harf ve kelime yardımcıları
  rapor.py                Bulgu kaydı, CSV, HTML ve PDF rapor
veri/                   Kelime listeleri
  argo_listesi.txt        Argo ve uygunsuz kelimeler
  yaygin_yanlislar.txt    Sık yapılan yazım yanlışları (yanlış=doğru)
  ozel_isimler.txt        Büyük harfle başlaması gereken özel isimler
  bilim_terimleri.txt     Genel sözlüklerde bulunmayan bilim, din ve tarih terimleri
  izinli_kelimeler.txt    Sözlükte olmayan ama doğru kelimeler ("Bu hata değil" ile eklenenler dahil)
  *_en.txt                İngilizce kitaplar için aynı listeler
sozluk/                 Türkçe ve İngilizce (İngiltere) Hunspell sözlükleri
templates/index.html    Sitenin sayfası
static/                 Görünüm (stil.css) ve davranış (uygulama.js)
testler/                Otomatik testler ve doğruluk ölçümü metni
  test_denetim.py         Türkçe denetim ve PDF okuma
  test_ingilizce.py       İngilizce denetim
  test_site.py            Sitenin kendisi
docs/                   README ekran görüntüleri
.github/workflows/      GitHub'da her gönderimde çalışan testler
```

## Projeyi geliştirmek

| Ne değişecek? | Nereye bakılır? |
|---|---|
| Argo listesine kelime eklemek | `veri/argo_listesi.txt`, her satıra bir kelime |
| Sık yapılan bir yanlışı eklemek | `veri/yaygin_yanlislar.txt`, `yanlış=doğru` biçiminde |
| Hata sayılan doğru bir kelimeyi eklemek | `veri/izinli_kelimeler.txt` ya da sitedeki "Bu hata değil" düğmesi |
| Noktalama kuralı eklemek | `denetim/noktalama.py` |
| Puan hesabını değiştirmek | `denetim/degerlendirme.py` |
| Sitenin yazıları ve görünümü | `templates/index.html`, `static/stil.css` |

Değişiklikten sonra site kapatılıp yeniden açılır ve testler çalıştırılır.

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
- Etkinlik ya da örnek başlığından sonra, yeni bir konu başlığı gelmezse sayfanın kalanı atlanır; bölümün tam nerede bittiği her zaman anlaşılamaz.
- Bugünün Türkçesiyle yazılmamış edebî metinlerden alınan tek tük sözler (bilmekdir gibi) yine hata olarak çıkabilir; edebiyat kitaplarında bulgular elle gözden geçirilmelidir.
- Terim sayılan bir kelime gerçekte yazım hatası olabilir; bu yüzden ayrı kutuda gösterilir.
- Metni PDF'ten bozuk çıkan paragraflar denetlenmez; site bu sayfaları ayrıca bildirir.
- Yüklenen PDF, sayfaları gösterilebilsin diye yalnızca bu bilgisayarda geçici klasörde tutulur; site kapanınca silinir.
- Taranmış (resim) PDF'ler okunamaz; önce OCR gerekir.
- TDK sitesi yoğun istekte cevap vermeyebilir. Cevaplar `veri/tdk_onbellek.json` dosyasına kaydedilir; aynı kitabın ikinci taraması çok daha hızlıdır.

## Kaynaklar

- İngilizce Hunspell sözlüğü (en_US): [spylls](https://github.com/zverok/spylls) paketiyle gelir
- İngiltere İngilizcesi sözlüğü (en_GB): [LibreOffice dictionaries](https://github.com/LibreOffice/dictionaries) (LGPL, `sozluk/README_en_GB.txt`)
- Türkçe Hunspell sözlüğü: [tdd-ai/hunspell-tr](https://github.com/tdd-ai/hunspell-tr) (MPL-2.0, `sozluk/LICENSE`)
- Argo listesinin bir bölümü: [ooguz/turkce-kufur-karaliste](https://github.com/ooguz/turkce-kufur-karaliste) (CC BY-SA 4.0)
- Zemberek (zemberek-python), PyMuPDF, spylls, Flask, TDK sözlük servisi (sozluk.gov.tr)

## Geliştirici

Esmanur Yılmaz - 24130781
