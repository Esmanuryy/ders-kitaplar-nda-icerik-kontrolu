"""
Otomatik testler. Çalıştırma (proje klasöründe):

    py -3.12 -m unittest discover -s testler -v

Hatalı cümlelerdeki hataların bulunduğunu, doğru cümlelerde yanlış alarm çıkmadığını ve PDF okumanın
doğru çalıştığını kontrol eder. TDK'ye bağlanmaz.
"""

import sys
import tempfile
import unittest
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymupdf  # noqa: E402

from denetim import Denetleyici  # noqa: E402
from denetim.pdf import pdf_paragraflari  # noqa: E402
from denetim.karsilastirma import karsilastir  # noqa: E402
from denetim.rapor import Bulgu, bulgulari_birlestir  # noqa: E402
from denetim.terim import terimleri_isaretle  # noqa: E402

D = None


def setUpModule():
    global D
    D = Denetleyici()                    # sözlükler bir kez yüklenir


def denetle(metin, tdk=None):
    return D.paragraf_denetle(1, 1, metin, tdk)


# (hatalı cümle, bulgunun içinde geçmesi gereken ifade)
HATALI = [
    ("Öğrenciler kitablarını okulda okudu.", "kitablarını"),
    ("Bu konu çok guzel anlatılmış.", "guzel"),
    ("Öğretmen dersde konuyu anlattı.", "dersde"),
    ("Çocuklar bahçede oynuyorlardı ve eğleniyolardı.", "eğleniyolardı"),
    ("Sınıfta öğrencilr sessizce oturdu.", "öğrencilr"),
    ("Yarın okula gelecekmisin diye sordu.", "gelecekmisin"),
    ("Bu cümle doğrumu acaba?", "doğrumu"),
    ("Herkez sınava hazırlandı.", "Herkez"),
    ("Sonra Öğrencilr sınıfa girdi.", "Öğrencilr"),
    ("BÖLÜM ÖZETİ VE YANLIZLIK", "YANLIZLIK"),
    ("KONU ANLATIMII", "ANLATIMII"),
    ("ahmet okula gitti.", "ahmet"),
    ("Dün mehmet bize geldi.", "mehmet"),
    ("Biz ankarada yaşıyoruz.", "ankarada"),
    ("Biz Ankarada yaşıyoruz.", "Ankarada"),
    ("Ali Türkiyede doğdu.", "Türkiyede"),
    ("Öğrenciler okul'da ders çalıştı.", "okul'da"),
    ("Savaş 1923te bitti.", "1923te"),
    ("Ders bitti.Sonra eve döndük.", ".S"),
    ("Kalem,silgi ve defter aldı.", ",s"),
    ("Kalem ,silgi aldı.", " ,"),
    ("Kalem, silgi, ve defter aldı.", ", ve"),
    ("Ders bitti..", ".."),
    ("Ders bitti....", "...."),
    ("Ne zaman geldin??", "??"),
    ("Bu konuyu anladın mı.", "mı."),
    ("Öğrenciler dün akşam kütüphanede uzun süre ders çalıştılar", "çalıştılar"),
    ("Öğrenciler ödevlerini yazdılar Bu konu çok önemlidir.", "yazdılar"),
    ("Kitap (yeni baskı önemli bir eserdir.", "("),
    ("Kitap( yeni baskı) önemli.", "( "),
    ("Kitap(yeni baskı) önemli.", "p("),
    ("Öğretmen \"Hoş geldiniz dedi.", '"'),
    ("Bu bu cümlede hata var.", "Bu bu"),
    ("Çocuk okula okula gitti.", "okula okula"),
    ("Bu konuda salak kişiler konuştu.", "salak"),
    ("Öğrenciler kanka gibi konuşmamalı.", "kanka"),
]

DOGRU = """Dünya'nın Güneş çevresindeki dönüşü bir yıl sürer. Ay ise Dünya'nın çevresinde döner.
Atatürk, 19 Mayıs 1919'da Samsun'a çıktı. Türkiye Cumhuriyeti 1923'te kuruldu.
Newton'un hareket yasaları fizik dersinde anlatılır. Isaac Newton bu yasaları yazmıştır.
Ahmet, Ayşe ve Mehmet okula birlikte gittiler. Öğretmenleri Deniz Hanım onları karşıladı.
Sonuç olarak 3,5 kg elma ve 2 km yol hesaplanır... Saat 10:30'da ders başlar.
Kitaba www.ornekkitap.com adresinden ulaşılabilir. Bilgi için ornek@ornekmail.com yazınız.
Yazar şöyle diyor: "Okumak insanı geliştirir." Bu cümle kitabın başındadır.
Aşağıdaki sorulardan hangisi doğrudur? Cevabınızı kısaca açıklayınız!
Ders Kitaplarında İçerik Denetimi
BÖLÜM 1: CANLILAR VE HAYAT
UNESCO ve NATO kısaltmaları büyük harfle yazılır. TDK'nin sözlüğünde pek çok kelime vardır.
Ankaralı öğrenciler Türkçe dersinde İngilizce kelimelerin yazımını öğrendi. Türkler Anadolu'ya geldi.
Prof. Dr. Ayşe Kaya bu konuda vb. pek çok örnek verdi. Karadeniz Bölgesi'nde yağış fazladır.
H2O suyun formülüdür. CO2 ise karbondioksittir. Bu bir x değişkenidir.
Geldi mi gelmedi mi belli değil, yine de bekledik. Sen de gel, ben de gelirim.
Bol bol pratik yap, yavaş yavaş ilerle ve koşa koşa gel. "Geldin mi?" diye sordu.
Milli Eğitim Bakanlığı kitapları ücretsiz dağıtmaktadır. Fransız İhtilali 1789'da oldu.
XIX. yüzyılda Osmanlıların ve Selçukluların tarihi incelendi. Bu, hükümet kararıdır.
Dr. Gülbike YILDIRIM ve Prof.Dr. Mutlu YILMAZ kitabı hazırladı. Kur'an ve şer'i hükümler anlatıldı.
Bu fonksiyon negatif olmayan bir sayı atar. Bir iple sallanabilirsiniz. Ama bu konu önemlidir.
Zekâ, yegâne ve şikâyet kelimeleri şapkalı yazılabilir. Konu  : Trafik kuralları
Fazladan  boşluklar hata sayılmaz . Kitap ( 2017 ) yılında basıldı.
Bir kaç kişi geldi ve hiç bir sorun çıkmadı. lhlamur ağacı çok güzel kokar.
Ren, Elbe (Ebi) ve Weser (Viza) nehirleri buradan geçer. Kiel (Kiıl) Kanalı ticaret için önemlidir.
Gelibolu, Edirne, Filibe, Serez, Ferye ve Üsküp alındı. Kuşar şehrinin yakınında Isık halkı yaşardı.
Mekteb-i Tıbbiyye-i Şahane öğrencileri Kitâb-ı Bahriyye eserini okudu. Kovid-19 salgını yaşandı.
Yazarlar: Ali BAYANDUR, Ali HEMDE
5.3. STRATEJIK VE KRITIK MADENLER
Fizikte Mehmet Refi’i ve minyatürde Levnî tanınmış isimlerdir.""".split("\n")


class SahteTDK:
    """TDK'nin argo etiketlerini taklit eder (testte internete bağlanılmaz)."""

    def __init__(self, argo):
        self.argo = set(argo)

    def sozluk(self, kelime):
        return {"var": True, "argo": kelime in self.argo, "argo_anlam": "argo anlam", "ilk_anlam": ""}

    def yazim_onerisi(self, kelime):
        return []


class HataBulma(unittest.TestCase):
    def test_hatali_cumleler(self):
        for metin, beklenen in HATALI:
            with self.subTest(metin=metin):
                bulgular = denetle(metin)
                self.assertTrue(any(beklenen.strip() in b.kelime or (beklenen in b.baglam and b.kriter == "NOKTALAMA")
                                    for b in bulgular), f"Bulunamadı: {beklenen!r} -> {[b.kelime for b in bulgular]}")

    def test_dogru_cumlelerde_yanlis_alarm_yok(self):
        for metin in DOGRU:
            with self.subTest(metin=metin):
                self.assertEqual([(b.kelime, b.aciklama) for b in denetle(metin)], [])

    def test_argo_tdk_etiketi(self):
        self.assertTrue(any(b.kriter == "ARGO" for b in denetle("Bu salak öğrenciler konuştu.", SahteTDK({"salak"}))))
        # "atar" TDK'de argo etiketli ama atmak fiilinin çekimi olarak da okunabilir: argo sayılmaz
        self.assertFalse(any(b.kriter == "ARGO" for b in denetle("Fonksiyon bir sayı atar.", SahteTDK({"atar"}))))
        self.assertFalse(any(b.kriter == "ARGO" for b in denetle("Bir iple oynadık.", SahteTDK({"iplemek"}))))


class PdfOkuma(unittest.TestCase):
    def test_tireleme_ve_liste(self):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "deneme.pdf"
            belge = pymupdf.open()
            sayfa = belge.new_page()
            sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
            y = 60
            for satir in ["Öğrenciler kita-", "plarını okudu ve çok sevindi.", "", "Kullanıcıdan veri almak",
                          "Veriyi işlemek"]:
                if satir:
                    sayfa.insert_text((50, y), satir, fontname="tr", fontsize=11)
                y += 15 if satir else 30
            belge.save(yol)
            belge.close()
            metinler = [D.bolunmus_kelimeleri_birlestir(p[2]) for p in pdf_paragraflari(str(yol))]
        self.assertIn("Öğrenciler kitaplarını okudu ve çok sevindi.", metinler)
        self.assertIn("Veriyi işlemek", metinler)


    def tekrarlar(self, *yazilar):
        """yazilar: (x, y, metin). PDF'e bu yerlere yazar, iki kez yazılmış sayılan kelimeleri verir."""
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "tekrar.pdf"
            belge = pymupdf.open()
            sayfa = belge.new_page()
            sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
            for x, y, metin in yazilar:
                sayfa.insert_text((x, y), metin, fontname="tr", fontsize=10)
            belge.save(yol)
            belge.close()
            bulgular = D.pdf_denetle(yol, tdk_kullan=False, kitap_turu="sayisal").bulgular
        self.assertFalse(any("\ue003" in b.kelime + b.oneri + b.baglam for b in bulgular))
        return [b.kelime for b in bulgular if "iki kez" in b.aciklama]

    def test_ayri_yerlerdeki_ayni_kelime_tekrar_sayilmaz(self):
        # Grafik etiketleri: "Karbonhidrat / içeren atıklar", "Protein içeren / atıklar", "Yağ içeren / atıklar"
        self.assertEqual(self.tekrarlar((182, 372, "Karbonhidrat"), (183, 382, "içeren atıklar"),
                                        (243, 372, "Protein içeren"), (252, 382, "atıklar"),
                                        (320, 372, "Yağ içeren"), (325, 382, "atıklar")), [])
        # Alt alta kavram listesi
        self.assertEqual(self.tekrarlar((50, 100, "standart oluşum entalpisi"), (50, 113, "tepkime"),
                                        (50, 126, "tepkime derecesi"), (50, 139, "tepkime hızı")), [])
        # Tablo hücreleri
        self.assertEqual(self.tekrarlar((50, 100, "yapılan"), (120, 100, "yapılan"), (190, 100, "yapılan")), [])

    def test_gercek_tekrar_pdfte_bulunur(self):
        self.assertEqual(self.tekrarlar((50, 100, "Sapçık başçığı taşır ve ve onun hareketliliğini sağlar.")), ["ve ve"])
        # Dolu satırın sonundaki kelime alt satırın başında yeniden yazılmış
        self.assertEqual(self.tekrarlar((50, 100, "Kitabı okuyan öğrenciler simülasyona kolayca ulaşmak"),
                                        (50, 113, "ulaşmak için karekodu telefonla okutur ve sonucu yazar.")),
                         ["ulaşmak ulaşmak"])
        # Dar sütunda bağlaç
        self.assertEqual(self.tekrarlar((50, 100, "bitkiler ve"), (50, 113, "ve hayvanlar"), (50, 126, "birlikte yaşar.")),
                         ["ve ve"])


class BolunmusKelime(unittest.TestCase):
    def test_tireyle_bolunen_kelime_birlesir(self):
        sonuc = D.metin_denetle("Öğrenciler kita-\nplarını okudu. Biz İzmir'\nde yaşıyoruz. Okuma-\nyazma öğrendik.", False)
        self.assertEqual([b.kelime for b in sonuc.bulgular], [])

    def test_sutunlardan_gelen_parcalar_ayri_kelime_kalir(self):
        self.assertEqual(D.bolunmus_kelimeleri_birlestir("eksiksiz konulkurallar başka"), "eksiksiz konul-kurallar başka")
        self.assertEqual(D.bolunmus_kelimeleri_birlestir("kitaplarını"), "kitaplarını")


class BasliksizSorular(unittest.TestCase):
    """Etkinliği atla açıkken başlığı olmayan soru ve yönergeler de denetlenmez; konu anlatımı ve hikâye denetlenir."""

    def ayikla(self, *metinler):
        from denetim.etkinlik import sorulari_ayikla
        return sorulari_ayikla(list(metinler))[0]

    def test_soru_yonerge_bosluk_ve_siklar_atlanir(self):
        for metin in ["Düşüncelerinizi arkadaşlarınızla paylaşınız.", "Görselleri inceleyelim ve boyayalım.",
                      "3. Aileniz sizin için neden önemlidir?", "Uzayı merak ettiği için ............... olmak istiyordu.",
                      "2. Çubuğu masanın üzerine koyunuz.", "(   ) Bir yıl 365 gündür.", "Marş'ın mesajı ne olabilir? Açıklayınız.",
                      "Etkileşimli içeriğe karekod üzerinden ulaşabilirsiniz.", "Araştırırken konu dışına çıkmayınız."]:
            self.assertEqual(self.ayikla(metin), [], metin)
        self.assertEqual(self.ayikla("Kuvvet, cismin hareketini değiştirir.", "4. Bir cisim masada durmaktadır.",
                                     "Buna göre hangisi doğrudur?", "A) Yalnız I", "B) Yalnız II", "C) I ve II"),
                         ["Kuvvet, cismin hareketini değiştirir."])

    def test_anlatim_ve_hikaye_denetlenir(self):
        for metin in ["Kristof Kolomb 1492 yılında yola çıktı.", "“Buyurunuz efendim, kitabı okuyunuz.” dedi yaşlı adam.",
                      "– Haydi çocuklar, parka gidelim ve kitap okuyalım.", "Ne yapacağını bilmiyordu. Nereye gidecekti?",
                      "(…) At ve koyun bu ekonominin iki temel unsuruydu.", "1. Dünya Savaşı 1914 yılında başladı.",
                      "a) Işığa Bağımlı Reaksiyonlar", "Zamanla bütün arkadaşlarınız sizden ayrılır, dedi ve sustu."]:
            self.assertEqual(self.ayikla(metin), [metin], metin)

    def test_anlatimin_sonundaki_yonerge_cikarilir(self):
        anlatim = "Türkler Anadolu’ya geldikten sonra burada pek çok şehir, yol, köprü, cami ve kervansaray yaptırmıştır."
        self.assertEqual(self.ayikla(anlatim + " Bunun nedeni ne olabilir? Tartışınız."), [anlatim])


class EtkinlikAtlama(unittest.TestCase):
    def test_etkinlik_bolumu_atlanir_okuma_metni_denetlenir(self):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "etkinlik.pdf"
            belge = pymupdf.open()
            sayfa = belge.new_page()
            sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
            for y, satir in [(60, "Okuma metninde guzel bir hata var."), (120, "1. ETKİNLİK"),
                             (150, "Aşağıdaki cümledeki yanlışı bulunuz: Herkez okula gitti.")]:
                sayfa.insert_text((50, y), satir, fontname="tr", fontsize=11)
            belge.save(yol)
            belge.close()
            atlanan = D.pdf_denetle(yol, tdk_kullan=False, etkinlik_atla=True)
            hepsi = D.pdf_denetle(yol, tdk_kullan=False, etkinlik_atla=False)
        self.assertEqual([b.kelime for b in atlanan.bulgular], ["guzel"])
        self.assertEqual(atlanan.etkinlik_sayfalari, [1])
        self.assertIn("Herkez", [b.kelime for b in hepsi.bulgular])


    def test_olcme_degerlendirme_ve_konuya_baslarken_basliklari(self):
        from denetim.pdf import calisma_basligi_mi
        for baslik in ["1. Tema Ölçme ve Değerlendirme Soruları", "Tema Ölçme ve Değerlendirme Soruları",
                       "Konuya Başlarken"]:
            self.assertTrue(calisma_basligi_mi(baslik, True), baslik)
        # İçindekiler satırı başlık sayılmaz
        self.assertFalse(calisma_basligi_mi("1. Tema Ölçme ve Değerlendirme Soruları.............84", True))

    def test_sonraki_sayfaya_tasan_etkinlik(self):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "tasan.pdf"
            belge = pymupdf.open()
            sayfalar = [
                [(60, "Hücre zarı canlıyı çevreden ayırır."), (120, "3. Etkinlik"), (150, "1. Malzemeleri hazırlayınız.")],
                [(40, "Organizasyon"), (60, "2. Gözlemlerinizi tabloya yazınız: guzel bir deney oldu."),
                 (200, "2.4. HÜCRE ZARI"), (230, "Zarda herkez için kanallar bulunur.")],
                [(60, "3. Sonraki konuda öğrencilr deney yapar ve bulunuz kelimesi geçer.")],
            ]
            for satirlar in sayfalar:
                sayfa = belge.new_page()
                sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
                for y, satir in satirlar:
                    sayfa.insert_text((50, y), satir, fontname="tr", fontsize=11)
            belge.save(yol)
            belge.close()
            sayisal = D.pdf_denetle(yol, tdk_kullan=False, kitap_turu="sayisal")
            sozel = D.pdf_denetle(yol, tdk_kullan=False, kitap_turu="sozel")
        kelimeler = [b.kelime.lower() for b in sayisal.bulgular]
        self.assertNotIn("guzel", kelimeler)               # 2. sayfa etkinliğin devamı: konu başlığına kadar atlanır
        self.assertIn("herkez", kelimeler)                 # yeni konu başlığından sonrası denetlenir
        self.assertIn("öğrencilr", kelimeler)              # yeni konudan sonraki sayfa etkinlik devamı sayılmaz
        self.assertEqual(sayisal.etkinlik_sayfalari, [1, 2])
        self.assertIn("guzel", [b.kelime.lower() for b in sozel.bulgular])   # sözel kitapta bu kural yok


class KitapTuru(unittest.TestCase):
    def test_sayisal_kitapta_formul_hata_sayilmaz(self):
        metin = "Buna göre x ,y ve z sayıları için f(x) = 2x + 3 olur."
        sozel = D.paragraf_denetle(1, 1, metin, None, sayisal=False)
        sayisal = D.paragraf_denetle(1, 1, metin, None, sayisal=True)
        self.assertTrue(any(b.kriter == "NOKTALAMA" for b in sozel))
        self.assertEqual([(b.kelime, b.aciklama) for b in sayisal], [])

    def test_sayisal_kitapta_ornek_ve_alistirma_atlanir(self):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "matematik.pdf"
            belge = pymupdf.open()
            sayfa = belge.new_page()
            sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
            for y, satir in [(60, "Konu anlatımında guzel bir hata var."), (120, "1. ÖRNEK"),
                             (150, "Herkez bu soruyu çözebilir.")]:
                sayfa.insert_text((50, y), satir, fontname="tr", fontsize=11)
            belge.save(yol)
            belge.close()
            sayisal = D.pdf_denetle(yol, tdk_kullan=False, kitap_turu="sayisal")
            sozel = D.pdf_denetle(yol, tdk_kullan=False, kitap_turu="sozel")
        self.assertEqual([b.kelime for b in sayisal.bulgular], ["guzel"])
        self.assertIn("Herkez", [b.kelime for b in sozel.bulgular])
        self.assertEqual(sayisal.kitap_turu, "sayisal")


class Degerlendirme(unittest.TestCase):
    def test_hata_orani_ve_seviye(self):
        from denetim import Sonuc, degerlendir
        temiz = degerlendir(Sonuc("a", kelime_sayisi=2000, sayfa_sayisi=4))
        self.assertEqual((temiz["puan"], temiz["seviye"], temiz["binde"]), (100, "temiz", 0.0))
        bulgu = [Bulgu(1, 1, "YAZIM", "guzel", "a", "güzel", "", adet=3), Bulgu(2, 1, "NOKTALAMA", "..", "a", ".", "")]
        d = degerlendir(Sonuc("a", bulgular=bulgu, kelime_sayisi=2000, sayfa_sayisi=4))
        self.assertEqual((d["hata"], d["binde"], d["seviye"], d["puan"]), (4, 2.0, "iyi", 80))
        argo = degerlendir(Sonuc("a", bulgular=[Bulgu(1, 1, "ARGO", "salak", "a", "b", "")], kelime_sayisi=10000))
        self.assertEqual(argo["seviye"], "orta")       # argo varsa en fazla "Orta"


class YeniOzellikler(unittest.TestCase):
    def test_bu_hata_degil_listeye_ekler_ve_geri_alir(self):
        import shutil
        with tempfile.TemporaryDirectory() as klasor:
            veri = Path(klasor) / "veri"
            shutil.copytree(Path(__file__).resolve().parent.parent / "veri", veri)
            (veri / "gecmis.json").unlink(missing_ok=True)
            d = Denetleyici(veri)
            metin = "Bu kitapta guzel resimler var."
            self.assertIn("guzel", [b.kelime for b in d.paragraf_denetle(1, 1, metin)])
            self.assertEqual(d.izinli_ekle("guzel"), "guzel")
            self.assertEqual([b.kelime for b in d.paragraf_denetle(1, 1, metin)], [])
            d.izinli_sil("guzel")
            self.assertIn("guzel", [b.kelime for b in d.paragraf_denetle(1, 1, metin)])
            # Sık yapılan yanlışlar listesindeki ve küçük harfli özel isim kuralına giren kelimeler de susturulur
            for cumle, kelime in [("Herkez okula gitti.", "Herkez"), ("Dün mehmet bize geldi.", "mehmet")]:
                d.izinli_ekle(kelime)
                self.assertEqual([b.kelime for b in d.paragraf_denetle(1, 1, cumle)], [])

    def test_sayfa_araligi_ve_pdf_rapor(self):
        from denetim.rapor import pdf_yaz
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "kitap.pdf"
            belge = pymupdf.open()
            for satir in ["Birinci sayfada guzel bir hata var.", "İkinci sayfada herkez okula gitti.",
                          "Üçüncü sayfada yanlız bir çocuk vardı."]:
                sayfa = belge.new_page()
                sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
                sayfa.insert_text((50, 60), satir, fontname="tr", fontsize=11)
            belge.save(yol)
            belge.close()
            sonuc = D.pdf_denetle(yol, tdk_kullan=False, aralik=(2, 3))
            self.assertEqual(sorted(b.sayfa for b in sonuc.bulgular), [2, 3])
            rapor = Path(klasor) / "rapor.pdf"
            pdf_yaz(sonuc, rapor, "01.01.2026")
            with pymupdf.open(rapor) as r:
                yazi = r[0].get_text().replace(chr(160), " ")
            self.assertIn("DENETİM RAPORU", yazi)
            self.assertIn("herkez", yazi)

    def test_iki_kez_yazilan_kelime_yazim_hatasidir(self):
        self.assertEqual([(b.kelime, b.kriter) for b in denetle("Kalem ve ve silgi aldım.")], [("ve ve", "YAZIM")])

    def test_ikileme_ve_kelime_tekrari(self):
        for metin in ["Bol bol kitap oku, yavaş yavaş ilerle.", "Koşa koşa geldi, durup durup sarıldı."]:
            self.assertEqual([b.kelime for b in denetle(metin)], [])
        self.assertIn("geliştirir geliştirir", [b.kelime for b in denetle("Okumak insanı geliştirir geliştirir.")])
        for metin in ["Kestane ağacında Cossus cossus larvaları yaşar.", "Nehirler çağıl çağıl akıyordu."]:
            self.assertFalse(any("iki kez" in b.aciklama for b in denetle(metin)), metin)

    def test_harf_yeri_karisan_kelimeye_dogru_oneri(self):
        bulgu = [b for b in denetle("A = Keşistir(f, x) olur.") if b.kelime == "Keşistir"][0]
        self.assertTrue(bulgu.oneri.startswith("Kesiştir"))

    def test_virgulden_onceki_bosluk_onerisi(self):
        bulgu = [b for b in denetle("Öğretmenimiz ,dersi anlattı.") if b.kriter == "NOKTALAMA"][0]
        self.assertEqual(bulgu.oneri, "Doğrusu: «Öğretmenimiz, dersi»")


class Birlestirme(unittest.TestCase):
    def test_ayni_kelime_tek_bulgu(self):
        b = [Bulgu(s, 1, "YAZIM", "guzel", "a", "güzel", "") for s in (3, 3, 7)]
        sonuc = bulgulari_birlestir(b)
        self.assertEqual(len(sonuc), 1)
        self.assertEqual((sonuc[0].adet, sonuc[0].sayfalar), (3, "3, 7"))


class GercekKitapHatalari(unittest.TestCase):
    """Gerçek ders kitaplarında çıkan yanlış alarmlar bir daha çıkmasın; gerçek hatalar yine bulunsun."""

    def pdf(self, *sayfalar, tur="sayisal"):
        """sayfalar: her biri [(x, y, metin, punto)] listesi."""
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "kitap.pdf"
            belge = pymupdf.open()
            for yazilar in sayfalar:
                sayfa = belge.new_page()
                sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
                for x, y, metin, punto in yazilar:
                    sayfa.insert_text((x, y), metin, fontname="tr", fontsize=punto)
            belge.save(yol)
            belge.close()
            return D.pdf_denetle(yol, tdk_kullan=False, kitap_turu=tur)

    def test_calisma_basliklari(self):
        from denetim.pdf import calisma_basligi_mi, konu_basligi_mi
        for baslik in ["1. Alıştırma", "ALIŞTIRMALAR", "1. ÜNİTE ÖLÇME VE DEĞERLENDİRME SORULARI", "2.11. KONTROL NOKTASI",
                       "1. Performans Görevi", "Çalışma Yaprağı", "1.1. UYGULAMA NOKTASI", "Cevap", "Etkinlik-4",
                       "17-34. açık uçlu soruları cevaplayınız."]:
            self.assertTrue(calisma_basligi_mi(baslik, True), baslik)
        for metin in ["Örnek olarak su verilebilir.", "Uygulama alanları çok geniştir.", "Değerlendirme yapmak önemlidir."]:
            self.assertFalse(calisma_basligi_mi(metin, True), metin)
        self.assertTrue(konu_basligi_mi("1.2.4. GENETİK MÜHENDİSLİĞİ", True))
        self.assertFalse(konu_basligi_mi("1.2. ETKİNLİK", True))

    def test_unite_sonu_sorulari_sayfalarca_atlanir(self):
        soru = [(50, 90, "31. Cisimlerin guzel boyutları verilmiştir.", 11), (50, 110, "A) Yalnız I", 11),
                (50, 130, "B) Yalnız II", 11), (50, 150, "C) I ve II", 11)]
        sonuc = self.pdf([(50, 90, "2. ÜNİTE ÖLÇME VE DEĞERLENDİRME SORULARI", 14), (50, 130, "1. Soruyu guzel yanıtlayınız.", 11)],
                         soru, [(50, 90, "Yeni konuda bitkilerin guzel çiçekleri anlatılmaktadır.", 11)])
        self.assertEqual([b.sayfa for b in sonuc.bulgular if b.kelime == "guzel"], [3])
        self.assertEqual(sonuc.etkinlik_sayfalari, [1, 2])

    def test_yeni_konu_basligindan_sonra_denetim_surer(self):
        sonuc = self.pdf([(50, 90, "SIRA SİZDE", 11), (50, 110, "Soruyu guzel yanıtlayınız.", 11),
                          (50, 200, "1.2.4. HÜCRE ZARI", 12), (50, 230, "Hücre zarı onemli bir yapıdır.", 11)], tur="sozel")
        self.assertEqual([b.kelime for b in sonuc.bulgular], ["onemli"])

    def test_yan_yana_sutunlar_karismaz(self):
        sol = ["Siyaseti denetlemek ve kont-", "rol altında tutmak amacıyla ku-", "rumlar kuruldu ve çalışmaya baş-", "ladı."]
        sag = ["Çatışmalar bir süre daha sürdü", "ve ülkede yeni bir anayasa hazır", "olunca seçimler yapıldı, meclis", "yeniden açıldı."]
        yazilar = [(50, 90 + 13 * i, s, 10) for i, s in enumerate(sol)] + [(204, 90 + 13 * i, s, 10) for i, s in enumerate(sag)]
        self.assertEqual([b.kelime for b in self.pdf(yazilar, tur="sozel").bulgular], [])

    def test_alt_simge_ve_suslu_bas_harf(self):
        sonuc = self.pdf([(50, 90, "Kuvvet F", 11), (94.5, 92, "net", 6), (110, 90, "ile gösterilir.", 11),
                          (50, 235, "G", 52), (91, 200, "alileo cisimlerin düşmesini inceledi.", 11)])
        self.assertEqual([b.kelime for b in sonuc.bulgular], [])

    def test_terimler_ve_yabanci_sozler_hata_sayilmaz(self):
        for metin in ["Bileşen cos ve sin ile bulunur.", "Bu kodonların sayısı azdır.", "Cisim elektroskopa yaklaştırılır.",
                      "Buna rail gun teknolojisi denir.", "Buna direct current adı verilir.", "Küresel konumlama sistemi [global positioning system (globıl pozişıning sisstem)] kullanılır.",
                      "Baumgartner'ın atlayışı izlendi, Zühal'in kitabı okundu.", "Suyun pH'ı ölçülür.", "1948’de de profesör oldu.",
                      "General Allenby [Alenbi] orduyu yönetti."]:
            self.assertEqual([b.kelime for b in denetle(metin)], [], metin)

    def test_gercek_hatalar_hala_bulunur(self):
        for metin, kelime in [("Tavuk, balık veya fasuleyenin içeriği incelendi.", "fasuleyenin"),
                              ("Yanal tomucuklarının gelişimi durur.", "tomucuklarının"), ("Bu gorev onemli bir iştir.", "onemli"),
                              ("Ankara'de yaşıyoruz.", "Ankara'de"), ("Sen de de gel.", "de de"), ("Bu gun okula gittik.", "gun"), ("Bakterilerin sayısı konsntrasyonda artar.", "konsntrasyonda")]:
            self.assertIn(kelime, [b.kelime for b in denetle(metin)], metin)


    def test_her_sinif_kitabinda_cikan_yanlis_alarmlar(self):
        for metin in ["Sınıfın mevcudu 25 kişidir.", "Tabloda 40 nohutu dörderli gruplayalım.", "Bu konu Nebe suresinde anlatılır.",
                      "Dolapta pekmez, yala yala bitmez.", "Ayşecik, cik cik cik diye öttü.", "Mekke ve Medine’de (Harameyn) de de gelişme oldu.",
                      "Bu fetihte Gürcü ve Abaza kuvvetleri yer aldı.", "Her ne kadar sürc-i lisân ettikse özür dileriz.",
                      "Öğrenci sayısı:........................", "Boşlukları (....) doldurun.", "Erol, şirkette ikinci müdür. Eşi öğretmendir.",
                      "Bu akım 20. yy.ın başlarında doğdu.", "Tam dönecekti, bekledi bekledi de kimse gelmedi."]:
            self.assertEqual([b.kelime for b in denetle(metin)], [], metin)
        for metin, kelime in [("Öğrenciler dersde sınıfda konuyu işledi.", "dersde"), ("Çalışma kitapı masada duruyor.", "kitapı"),
                              ("Aileler yaşamlarını sürdüyordu.", "sürdüyordu"), ("Bu şekilleri inceleyek tabloyu doldurun.", "inceleyek")]:
            self.assertIn(kelime, [b.kelime for b in denetle(metin)], metin)

    def test_edebiyat_kitabi_soru_bolumleri_atlanir(self):
        s1 = [(50, 30, "2. ÜNİTE", 12), (50, 80, "Hazırlık", 9), (50, 95, "1. Göç kavramı guzel midir? Niçin?", 9),
              (50, 200, "RİCAT", 13), (50, 220, "Duvarların üstü pürüzlenmiş, bahçe onemli ölçüde bozulmuştu.", 9),
              (50, 235, "Bir yanlarından gür otlar fışkırmış ve duvarın üstünü örtmüştü.", 9),
              (50, 400, "Metni Anlama ve Çözümleme", 12), (50, 420, "1. Metnin guzel yanlarını yazınız.", 9)]
        s2 = [(50, 30, "HİKÂYE", 12), (50, 80, "2. Okuduğunuz metnin guzel konusunu belirleyiniz.", 9),
              (50, 100, "3. Yazarın guzel anlatımını örneklerle açıklayınız.", 9),
              (50, 300, "Yazarın Biyografisi", 12), (50, 320, "Yazar uzun yıllar onemli eserler verdi ve ödüller aldı.", 9)]
        s3 = [(50, 80, "Fark Edelim", 11), (50, 100, "Mektupla ilgili guzel bir metin.", 10),
              (50, 300, "Metni Okuyalım", 11), (50, 320, "Adam yavaşça kapıyı açtı ve onemli bir haber verdi.", 10)]
        sonuc = self.pdf(s1, s2, s3, tur="sozel")
        self.assertEqual([(b.kelime, b.sayfalar) for b in sonuc.bulgular], [("onemli", "1, 2, 3")])

    def test_cerceveli_etkinligin_yalniz_ici_atlanir(self):
        from denetim.pdf import sayfa_bloklari
        belge = pymupdf.open()
        sayfa = belge.new_page()
        sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
        sayfa.draw_rect(pymupdf.Rect(45, 100, 500, 200))
        for y, metin in [(80, "Kader inancı insana güven verir."), (118, "YORUMLAYALIM"), (140, "Bu sözü yorumlayınız."),
                         (260, "İnsan iradesiyle seçim yapabilir.")]:
            sayfa.insert_text((60, y), metin, fontname="tr", fontsize=11)
        bloklar, atlandi, _ = sayfa_bloklari(sayfa, etkinlik_atla=True)
        self.assertEqual([b.strip() for b in bloklar], ["Kader inancı insana güven verir.", "İnsan iradesiyle seçim yapabilir."])
        self.assertTrue(atlandi)

    def test_numarali_konu_basligi_etkinligin_devami_sayilmaz(self):
        s1 = [(50, 90, "Sıra Sizde", 11), (50, 110, "Aşağıdaki soruları cevaplayınız.", 11), (50, 130, "1. Ders guzel midir?", 11)]
        s2 = [(50, 90, "3. Bir Peygamber Tanıyorum", 11), (50, 110, "Hz. Yusuf hakkında neler biliyorsunuz?", 11),
              (50, 140, "Onun hayatı onemli ibretlerle doludur.", 11)]
        self.assertEqual([b.kelime for b in self.pdf(s1, s2, tur="sozel").bulgular], ["onemli"])

    def test_harita_adlari_ayrilir(self):
        adlar = ["Otrar", "Mirbat", "Suğdak", "KEŞİŞKENT", "Kustar", "Lahur", "Kelat", "Acmir", "Marip"]
        sonuc = self.pdf([(50 + 170 * (i % 3), 90 + 60 * (i // 3), ad, 9) for i, ad in enumerate(adlar)]
                         + [(50, 400, "Haritada onemli ticaret yolları gösterilmiştir.", 11)], tur="sozel")
        self.assertEqual([b.kelime for b in sonuc.bulgular], ["onemli"])

    def test_sema_etiketindeki_yanlis_bulunur(self):
        adlar = ["Filament", "Başcık", "Yumurtalık", "Taç yaprak", "Çanak yaprak", "Çiçek tablası", "Tepecik", "Sap", "Kök"]
        sonuc = self.pdf([(50 + 170 * (i % 3), 90 + 60 * (i // 3), ad, 9) for i, ad in enumerate(adlar)])
        self.assertEqual([b.kelime for b in sonuc.bulgular], ["Başcık"])

    def test_eski_metin_sayfasi(self):
        eski = [(50, 90, "Ona unutduğum bir şey varsa bana yazmasını ve kitabı geri vermesini söyledim.", 11),
                (50, 160, "Sonra bahçeden çıkıp uzaklara gitdi ve bir daha evimize hiç dönmedi.", 11),
                (50, 230, "Yaşlı adam bize kılgıl diye seslendi ve kapıyı yavaşça kapattı.", 11),
                (50, 300, "Çocuk yavuk deseng sözünü duyunca çok sevindi ve hemen annesine koştu.", 11)]
        yanlis = [(50, 90, "Bu sayfada öğrencilr konuyu işledi ve soruları yanıtladı.", 11),
                  (50, 160, "Sonra öğretmnle birlikte bahçeye çıktılar, ağaçların altında oturdular.", 11),
                  (50, 230, "Akşam olunca bütün çocuklr evlerine döndü ve kitaplarını okudu.", 11)]
        sonuc = self.pdf(eski, yanlis, tur="sozel")
        self.assertEqual({b.sayfa for b in sonuc.bulgular}, {2})             # eski söz ayrılır, gerçek yanlışlar kalır
        self.assertEqual(len(sonuc.bulgular), 3)
        self.assertIn("kılgıl", sonuc.terimler)

    def test_yanlisi_bulduran_etkinlik_atlanir(self):
        sonuc = self.pdf([(50, 90, "Aşağıdaki paragrafta yazım yanlışları yapılmıştır.", 11), (50, 120, "Bu gorev onemli bir iştir.", 11)])
        self.assertEqual([b.kelime for b in sonuc.bulgular], [])

    def test_harfi_eksik_yazi_tipi_ve_ortulen_yazi(self):
        from denetim.pdf import harfi_eksik_kelimeler, ortulenleri_at
        tipler = {"Suslu": [100, 0, {"kaynagı"}], "Normal": [900, 40, {"onemli"}], "Kisa": [10, 0, {"yapmıs"}]}
        self.assertEqual(harfi_eksik_kelimeler(tipler), {"kaynagı"})
        satirlar = [((0, 0, 100, 12, "Look, complete, anwd say."), 0), ((0, 0, 100, 12, "Look, complete, and say."), 0),
                    ((0, 30, 100, 42, "Kontur yazı"), 0), ((0, 30, 100, 42, "Kontur yazı"), 0)]
        ortulenleri_at(satirlar)
        self.assertEqual([s[0][4] for s in satirlar], ["Look, complete, and say.", "Kontur yazı", "Kontur yazı"])


class TerimIsaretleme(unittest.TestCase):
    """Bilimsel ad ya da terim olabilecek yazım bulguları hata sayılmaz, ayrıca listelenir."""

    def test_italik_ve_sik_gecen_kelimeler(self):
        b = {k: Bulgu(1, 1, "YAZIM", k, "a", "x", k, adet) for k, adet in
             [("pürin", 1), ("tigrisin", 1), ("karbohidrat", 2), ("karbohidratlar", 2), ("gecirgen", 1)]}
        nokta = Bulgu(1, 1, "NOKTALAMA", "pürin pürin", "a", "x", "")
        terimleri_isaretle(list(b.values()) + [nokta], vurgulu={"pürin", "tigris"})
        self.assertIn("italik", b["pürin"].terim)
        self.assertIn("italik", b["tigrisin"].terim)         # italik yazılmış kelimenin ekli hâli
        self.assertIn("4 kez", b["karbohidratlar"].terim)    # aynı kökten bulgular birlikte sayılır
        self.assertEqual(b["gecirgen"].terim, "")            # bir kez geçen gerçek yazım hatası işaretlenmez
        self.assertEqual(nokta.terim, "")

    def test_pdfte_italik_yazilan_bilimsel_ad(self):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "terim.pdf"
            belge = pymupdf.open()
            sayfa = belge.new_page()
            sayfa.insert_font(fontname="tr", fontfile="C:/Windows/Fonts/arial.ttf")
            sayfa.insert_font(fontname="it", fontfile="C:/Windows/Fonts/ariali.ttf")
            sayfa.insert_text((50, 60), "Meyve yarasasının adı", fontname="tr", fontsize=11)
            sayfa.insert_text((50, 75), "medyus", fontname="it", fontsize=11)
            sayfa.insert_text((50, 90), "olarak yazılır. Su gecirgen zardan geçer.", fontname="tr", fontsize=11)
            belge.save(yol)
            belge.close()
            sonuc = D.pdf_denetle(yol, tdk_kullan=False, kitap_turu="sayisal")
        bulgular = {b.kelime: b for b in sonuc.bulgular}
        self.assertNotIn("medyus", bulgular)                 # terim: hata sayılmaz, ayrı listede gösterilir
        self.assertEqual(sonuc.terimler["medyus"], 1)
        self.assertEqual(bulgular["gecirgen"].terim, "")


class BaskiKarsilastirma(unittest.TestCase):
    @staticmethod
    def bulgu(kriter, kelime, sayfa):
        return {"kriter": kriter, "kelime": kelime, "sayfa": sayfa, "sayfalar": str(sayfa), "adet": 1,
                "oneri": "x", "aciklama": "a", "baglam": kelime}

    def test_duzeltilen_devam_eden_ve_yeni_cikan(self):
        eski = [self.bulgu("YAZIM", "herkez", 12), self.bulgu("YAZIM", "guzel", 3), self.bulgu("NOKTALAMA", "gitti gitti", 5)]
        # Yeni baskıda sayfalar kaymış: "Herkez" 14. sayfada, büyük harfle; "guzel" düzeltilmiş; "yanlız" yeni çıkmış
        yeni = [self.bulgu("YAZIM", "Herkez", 14), self.bulgu("NOKTALAMA", "gitti gitti", 6), self.bulgu("YAZIM", "yanlız", 9)]
        s = karsilastir(eski, yeni)
        self.assertEqual([b["kelime"] for b in s["duzeltilen"]], ["guzel"])
        self.assertEqual([b["kelime"] for b in s["yeni_cikan"]], ["yanlız"])
        devam = {b["kelime"]: (b["eski_sayfalar"], b["sayfalar"]) for b in s["devam"]}
        self.assertEqual(devam, {"Herkez": ("12", "14"), "gitti gitti": ("5", "6")})
        self.assertEqual(s["duzeltme_orani"], 33)

    def test_ayni_kelime_farkli_turde_ayri_sayilir(self):
        s = karsilastir([self.bulgu("ARGO", "lan", 1)], [self.bulgu("YAZIM", "lan", 1)])
        self.assertEqual((s["sayilar"]["duzeltilen"], s["sayilar"]["yeni_cikan"]), (1, 1))

    def test_hatasiz_eski_baski(self):
        self.assertIsNone(karsilastir([], [self.bulgu("YAZIM", "guzel", 1)])["duzeltme_orani"])


if __name__ == "__main__":
    unittest.main()
