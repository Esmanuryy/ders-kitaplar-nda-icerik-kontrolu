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

    def test_kitaplarda_cikan_yanlis_alarmlar(self):
        for metin in ["The Japanese idea of “ikigai” means a reason to live.", "We join in eco projects at school.",
                      "People eat natto, a traditional breakfast in Japan."]:
            with self.subTest(metin):
                self.assertEqual([b.kelime for b in self.bul(metin).bulgular], [])
        sonuc = self.d.denetle([(1, 1, "They f inish school and check the t imetable every day."),
                                (2, 1, "She has got the the best comprehesion skills.")], "kitap", kitap_turu="ingilizce")
        self.assertEqual(sorted(b.kelime for b in sonuc.bulgular), ["comprehesion", "the the"])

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
        self.bulundu("We went to the the park.", "YAZIM", "the the", "the")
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

    def pdf(self, *sayfalar, **secenek):
        """Her sayfa için (y, metin) satırlarından bir PDF yapıp denetler."""
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "book.pdf"
            with pymupdf.open() as belge:
                for satirlar in sayfalar:
                    sayfa = belge.new_page()
                    for y, metin in satirlar:
                        sayfa.insert_text((40, y), metin, fontsize=9)
                belge.save(yol)
            return self.d.pdf_denetle(yol, kitap_turu="ingilizce", **secenek)

    def test_pdf_etkinlikler_atlanir(self):
        """Yönerge, kelime kutusu, boşluk doldurma ve şıklar atlanır; aradaki okuma parçası denetlenir."""
        sayfa = [(40, "5. Use the following jobs to label the pictures. There is an extra job."),
                 (52, "wind enrgy technician virtual reality designer"),
                 (100, "6. Listen again and fill in the blanks."),
                 (130, "1. Jason is keen on wrking with ................................ ."),
                 (160, "A) how to make a good carrer choice"),
                 (200, "7. Read the text and answer the questions."),
                 (240, "Wendy grew up in a small town near the sea. After high school, she decided to study law at"),
                 (252, "university. She met many freinds there and they started a small company together."),
                 (300, "1. Where did Wendy grow up in her chidhood?")]
        s = self.pdf(sayfa)
        self.assertEqual([b.kelime for b in s.bulgular], ["freinds"])
        self.assertEqual(s.etkinlik_sayfalari, [1])
        self.assertGreater(s.atlanan_kelime, 40)
        hepsi = {b.kelime for b in self.pdf(sayfa, etkinlik_atla=False).bulgular}
        self.assertLessEqual({"enrgy", "wrking", "carrer", "freinds", "chidhood"}, hepsi)

    def test_konu_anlatimi_atlanmaz(self):
        """Numaralı kural açıklaması ve emir cümlesi içeren düz yazı etkinlik sayılmaz."""
        s = self.pdf([(40, "1. We use the Past Simple to talk about finished actoins in the past."),
                      (90, "Put the eggs in a bowl and add some suger. Then bake the cake for an hour.")])
        self.assertEqual([b.kelime for b in s.bulgular], ["actoins", "suger"])
        self.assertEqual(s.etkinlik_sayfalari, [])

    def test_pdf_yanlis_alarm_yok(self):
        """Gerçek bir 11. sınıf kitabında çıkan yanlış alarmlar."""
        s = self.pdf([(40, "Many people wanted this job last year. employment advances decline"),
                      (80, "We use the verbs \u2018say\u2019and \u2018tell\u2019 in reported speech with many people."),
                      (120, "They sent their CVs to catherine@ jobmail.com and waited for an answer."),
                      (160, "People often say next week /nekswi:k/ when they are talking very fast.")], etkinlik_atla=False)
        self.assertEqual([b.kelime for b in s.bulgular], [])
        s = self.pdf([(40, "He is very tall. she is short and has got long hair.")])
        self.assertEqual([(b.kelime, b.oneri) for b in s.bulgular], [("she", "She")])

    def test_genis_sozluk(self):
        """Amerikan sözlüğünde olmayan anlamlı kelimeler ve birleşik kelimeler hata değildir; gerçek yanlışlar bulunur."""
        dogru = ("We learn about cybersecurity and cyberattacks. The rainforest is biodiverse, but overfishing and overhunting are "
                 "dangerous. The storyline is good. He ate an omelette and two mooncakes in a house with three storeys. "
                 "Hatchlings need the sea. They like falafel, miso soup and kung fu films.")
        self.assertEqual([b.kelime for b in self.pdf([(40 + 14 * i, c) for i, c in enumerate(dogru.split(". "))]).bulgular], [])
        yanlis = "enviroment goverment definately seperate tommorow becausethey sciense charcater".split()
        for k in yanlis:
            with self.subTest(k):
                self.assertEqual([b.kelime for b in self.pdf([(40, f"They were talking about the {k} at school.")]).bulgular], [k])

    def test_pdf_ozel_adlar(self):
        """Tamamı büyük harfli adlar, kitap adı ve yabancı yer adları hata sayılmaz; büyük harfli yazım yanlışı bulunur."""
        s = self.pdf([(40, "WAYMARK"), (90, "Dr. Kamile IPEKEL"), (140, "Torres del Paine National Park is very beautiful."),
                      (190, "Geronticus eremita is a special bird that lives in Birecik."), (240, "THE ENVIROMENT AND US")])
        self.assertEqual([b.kelime for b in s.bulgular], ["ENVIROMENT"])

    def test_pdf_harfli_maddeler(self):
        """Noktasız harfle başlayan etkinlikler (a  Listen...) atlanır; Exercise a / Exercise i harfleri hata değildir."""
        s = self.pdf([(40, "a \tListen to the audio and circle the wrods."), (90, "h \tWrite a blog page about natural disastrs."),
                      (140, "one hapy family")])
        self.assertEqual((s.bulgular, s.etkinlik_sayfalari), ([], [1]))
        s = self.pdf([(40, "Listen to the audio in Exercise a again and use Exercise a and the list."),
                      (90, "Write a similar paragraph in Exercise i about your country.")], etkinlik_atla=False)
        self.assertEqual([b.kelime for b in s.bulgular], [])

    def test_pdf_uzak_sayfalar_birlesmez(self):
        """Küçük harfle başlayan satır, başka bir sayfadaki yarım satıra eklenmez; hata doğru sayfada gösterilir."""
        s = self.pdf([(40, "Future jobs")], [(40, "Our town")], [(40, "talk about the freinds in our town and the places near the school.")])
        self.assertEqual([(b.kelime, b.sayfa) for b in s.bulgular], [("freinds", 3)])

    def test_turkce_denetim_degismedi(self):
        """İngilizce denetimden sonra Türkçe denetim aynı sonucu verir."""
        metin = "Bu kitapta guzel resimler var."
        once = self.d.metin_denetle(metin, tdk_kullan=False).bulgular
        self.bul("I have a good freind at school.")
        self.assertEqual(self.d.metin_denetle(metin, tdk_kullan=False).bulgular, once)
        self.assertEqual([b.kelime for b in once], ["guzel"])


if __name__ == "__main__":
    unittest.main()
