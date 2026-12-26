"""
İngilizce denetimin testleri. Çalıştırma (proje klasöründe):

    py -3.12 -m unittest discover -s testler -v
"""

import sys
import tempfile
import unittest
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
KLASOR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KLASOR))

import pymupdf  # noqa: E402

from denetim import Denetleyici  # noqa: E402

DOGRU_METIN = """Hello! My name is Mehmet and I'm from Eskişehir, Turkey. I've got two brothers. Mr. Brown is a teacher at a university in London.

What a beautiful day! When I was a child, I didn't like maths. My favourite colour is grey. She's an honest person. It takes an hour and a half.

Alice: What's up, Kübra? – Nothing much. We're eating baklava, börek and kebab. The children's toys are well-known, e.g. dolls, cars, etc. and they cost $5,000.

She travelled to the city centre, visited two theatres and organised a party for her neighbours. I think that that was a great idea.

a) an apple b) a uniform c) a European country. Do you like tea or coffee? That is what it is. Wow!

UNIT 3 FRIENDSHIP Let's watch a DVD on TV at 7 o'clock p.m. on Saturday. How to make a cake? Mix the flour, sugar and eggs."""


class IngilizceTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Denetleyici()

    def bul(self, metin):
        return self.d.metin_denetle(metin, kitap_turu="ingilizce")

    def bulundu(self, metin, kriter, kelime, oneri):
        """Metinde yalnızca bu hata bulunmalı ve doğrusu öneriler arasında olmalı."""
        with self.subTest(metin):
            b = self.bul(metin).bulgular
            self.assertEqual([(x.kriter, x.kelime) for x in b], [(kriter, kelime)])
            self.assertIn(oneri, b[0].oneri)

    def test_dogru_metinde_yanlis_alarm_yok(self):
        s = self.bul(DOGRU_METIN)
        self.assertEqual([(b.kelime, b.oneri) for b in s.bulgular], [])
        self.assertEqual(s.tdk_durum, "ingilizce")
        self.assertGreater(s.kelime_sayisi, 100)

    def test_yazim_hatalari(self):
        for metin, kelime, oneri in [
            ("I have a good freind at school.", "freind", "friend"),
            ("The museem is closed today.", "museem", "museum"),
            ("My sister bought a new umbrela.", "umbrela", "umbrella"),
            ("They dont like cold weather.", "dont", "don't"),
            ("We have a test on monday.", "monday", "Monday"),
            ("My father speaks english at work.", "english", "English"),
        ]:
            self.bulundu(metin, "YAZIM", kelime, oneri)

    def test_buyuk_i_ve_belirtecler(self):
        self.bulundu("My brother and i play football.", "YAZIM", "i", "I")
        self.bulundu("There is a apple on the table.", "YAZIM", "a apple", "an apple")
        self.bulundu("This is an useful book.", "YAZIM", "an useful", "a useful")
        self.bulundu("He is tall. she is short.", "YAZIM", "she", "She")

    def test_noktalama(self):
        for metin, kelime, oneri in [
            ("We went to the park.We played there.", "park.We", "park. We"),
            ("I like apples ,and she likes pears.", "apples ,and", "apples, and"),
            ("It was a great day!! We were happy.", "day!! We", "day! We"),
            ("Where is your book.", "book.", "book?"),
            ("We went to the the park.", "the the", "the"),
        ]:
            self.bulundu(metin, "NOKTALAMA", kelime, oneri)

    def test_argo(self):
        self.assertEqual([b.kriter for b in self.bul("This is a stupid idea.").bulgular], ["ARGO"])

    def test_turkce_paragraf_atlanir(self):
        turkce = "Aşağıdaki metni dikkatlice okuyunuz ve soruları cevaplayınız."
        s = self.bul(turkce + "\n\nThis is a very short text. It is easy to read.")
        self.assertEqual(s.bulgular, [])
        self.assertEqual(s.tdk_durum, "ingilizce_kismen")
        self.assertEqual(self.bul(turkce).tdk_durum, "ingilizce_degil")       # yanlış tür seçilmiş: uyarı verilir

    def test_pdf_ve_hata_bulma_alistirmasi(self):
        """Öğrencinin düzeltmesi için bilerek yanlış yazılan cümleler atlanır."""
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "book.pdf"
            with pymupdf.open() as belge:
                belge.new_page().insert_text((50, 60), "We visited the museem last week.")
                sayfa = belge.new_page()
                sayfa.insert_text((50, 60), "Find and correct the mistakes in the sentences.")
                sayfa.insert_text((50, 160), "She go to scool every day.")
                belge.save(yol)
            atlayan = self.d.pdf_denetle(yol, kitap_turu="ingilizce")
            hepsi = self.d.pdf_denetle(yol, kitap_turu="ingilizce", etkinlik_atla=False)
        self.assertEqual([(b.kelime, b.sayfa) for b in atlayan.bulgular], [("museem", 1)])
        self.assertEqual(atlayan.etkinlik_sayfalari, [2])
        self.assertIn("scool", [b.kelime for b in hepsi.bulgular])

    def test_turkce_denetim_degismedi(self):
        """İngilizce denetimden sonra Türkçe denetim aynı sonucu verir."""
        metin = "Bu kitapta guzel resimler var."
        once = self.d.metin_denetle(metin, tdk_kullan=False).bulgular
        self.bul("I have a good freind at school.")
        self.assertEqual(self.d.metin_denetle(metin, tdk_kullan=False).bulgular, once)
        self.assertEqual([b.kelime for b in once], ["guzel"])


if __name__ == "__main__":
    unittest.main()
