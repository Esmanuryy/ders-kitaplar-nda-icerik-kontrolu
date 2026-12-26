"""
Sitenin otomatik testleri. Çalıştırma (proje klasöründe):

    py -3.12 -m unittest discover -s testler -v

Siteyi tarayıcı açmadan dener: metin ve PDF gönderir, sonucu ve raporları kontrol eder.
Geçici bir veri klasörü kullanır; gerçek geçmişe ve kelime listelerine dokunmaz, TDK'ye bağlanmaz.
"""

import io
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


def site_baglanti_hatasi(*_, **__):
    import requests
    raise requests.ConnectionError("internet yok")


if __name__ == "__main__":
    unittest.main()
