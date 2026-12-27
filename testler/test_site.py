"""
Sitenin otomatik testleri. Çalıştırma (proje klasöründe):

    py -3.12 -m unittest discover -s testler -v

Siteyi tarayıcı açmadan dener: metin ve PDF gönderir, sonucu ve raporları kontrol eder.
Geçici bir veri klasörü kullanır; gerçek geçmişe ve kelime listelerine dokunmaz, TDK'ye bağlanmaz.
"""

import io
import re
import shutil
import sys
import tempfile
import time
import unittest
import warnings
from pathlib import Path
from unittest import mock

warnings.filterwarnings("ignore")
KLASOR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KLASOR))

import pymupdf  # noqa: E402

import app as site  # noqa: E402

HATALI_METIN = "Bu kitapta guzel resimler var."


def ornek_pdf(*sayfalar) -> bytes:
    with pymupdf.open() as belge:
        for yazi in sayfalar:
            belge.new_page().insert_text((50, 60), yazi, fontsize=11)
        return belge.tobytes()


class SiteTesti(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.veri = Path(gecici.name) / "veri"
        shutil.copytree(KLASOR / "veri", self.veri, ignore=shutil.ignore_patterns("gecmis.json", "tdk_onbellek*.json"))
        for nesne, ad, deger in [(site, "GECMIS", self.veri / "gecmis.json"),
                                 (site.DENETLEYICI, "veri_klasoru", self.veri)]:
            yama = mock.patch.object(nesne, ad, deger)
            yama.start()
            self.addCleanup(yama.stop)
        self.istemci = site.app.test_client()

    def bekle(self, cevap) -> dict:
        """Denetim bitene kadar bekler; işin son durumunu döndürür."""
        self.assertEqual(cevap.status_code, 200, cevap.get_data(as_text=True))
        self.is_id = cevap.get_json()["is_id"]
        son = time.monotonic() + 60
        while time.monotonic() < son:
            durum = self.istemci.get(f"/durum/{self.is_id}").get_json()
            if durum["durum"] in ("bitti", "hata"):
                return durum
            time.sleep(0.05)
        self.fail("Denetim 60 saniyede bitmedi.")

    def metin_gonder(self, metin=HATALI_METIN, **ek):
        return self.istemci.post("/denetle/metin", json={"metin": metin, "tur": "sozel", **ek})

    def pdf_gonder(self, icerik: bytes, ad="kitap.pdf", **ek):
        return self.istemci.post("/denetle/pdf", data={"pdf": (io.BytesIO(icerik), ad), "tur": "sozel", **ek})

    def reddedildi(self, cevap, mesaj):
        self.assertEqual(cevap.status_code, 400)
        self.assertIn(mesaj, cevap.get_json()["hata"])

    def test_ana_sayfa_acilir(self):
        with self.istemci.get("/") as cevap:
            self.assertEqual(cevap.status_code, 200)
            self.assertIn("<html", cevap.get_data(as_text=True))

    def test_metin_denetlenir(self):
        durum = self.bekle(self.metin_gonder())
        self.assertEqual(durum["durum"], "bitti")
        self.assertEqual([b["kelime"] for b in durum["sonuc"]["bulgular"]], ["guzel"])

    def test_bos_metin_ve_secilmeyen_tur_uyari_verir(self):
        self.reddedildi(self.metin_gonder("   "), "metin yazın")
        self.reddedildi(self.metin_gonder(tur=""), "kitap türünü seçin")

    def test_pdf_denetlenir_ve_sayfasi_gosterilir(self):
        durum = self.bekle(self.pdf_gonder(ornek_pdf("Bu kitapta resimler var.", HATALI_METIN)))
        self.assertEqual(durum["durum"], "bitti")
        self.assertEqual([(b["kelime"], b["sayfa"]) for b in durum["sonuc"]["bulgular"]], [("guzel", 2)])
        sayfa = self.istemci.get(f"/sayfa/{self.is_id}/2?k=guzel")
        self.assertEqual(sayfa.mimetype, "image/png")
        self.assertEqual(sayfa.headers["X-Isaretlenen"], "1")

    def test_pdf_olmayan_dosya_reddedilir(self):
        self.reddedildi(self.pdf_gonder(b"merhaba", "odev.docx"), "Yalnızca PDF")
        self.reddedildi(self.pdf_gonder(b"merhaba", "odev.pdf"), "geçerli bir PDF")

    def test_bozuk_pdf_anlasilir_hata_verir(self):
        durum = self.bekle(self.pdf_gonder(b"%PDF-1.7 bozuk dosya"))
        self.assertEqual(durum["durum"], "hata")
        self.assertIn("PDF", durum["hata"])
        self.assertNotIn("beklenmeyen", durum["hata"])

    def test_yanlis_sayfa_araligi_uyari_verir(self):
        pdf = ornek_pdf(HATALI_METIN)
        self.reddedildi(self.pdf_gonder(pdf, ilk="5", son="2"), "Sayfa aralığı geçersiz")
        self.reddedildi(self.pdf_gonder(pdf, ilk="iki"), "yalnızca sayı")
        durum = self.bekle(self.pdf_gonder(pdf, ilk="9"))
        self.assertIn("9. sayfadan başlanamaz", durum["hata"])

    def test_raporlar_iner(self):
        self.bekle(self.metin_gonder())
        for tur, bas in [("csv", b""), ("html", b"<!"), ("pdf", b"%PDF-")]:
            with self.subTest(tur), self.istemci.get(f"/indir/{self.is_id}/{tur}") as cevap:
                self.assertEqual(cevap.status_code, 200)
                self.assertTrue(cevap.data.startswith(bas))
                if tur != "pdf":
                    self.assertIn("guzel", cevap.data.decode("utf-8-sig"))
        self.assertEqual(self.istemci.get(f"/indir/{'0' * 32}/pdf").status_code, 404)

    def test_gecmise_eklenir_ve_temizlenir(self):
        self.assertEqual(self.istemci.get("/gecmis").get_json(), [])
        self.bekle(self.metin_gonder())
        kayitlar = self.istemci.get("/gecmis").get_json()
        self.assertEqual([k["bulgu"] for k in kayitlar], [1])
        self.istemci.post("/gecmis/temizle")
        self.assertEqual(self.istemci.get("/gecmis").get_json(), [])

    def test_tdk_yoksa_denetim_yine_biter(self):
        with mock.patch("requests.Session.get", side_effect=site_baglanti_hatasi) as istek:
            durum = self.bekle(self.metin_gonder(tdk=True))
        self.assertTrue(istek.called)
        self.assertEqual(durum["durum"], "bitti")
        self.assertEqual(durum["sonuc"]["tdk_durum"], "ulasilamadi")
        self.assertIn("guzel", [b["kelime"] for b in durum["sonuc"]["bulgular"]])

    def test_ingilizce_denetlenir_ve_izin_ayri_tutulur(self):
        metin = "We visited the museem last week."
        turkce_liste = (self.veri / "izinli_kelimeler.txt").read_bytes()
        sonuc = self.bekle(self.metin_gonder(metin, tur="ingilizce"))["sonuc"]
        self.assertEqual((sonuc["dil"], [b["kelime"] for b in sonuc["bulgular"]]), ("en", ["museem"]))
        with self.istemci.get(f"/indir/{self.is_id}/html") as cevap:
            self.assertIn("İngilizce ders", cevap.get_data(as_text=True))
        self.istemci.post("/izin", json={"kelime": "museem", "dil": "en"})
        self.assertEqual(self.bekle(self.metin_gonder(metin, tur="ingilizce"))["sonuc"]["bulgular"], [])
        self.istemci.post("/izin/sil", json={"kelime": "museem", "dil": "en"})
        self.assertEqual(len(self.bekle(self.metin_gonder(metin, tur="ingilizce"))["sonuc"]["bulgular"]), 1)
        self.assertEqual((self.veri / "izinli_kelimeler.txt").read_bytes(), turkce_liste)

    def kelimeler(self, durum) -> list:
        self.assertEqual(durum["durum"], "bitti", durum.get("hata"))
        return [b["kelime"] for b in durum["sonuc"]["bulgular"]]

    def test_turkce_izin_ve_geri_alma(self):
        self.assertEqual(self.istemci.post("/izin", json={"kelime": "guzel"}).get_json(), {"kelime": "guzel"})
        self.assertEqual(self.kelimeler(self.bekle(self.metin_gonder())), [])
        self.istemci.post("/izin/sil", json={"kelime": "guzel"})
        self.assertEqual(self.kelimeler(self.bekle(self.metin_gonder())), ["guzel"])
        for dil in ("tr", "en"):
            self.reddedildi(self.istemci.post("/izin", json={"kelime": "12 !", "dil": dil}), "eklenemez")

    def test_secilen_sayfa_araligi_denetlenir(self):
        pdf = ornek_pdf("Bu kitapta guzel resimler var.", "Bu kitapta resimler var.", "Herkez okula gitti.")
        self.assertEqual(self.kelimeler(self.bekle(self.pdf_gonder(pdf, ilk="2", son="3"))), ["Herkez"])
        self.assertEqual(self.kelimeler(self.bekle(self.pdf_gonder(pdf, son="1"))), ["guzel"])
        self.assertEqual(len(self.kelimeler(self.bekle(self.pdf_gonder(pdf)))), 2)

    def test_basliksiz_sorular_dugmeye_uyar(self):
        """"Etkinlik ve çalışmaları atla" açıkken başlığı olmayan sorular da denetlenmez, kapalıyken denetlenir."""
        with pymupdf.open() as belge:
            sayfa = belge.new_page()
            for y, yazi in [(60, "Bu kitapta değişik resimler var."), (160, "3. Bu metinde guzel bir olay var mı?"),
                            (260, "Metindeki guzel olaylar defterinize yazınız.")]:
                sayfa.insert_textbox(pymupdf.Rect(50, y, 500, y + 60), yazi, fontname="tr", fontsize=12,
                                     fontfile="C:/Windows/Fonts/arial.ttf")
            pdf = belge.tobytes()
        self.assertEqual(self.kelimeler(self.bekle(self.pdf_gonder(pdf, etkinlik="1"))), [])
        self.assertIn("guzel", self.kelimeler(self.bekle(self.pdf_gonder(pdf, etkinlik="0"))))

    def test_etkinlik_secenegi(self):
        with pymupdf.open() as belge:
            sayfa = belge.new_page()
            for y, yazi in [(60, "Bu kitapta resimler var."), (160, "Etkinlik"), (260, HATALI_METIN)]:
                sayfa.insert_text((50, y), yazi, fontsize=11)
            pdf = belge.tobytes()
        self.assertEqual(self.kelimeler(self.bekle(self.pdf_gonder(pdf, etkinlik="1"))), [])
        self.assertEqual(self.kelimeler(self.bekle(self.pdf_gonder(pdf, etkinlik="0"))), ["guzel"])

    def test_taranan_ve_tum_kelimeler(self):
        """Etkinlik atlanınca taranan kelime azalır, kitaptaki tüm kelimeler aynı kalır."""
        with pymupdf.open() as belge:
            sayfa = belge.new_page()
            for y, yazi in [(60, "Bu kitapta resimler var."), (160, "Etkinlik"), (260, HATALI_METIN)]:
                sayfa.insert_text((50, y), yazi, fontsize=11)
            pdf = belge.tobytes()
        def sayilar(durum):
            d = durum["sonuc"]["degerlendirme"]
            return d["kelime"], d["toplam_kelime"]
        tum = 4 + 1 + len(HATALI_METIN.split())
        self.assertEqual(sayilar(self.bekle(self.pdf_gonder(pdf, etkinlik="1"))), (4, tum))
        self.assertEqual(sayilar(self.bekle(self.pdf_gonder(pdf, etkinlik="0"))), (tum, tum))
        kelime = len(HATALI_METIN.split())
        self.assertEqual(sayilar(self.bekle(self.metin_gonder())), (kelime, kelime))
        # "Bu hata değil" denince puan yeniden hesaplanır, tüm kelimelerin sayısı kaybolmaz
        d = self.istemci.post("/degerlendir", json={"kelime": 80, "toplam_kelime": 100, "sayfa": 1, "bulgular": []}).get_json()
        self.assertEqual((d["kelime"], d["toplam_kelime"]), (80, 100))

    def test_iki_baski_karsilastirilir(self):
        self.bekle(self.pdf_gonder(ornek_pdf("Bu kitapta guzel resimler var.", "Herkez okula gitti."), "eski.pdf"))
        eski = self.is_id
        self.bekle(self.pdf_gonder(ornek_pdf("Bu kitapta güzel resimler var.", "Herkez okula gitti."), "yeni.pdf"))
        k = self.istemci.post("/karsilastir", json={"eski": eski, "yeni": self.is_id}).get_json()
        self.assertEqual([b["kelime"] for b in k["duzeltilen"]], ["guzel"])
        self.assertEqual([b["kelime"] for b in k["devam"]], ["Herkez"])
        self.assertEqual(k["yeni_cikan"], [])
        self.reddedildi(self.istemci.post("/karsilastir", json={"eski": eski, "yeni": eski}), "kendisiyle")
        self.assertEqual(self.istemci.post("/karsilastir", json={"eski": "yok", "yeni": eski}).status_code, 404)

    def test_puan_sitede_yazan_kurala_uyar(self):
        """Sitede yazan açıklama: 100'den başlar, 1000 kelimedeki her hata 10, her argo ayrıca 10 puan düşürür."""
        def puan(*bulgular):
            return self.istemci.post("/degerlendir", json={"kelime": 1000, "sayfa": 1, "bulgular": [
                {"kriter": k, "adet": n} for k, n in bulgular]}).get_json()["puan"]
        self.assertEqual([puan(), puan(("YAZIM", 2)), puan(("ARGO", 1)), puan(("YAZIM", 99))], [100, 80, 80, 0])
        self.reddedildi(self.istemci.post("/degerlendir", json={"bulgular": [{"kriter": "X", "adet": 1}]}), "Geçersiz")

    def test_pdf_ve_sayfa_adresleri(self):
        self.bekle(self.pdf_gonder(ornek_pdf(HATALI_METIN)))
        with self.istemci.get(f"/pdf/{self.is_id}") as cevap:
            self.assertEqual((cevap.status_code, cevap.mimetype), (200, "application/pdf"))
        for adres in (f"/sayfa/{self.is_id}/9", f"/sayfa/{'0' * 32}/1", f"/pdf/{'0' * 32}", f"/durum/{'0' * 32}"):
            with self.subTest(adres):
                cevap = self.istemci.get(adres)
                self.assertEqual(cevap.status_code, 404)
                self.assertTrue(cevap.get_json()["hata"])

    def test_metindeki_html_raporda_calismaz(self):
        self.bekle(self.metin_gonder("Bu kitapta <script>alert(1)</script> guzel resimler var."))
        with self.istemci.get(f"/indir/{self.is_id}/html") as cevap:
            self.assertNotIn("<script>alert", cevap.get_data(as_text=True))

    def test_metni_olmayan_pdf_uyari_verir(self):
        self.assertIn("okunabilir metin yok", self.bekle(self.pdf_gonder(ornek_pdf("")))["hata"])


class SayfaTesti(unittest.TestCase):
    """Sayfadaki her düğmenin adı ve açıklaması var mı, betiğin kullandığı her parça sayfada duruyor mu?"""

    @classmethod
    def setUpClass(cls):
        with site.app.test_client().get("/") as cevap:
            cls.sayfa = cevap.get_data(as_text=True)
        cls.betik = (KLASOR / "static" / "uygulama.js").read_text(encoding="utf-8")

    def test_betigin_aradigi_parcalar_sayfada_var(self):
        idler = re.findall(r'\bid="([^"]+)"', self.sayfa)
        self.assertEqual(sorted(i for i in set(idler) if idler.count(i) > 1), [])
        aranan = set(re.findall(r'\$\("#([\w-]+)"\)', self.betik))
        self.assertGreater(len(aranan), 60)
        self.assertEqual(sorted(aranan - set(idler)), [])

    def test_her_dugmenin_adi_var(self):
        for ozellik, ic in re.findall(r"<button\b([^>]*)>(.*?)</button>", self.sayfa, re.S):
            ad = re.sub(r"<[^>]+>", "", ic).strip()
            self.assertTrue(len(ad) > 1 or "aria-label=" in ozellik, ozellik)

    def test_yardim_butun_secenekleri_anlatir(self):
        yardim = self.sayfa.split('id="yardim"')[1]
        for ad in ["PDF yükle", "Metin yapıştır", "Örnek hatalı metni yükle", "TDK sözlüğünü kullan",
                   "Etkinlik ve çalışmaları atla", "Sayfa aralığı", "Taranan / tüm kelimeler", "Kalite puanı", "Bu hata değil", "Düzelttim",
                   "Terim olabilir", "PDF rapor", "HTML rapor", "Excel (CSV)", "Başka baskıyla karşılaştır", "Yeni denetim"]:
            with self.subTest(ad):
                self.assertIn(ad, yardim)
                self.assertIn(ad, self.sayfa.split('id="yardim"')[0] + self.betik)      # sitede gerçekten bu adla duruyor


def site_baglanti_hatasi(*_, **__):
    import requests
    raise requests.ConnectionError("internet yok")


if __name__ == "__main__":
    unittest.main()
