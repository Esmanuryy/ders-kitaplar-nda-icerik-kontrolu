"""
İngilizce ders kitaplarının denetimi. Kitap türü "ingilizce" seçilince Türkçe kuralların yerine bu dosya çalışır;
Türkçe denetimin hiçbir parçasını değiştirmez.

Sözlük: iki Hunspell sözlüğü birlikte kullanılır: spylls paketiyle gelen Amerikan (en_US) ve LibreOffice'in İngiltere
(sozluk/en_GB) sözlüğü. Kelime birinde varsa doğrudur; Amerikan ve İngiliz yazımlarının ikisi de doğru sayılır.
Kelime listeleri: veri/argo_listesi_en.txt, yaygin_yanlislar_en.txt, ek_kelimeler_en.txt, izinli_kelimeler_en.txt

Türkçe denetimdeki ilke burada da geçerlidir: program emin olmadığı yeri hata saymaz. Dil bilgisi (zamanlar, özne-yüklem
uyumu) denetlenmez.
"""

import itertools
import re
import threading
from collections import Counter
from functools import lru_cache
from pathlib import Path

import spylls
from spylls.hunspell import Dictionary

from .metin import (BIRIMLER, HARFLER, KELIME_RE, KOD_RE, ROMA_RAKAMI_RE, UZATMA_RE, adresleri_ort, baglam_al,
                    cumle_basi_mi, kelime_parcasi, tr_kucuk)
from .noktalama import dogrusu, cevre, harf_harf_yazilmis
from .pdf import BOLUNME, MATEMATIK, SUSLU, isareti_sil, kelime_say
from .rapor import Bulgu

SOZLUK_YOLU = Path(spylls.__file__).parent / "hunspell" / "data" / "en" / "en_US"
INGILTERE_YOLU = Path(__file__).resolve().parent.parent / "sozluk" / "en_GB"   # LibreOffice'in İngiltere sözlüğü
IZINLI_DOSYASI = "izinli_kelimeler_en.txt"
IZIN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?(?: [a-z]+)?")          # "wordwall", "a apple"
TURKCE_HARF_RE = re.compile(r"[çğıöşüÇĞİÖŞÜâîûÂÎÛ]")
# Kelimelerinin bu kadarı İngilizce sözlükte olmayan paragraf İngilizce değildir ya da PDF'ten bozuk çıkmıştır.
YABANCI_ORANI = 0.35

# --- İngiltere yazımları: (kalıp, Amerikan yazımı). Çevrilen kelime sözlükte varsa yazım doğrudur. ---
_OUR = ("col|fav|hon|lab|neighb|behavi|flav|hum|harb|rum|arm|vap|od|parl|rig|vig|sav|endeav|splend|tum|cand|clam|glam"
        "|ard|ferv|savi|val|ranc|demean")
INGILTERE = [(re.compile(k), y) for k, y in [
    (rf"({_OUR})our", r"\1or"),                                          # colour, favourite, neighbours
    (r"(?<=[a-z]{3})is(e|ed|es|er|ers|ing|ation|ations|able)$", r"iz\1"),  # organise, organisation
    (r"(?<=[a-z]{2})ys(e|ed|es|er|ing)$", r"yz\1"),                      # analyse
    (r"(cent|met|lit|theat|fib|calib|somb|spect|lust|meag|mit)re", r"\1er"),   # centre, kilometres
    (r"(catal|dial|anal|monol|prol|epil)ogue", r"\1og"),
    (r"(def|off|lic)ence", r"\1ense"), (r"practis", "practic"),
    (r"^grey", "gray"), (r"^(car|motor|bi)?tyre", "tire"), (r"^cheque", "check"), (r"^programme", "program"),
    (r"^plough", "plow"), (r"^pyjama", "pajama"), (r"^aeroplane", "airplane"), (r"^jewellery", "jewelry"),
    (r"^moustache", "mustache"), (r"^sceptic", "skeptic"), (r"^storey(s?)$", "story"), (r"^storeys$", "stories"), (r"^yoghurt", "yogurt"),
    (r"^(learn|spell|dream|burn|lean|spoil|smel|spil)t$", r"\1ed"), (r"^(en|ful)rol", r"\1roll"),
    (r"^(ful|skil|wil)ful", r"\1lful"), (r"^fulfil", "fulfill"), (r"^cosy", "cozy"), (r"^mould", "mold"),
    (r"^(encyclop|arch|medi|p|an|leuk)ae", r"\1e"), (r"manoeuvr", "maneuver"), (r"^aluminium", "aluminum"),
]]
ON_EKLER = ("cyber", "over", "under", "bio", "eco", "micro", "multi", "inter", "super", "techno", "anti", "non", "un", "geo",
            "tele", "ultra", "semi", "mega", "mini", "nano", "hydro", "electro", "photo")
# Birleşik kelimenin parçası olmayan kelimeler: "becausethey" iki kelimedir, arada boşluk unutulmuştur.
BIRLESMEZ = frozenset("""that this these those there their they them then than with from have been were will would could should
    must what when where which while because about before after your very much many some such also only just into onto""".split())
CIFT_L_RE = re.compile(r"^([a-z]*[^aeiou][aeiou]l)l(ed|ing|er|ers|ings|or|ors|ous)$")   # travelled -> travel

# --- a / an: yazıya göre değil, okunuşa göre seçilir ---
UNLU_AMA_A = re.compile(r"^(?:uni(?!n|m)|use|usu|uti|ut[eo]p|uk|ur[aieo]|ub|eu|ew|one(?:$|-|s)|once|ufo|oui)")
UNSUZ_AMA_AN = re.compile(r"^(?:hour|honest|honou?r|heir)")

EKLER_EN = frozenset("ll ve re s t d m".split())
HAFTA_AY = frozenset("""monday tuesday wednesday thursday friday saturday sunday january february april june july
    october november december september""".split())
# Noktadan sonra küçük harf gelebilen kısaltmalar
KISALTMALAR_EN = frozenset("etc vs mr mrs ms dr prof st no vol pp fig ex approx dept govt jr sr min max tel eg ie sb sth adj adv inc co ltd".split())
# Arka arkaya iki kez yazılması anlamlı olmayan kelimeler ("that that", "had had", "very very" doğru olabilir)
CUMLE_BASLATAN = frozenset("""he she it they we you this that these those there my his her our their the what where
    when why who how if but and so because however then""".split())       # PDF'te yalnızca bunlarla başlayan cümleye bakılır
TEKRAR_OLMAZ = frozenset("the a an and or but of to at for from with my your his their our its are was were this he she we they i".split())

KURALLAR_EN = [
    (re.compile(r"(?:(?<=[A-Za-z]{2})|(?<=[A-Za-z] )),(?=[A-Za-z])|(?<=[A-Za-z]);(?=[A-Za-z])"
                r"|(?<=[A-Za-z]{2})[!?](?=[A-Za-z])|(?<=[a-z]{2}):(?=[A-Za-z]{2})"),
     "İngilizcede virgül, noktalı virgül, iki nokta, soru ve ünlem işaretinden sonra bir boşluk bırakılır.",
     lambda s: s + " "),
    (re.compile(r"(?<=[a-z]{2})\.(?=[A-Z][a-z]*\b(?!\.))"),
     "Cümle sonundaki noktadan sonra bir boşluk bırakılır.",
     lambda s: ". "),
    (re.compile(r"(?<=[A-Za-z])\.\.(?![.…\s_]*[._…!?])"),
     "İki nokta yan yana kullanılmaz. Ya tek nokta ya da üç nokta (…) kullanılır.",
     lambda s: "."),
    (re.compile(r"(?<=[A-Za-z]),[,;:.](?!\.)|(?<=[A-Za-z])[;:][,;:.](?!\.)"),
     "İki noktalama işareti yan yana kullanılmış; biri fazladır.",
     lambda s: s[-1] if s[-1] == "." else s[0]),
    (re.compile(r"(?<=[A-Za-z])(?:!{2,}|\?{2,})"),
     "Ders kitabı dilinde ünlem ya da soru işareti tek kullanılır.",
     lambda s: s[0]),
]
# Soru cümlesi: "Where is he.", "Do you like it." Yalnızca kesin kalıplar aranır ("When I was a child." soru değildir).
SORU_RE = re.compile(
    r"(?:^|(?<=[.!?] ))(?:(?:What|Where|Why|Who|How|When) (?:is|are|was|were|do|does|did|can|will) (?:you|he|she|it|we|they|your|his|her|the)\b"
    r"|(?:Does|Did|Is|Are|Was|Were|Can|Could|Will|Would) (?:you|he|she|it|we|they)\b|Do (?:you|we|they)\b)[^.?!,;:…\"“”_]*\.(?=\s|$)")
SES_RE = re.compile(r"[əʊɪɔɑʃʒθðŋæʌɛɜ]")                             # okunuş harfleri
A_ARDINA_GELMEZ = frozenset("and or again in on is are as if at about above also after of".split())
MADDE_ADI_RE = re.compile(r"\b(?:exercises?|activit(?:y|ies)|parts?|sections?|steps?|questions?|options?|items?|groups?|pictures?"
                          r"|photos?|paragraphs?|texts?|tables?|units?|students?|and|or)\s$", re.I)
OKUNUS_RE = re.compile(r"/[^/\s][^/\n]{0,40}/")                      # okunuş: next week /nekswi:k/
FIIL_RE = re.compile(r"\b(?:is|are|was|were|am|has|have|had|do|does|did|can|could|will|would|should|must|went|goes|likes?|wants?)\b")
# Bilerek yanlış yazılmış alıştırmaların yönergesi. Bu yönergeden sonra sayfanın kalanı atlanır.
YANLIS_BUL_RE = re.compile(
    r"\b(?:find|correct|spot|underline|circle|fix|edit)\b[^.?!]{0,40}\b(?:mistakes?|errors?)\b"
    r"|\bcorrect the (?:\w+ )?(?:sentences?|words?|spellings?)\b|\b(?:unscramble|jumbled|scrambled)\b"
    r"|\b(?:put|add|write)\b[^.?!]{0,30}\b(?:punctuation|capital letters?)\b|\bput the (?:letters|words)\b[^.?!]{0,30}\border\b", re.I)


# --- PDF'te etkinlikler ---------------------------------------------------------------------------------------
# İngilizce kitapta etkinlik, başlıkla değil numaralı bir yönergeyle başlar: "5. Listen and fill in the blanks."
_EMIR = (r"(?:listen|read|write|match|complete|fill|choose|circle|tick|underline|label|put|look|work|answer|ask|discuss|talk"
         r"|find|number|order|rewrite|watch|study|learn|make|use|act|role-?play|practi[sc]e|repeat|guess|scan|skim|say|tell|draw"
         r"|describe|prepare|decide|check|compare|categorize|classify|imagine|think|point|colou?r|cut|play|sing|search|share"
         r"|translate|correct|replace|fix|spot|unscramble|cross|join|report|express|pay|take|identify|determine|interview"
         r"|evaluate|summari[sz]e|define|create|design|do|go over|get|place|sort|rank|state|explain|give|change|combine|turn|present|retell|examine|consider|assess|introduce|paraphrase|highlight|note|record|collect|pick|exchange|analy[sz]e"
         r"|predict|reflect|brainstorm|mark|connect|revise|review|refer|rate|justify|exemplify)")
YONERGE_BASI_RE = re.compile(rf"(?:^|(?<=[.!?:)] ))(?:(?:now|then|first|next|finally|also),? )?{_EMIR}\b", re.I)
# Yönergenin etkinlikten söz ettiğini gösteren kelimeler. "Put the eggs in a bowl." yönerge sayılmaz.
CALISMA_SOZU_RE = re.compile(
    r"\b(?:in pairs|in groups|pair ?work|group ?work|partners?|class|classmates?|activit(?:y|ies)|exercises?|sentences?|questions?"
    r"|words?|phrases?|expressions?|blanks?|gaps?|box|boxes|columns?|table|chart|list|pictures?|photos?|text|texts|passage"
    r"|paragraphs?|essays?|dialogues?|conversations?|audio|video|recording|correct (?:answers?|options?|alternatives?|forms?|order"
    r"|column|verbs?)|below|above|following|again|aloud|repeat|instructions|project|idioms?|definitions?|headings?|captions?"
    r"|statements|peers?|notebooks?|in your own words|digital stor(?:y|ies)|rubrics?|checklists?|cards?|charts?|options?|qr code|true or false|examples?|poster|quote|highlighted|letters|e-?mail|story|poem|song)\b|^listen\b", re.I)
ODEV_RE = re.compile(r"(?:add|end|start|keep|greet|invite|rehearse|move|form|upload|include|hand in|fold|sit|remember)\b", re.I)
NUMARA_RE = re.compile(r"^(?:\d{1,2}|[A-Za-z])(?:\s?[.)]|\s*\t)\s*")             # "5.", "a)", bazı kitaplarda yalnızca "a"
# Bir paragrafın içinde ya da sonunda başlayan yönerge: "...by the river." A. Circle the correct verb form.
IC_YONERGE_RE = re.compile(rf"(?<=[.!?”\"’)A-Za-z…\d]) (?=(?:(?:\d{{1,2}}|[A-Z])\.\s*|[a-z]\s*\t\s*){_EMIR}\b)", re.I)
BOSLUK_RE = re.compile(r"\.{5,}|…{2,}|_{3,}|(?:[-–] ){2,}[-–]")                # doldurulacak yer
BOSLUK_NO_RE = re.compile(r"\(\d{1,2}\)|\s\d{1,2} \((?:to |not )?[a-z]")          # boşluk numarası: "is epic science (3) and"
YENI_BOLUM_RE = re.compile(r"^(?:THEME|UNIT|CHAPTER|MODULE|LESSON)\s*\d+\b|^(?:LANGUAGE STRUCTURES|GRAMMAR (?:REFERENCE|FOCUS|NOTES?))\b", re.I)
OZ_DEGERLENDIRME_RE = re.compile(r"^self[- ](?:evaluation|assessment)|^with (?:lots of|a little|no) help\b", re.I)
EN_AZ_OKUMA = 20                 # etkinliğin içindeki bu kadar kelimelik düz yazı okuma parçasıdır, denetlenir


def yonerge_mi(metin: str) -> bool:
    """"5. Use the following jobs to label the pictures." gibi, öğrenciye ne yapacağını söyleyen paragraf mı?"""
    govde = NUMARA_RE.sub("", duz(metin)).strip()
    cumleler = re.split(r"(?<=[.!?:)]) ", govde)
    bas = " ".join(cumleler[:4 if NUMARA_RE.match(metin) else 1])
    if re.match(rf"[a-z]\s*\t\s*{_EMIR}\b", duz(metin), re.I):          # "h   Write a blog page about disasters."
        return True
    return bool(YONERGE_BASI_RE.search(bas) and CALISMA_SOZU_RE.search(bas))


def soru_ya_da_sik_mi(metin: str) -> bool:
    """"3. What did she buy?" ya da "b) every term" gibi numaralı soru ve şık mı?"""
    return bool(NUMARA_RE.match(metin) and metin.rstrip().endswith("?") or re.match(r"[a-e]\)\s*\S", metin) and len(metin.split()) <= 25)


def okuma_parcasi_mi(metin: str) -> bool:
    """Etkinliğin içinde kalan metin düz yazı mı? Boşluklu, seçenekli ve soru listesi olan metinler alıştırmadır."""
    kelime = len(KELIME_RE.findall(metin))
    cumle = len(re.findall(r"[a-z\d)”\"’]{2}[.!?](?=\s|$|[”\"’])", metin))
    if (kelime < EN_AZ_OKUMA or not cumle or kelime / cumle > 45 or BOSLUK_RE.search(metin) or BOSLUK_NO_RE.search(metin)
            or len(re.findall(r"\w\s?/\s?[a-z]", metin)) >= 2 or re.match(r"[a-z\d•✦♦]", NUMARA_RE.sub("", metin))):
        return False
    if NUMARA_RE.match(metin) and (kelime < 2 * EN_AZ_OKUMA or cumle < 3):    # "A  Located in South America..." okuma parçasıdır
        return False
    emir = sum(1 for c in re.split(r"(?<=[.!?:)]) ", metin) if YONERGE_BASI_RE.match(c) or ODEV_RE.match(c))
    return metin.count("?") * 2 <= cumle and emir * 2 < cumle


def yonergeden_sonrasi(metin: str) -> str:
    """Okuma parçası yönergeye yapışık okunmuşsa ("Read the news and answer. A boat was found...") parçayı ayırır."""
    cumleler = re.split(r"(?<=[.!?:)]) ", metin)
    son = max((i for i, c in enumerate(cumleler) if c.endswith(("?", ":")) or YONERGE_BASI_RE.match(NUMARA_RE.sub("", c))
               or NUMARA_RE.fullmatch(c.strip() + " ") or "Audio" in c or "Video" in c), default=-1)
    kalan = " ".join(cumleler[son + 1:])
    if re.search(r"[✦♦]|\bhand (?:it )?in\b", kalan):                        # proje ödevi yönergesinin devamı
        return ""
    return kalan if okuma_parcasi_mi(kalan) and len(kalan.split()) >= 2 * EN_AZ_OKUMA else ""


def etkinlikleri_ayikla(parcalar, atlanan: list, sayac):
    """PDF'ten gelen (sayfa, metin) parçalarından etkinlikleri çıkarır. Yönergeden sonraki maddeler, şıklar, kelime
    kutuları ve kısa konuşmalar atlanır; araya giren okuma parçaları denetlenir. Etkinlik, yeni bir bölüm başlığına
    ya da maddeyle başlamayan yeni bir sayfaya kadar sürer. Atlanan sayfalar atlanan listesine, kelimeler sayaca eklenir."""
    etkinlikte = False
    for sayfa, grup in itertools.groupby(parcalar, key=lambda p: p[0]):
        metinler = [m for _, m in grup]
        ozet_tablosu = sum(1 for m in metinler if OZ_DEGERLENDIRME_RE.match(m)) >= 2
        metinler = [p for m in metinler for p in IC_YONERGE_RE.split(m)]
        ilk = next((m for m in metinler if not re.fullmatch(r"[\W\d]+", m)), "")
        etkinlikte = etkinlikte and bool(NUMARA_RE.match(ilk) or BOSLUK_RE.search(ilk))
        hepsi = ozet_tablosu
        for metin in metinler:
            if YENI_BOLUM_RE.match(metin):
                etkinlikte = False
            yonerge = yonerge_mi(metin)
            etkinlikte = etkinlikte or yonerge
            hepsi = hepsi or bool(YANLIS_BUL_RE.search(metin))       # bilerek yanlış yazılmış alıştırma: sayfanın kalanı
            if hepsi or yonerge or soru_ya_da_sik_mi(metin) or BOSLUK_RE.search(metin) or etkinlikte and not okuma_parcasi_mi(metin):
                okuma = "" if hepsi or not yonerge else yonergeden_sonrasi(metin)
                sayac["atlanan"] += kelime_say(metin) - kelime_say(okuma)
                if okuma:
                    yield sayfa, okuma
                if sayfa not in atlanan[-1:]:
                    atlanan.append(sayfa)
            else:
                yield sayfa, metin


def liste_oku_en(yol: Path) -> frozenset:
    """Her satırda bir kelime. Türkçe listelerden farkı: büyük I, i olur (Türkçede ı)."""
    if not yol.exists():
        return frozenset()
    return frozenset(s.strip().lower() for s in yol.read_text(encoding="utf-8").splitlines()
                     if s.strip() and not s.strip().startswith("#"))


def duz(kelime: str) -> str:
    """Kıvrık kesme işareti düz yazılır; büyük puntolu başlıklarda PDF okuyucunun koyduğu İ, I olur."""
    return kelime.replace("’", "'").replace("İ", "I")


def buyukluk_uydur(ornek: str, oneri: str) -> str:
    if len(ornek) > 1 and ornek.isupper():
        return oneri.upper()
    return oneri[:1].upper() + oneri[1:] if ornek[:1].isupper() else oneri


class IngilizceDenetim:
    """İngilizce sözlük ve kurallar. turkce: Türkçe sözlük (kitapta geçen Türkçe kelime ve adları tanımak için)."""

    def __init__(self, veri_klasoru: Path, turkce):
        self.sozluk = Dictionary.from_files(str(SOZLUK_YOLU))
        self.ingiltere = Dictionary.from_files(str(INGILTERE_YOLU))
        self.turkce = turkce
        self.argo = liste_oku_en(veri_klasoru / "argo_listesi_en.txt")
        self.ek = liste_oku_en(veri_klasoru / "ek_kelimeler_en.txt")
        self.yanlislar = dict(s.split("=", 1) for s in liste_oku_en(veri_klasoru / "yaygin_yanlislar_en.txt") if "=" in s)
        self._kilit = threading.Lock()

    # ---- "Bu hata değil" -------------------------------------------------------------------------------
    @staticmethod
    def izin_kelimesi(kelime: str) -> str:
        k = duz(kelime.strip()).lower()
        return k if 2 <= len(k) <= 40 and IZIN_RE.fullmatch(k) else ""

    def izinli_degistir(self, veri_klasoru: Path, kelime: str, ekle: bool) -> str:
        k = self.izin_kelimesi(kelime)
        if not k:
            raise ValueError("Bu kelime izinli listeye eklenemez.")
        yol = veri_klasoru / IZINLI_DOSYASI
        with self._kilit:
            kelimeler = set(liste_oku_en(yol))
            (kelimeler.add if ekle else kelimeler.discard)(k)
            yol.write_text("# İngilizce kitaplarda \"Bu hata değil\" ile eklenen kelimeler\n"
                           + "".join(f"{x}\n" for x in sorted(kelimeler)), encoding="utf-8")
        return k

    # ---- Sözlük -----------------------------------------------------------------------------------------
    @lru_cache(maxsize=200000)
    def var_mi(self, k: str) -> bool:
        """Kelime iki sözlükten (Amerikan, İngiliz) birinde var mı? İngiliz sözlüğü yeni kelimeleri de bilir: cybersecurity."""
        return self.sozluk.lookup(k) or self.ingiltere.lookup(k)

    def turemis_mi(self, k: str) -> bool:
        """Sözlükte olmayan ama iki doğru parçadan oluşan kelime: over+hunting, moon+cakes, dodge+ball."""
        for on in ON_EKLER:
            if k.startswith(on) and len(k) - len(on) >= 5 and self.dogru_mu(k[len(on):]):
                return True
        return any(self.dogru_mu(k[:i]) and self.dogru_mu(k[i:]) and not {k[:i], k[i:]} & BIRLESMEZ
                   for i in range(4, len(k) - 3))

    @lru_cache(maxsize=200000)
    def dogru_mu(self, k: str) -> bool:
        """Küçük harfli kelime Amerikan ya da İngiliz yazımıyla doğru mu? (Monday gibi adlar küçük harfle doğru değildir)"""
        if k in self.ek or self.var_mi(k):
            return True
        if k.endswith("'s"):                                      # iyelik: neighbour's
            return self.dogru_mu(k[:-2])
        if any(y != k and self.var_mi(y) for y in (kural.sub(yeni, k) for kural, yeni in INGILTERE)):
            return True
        m = CIFT_L_RE.match(k)
        return bool(m and self.var_mi(m.group(1)))

    def ad_mi(self, k: str) -> bool:
        """Yalnızca büyük harfle yazılınca doğru olan kelime: Monday, English, London."""
        return not self.dogru_mu(k) and self.var_mi(k[:1].upper() + k[1:])

    @lru_cache(maxsize=20000)
    def turkce_mi(self, kelime: str) -> bool:
        """Kitapta geçen Türkçe kelime ya da ad: simit, Ayşe, Mehmet."""
        k = tr_kucuk(kelime)
        # Büyük başlıklarda PDF okuyucu İngilizce I yerine de İ koyabilir; tek başına İ, kelimenin Türkçe olduğunu göstermez.
        if TURKCE_HARF_RE.search(kelime.replace("İ", "")) or kelime[0] == "İ" and not kelime.isupper():
            return True
        return self.turkce.sozlukte_var_mi(k) or (kelime[0].isupper() and self.turkce.gecerli_mi(k))

    @lru_cache(maxsize=20000)
    def oneriler(self, k: str) -> tuple:
        """En yakın en fazla üç doğru yazılış. Tek harf hatası olan adaylar öne alınır; uzak adaylar verilmez."""
        adaylar = [duz(a) for a in itertools.islice(self.sozluk.suggest(k), 8)]
        adaylar = [a for a in dict.fromkeys(adaylar) if "-" not in a and all(len(p) > 1 for p in a.split())]
        uzaklik = {a: harf_farki(k, a.lower()) for a in adaylar}
        yakin = [a for a in adaylar if uzaklik[a] <= (1 if len(k) <= 4 else 2)]
        tek = [a for a in yakin if not re.search(r"[ ']", a)]          # "tomato's", "help full" ancak başka aday yoksa verilir
        return tuple(sorted(tek or yakin, key=lambda a: (uzaklik[a], a[0].lower() != k[0], a[-1] != k[-1]))[:3])

    # ---- Paragrafın dili ----------------------------------------------------------------------------------
    def dil(self, metin: str) -> str:
        """ "en", "tr" (Türkçe açıklama, İstiklâl Marşı...) ya da "bozuk"."""
        kelimeler = [duz(k) for k in KELIME_RE.findall(adresleri_ort(metin)) if len(k) >= 2]
        if len(kelimeler) < 3:
            return "en"
        bilinmeyen = [k for k in kelimeler if not self.dogru_mu(k.lower()) and not self.ad_mi(k.lower())]
        if len(bilinmeyen) / len(kelimeler) < YABANCI_ORANI:
            return "en"
        turkce = sum(1 for k in bilinmeyen if self.turkce_mi(k))
        if turkce * 2 >= len(bilinmeyen):
            return "tr"
        return "bozuk" if len(kelimeler) >= 8 else "en"

    # ---- Kelime denetimi ----------------------------------------------------------------------------------
    def kelime_hatasi(self, ham: str, cumle_basi: bool, pdf: bool, adlar) -> tuple | None:
        """Kelime yanlışsa (açıklama, öneri); doğruysa ya da emin olunamıyorsa None."""
        kelime = duz(ham)
        k = kelime.lower()
        if k in self.yanlislar:
            return "İngilizcede sık yapılan bir yazım hatası.", buyukluk_uydur(kelime, self.yanlislar[k])
        if re.search(r"[a-z][A-Z]", kelime):                       # iTunes, YouTube, değişken adları
            return None
        if re.fullmatch(r"[A-Z]{2,5}s", kelime):                   # CVs, DVDs
            return None
        if pdf and "'" in k and all(self.dogru_mu(p) for p in k.split("'")) and k.split("'")[1] not in EKLER_EN:
            return None                                            # tırnaktan sonraki boşluk PDF'te kaybolmuş: ‘say’and
        if len(k) < 3 or k in BIRIMLER or self.dogru_mu(k) or UZATMA_RE.search(k) or ROMA_RAKAMI_RE.match(kelime):
            return None
        if self.ad_mi(k):
            if kelime[0].isupper():
                return None
            dogru = k[:1].upper() + k[1:]
            neden = "Gün ve ay adları" if k in HAFTA_AY else "Özel adlar, ülke, millet ve dil adları"
            return f"{neden} İngilizcede büyük harfle başlar.", dogru
        if self.sozluk.lookup(k.upper()) and (kelime.isupper() or kelime.islower()):                          # tv, usa
            return None if kelime.isupper() else ("Bu kısaltma büyük harfle yazılır.", k.upper())
        if self.turkce_mi(ham) or (kelime.isupper() and len(kelime) <= 5):
            return None
        if kelime[0].isupper() and not kelime.isupper():           # sözlükte olmayan büyük harfli kelime: özel ad olabilir
            if pdf or not cumle_basi or kelime in adlar:
                return None
        oneri = self.oneriler(k)
        # Birleşik kelime sayılır; ama bir harf farkıyla bilinen bir kelime varsa yazım hatasıdır (charcater: char+cater değil)
        if pdf and self.turemis_mi(k) and not any(harf_farki(k, o.lower()) == 1 and " " not in o for o in oneri):
            return None
        # PDF'te tamamı büyük harfli kelime çoğunlukla addır (WAYMARK, İPEKEL). Yalnızca bir harfi yanlış uzun kelimeye bakılır.
        if pdf and kelime.isupper() and not (len(k) >= 7 and "İ" not in ham and any(
                harf_farki(k, o.lower()) == 1 and self.dogru_mu(o.lower()) for o in oneri)):
            return None
        if pdf and kelime.isupper() and (not oneri or any(" " in o for o in oneri)):
            return None                                            # süslü başlıkta kelime arası kaybolmuş: PROVERBSCORNER
        if not oneri:
            return None if pdf and kelime[0].isupper() else ("Bu kelime İngilizce sözlükte bulunamadı.",
                                                             "Sözlükten kontrol edin.")
        return "Bu kelime İngilizce sözlükte yok; yazım hatası olabilir.", ", ".join(buyukluk_uydur(kelime, o) for o in oneri)

    def _ad_parcasi_mi(self, tarama, m) -> bool:
        """Küçük harfli yabancı kelime bir adın parçası mı (Torres del Paine, Geronticus eremita), kısaltma mı ((phr)),
        yoksa ses listesinde bir harf grubu mu (ou, eau: /əʊ/)?"""
        if self.dogru_mu(duz(m.group()).lower()):
            return False
        once = re.search(r"([A-ZÇĞİÖŞÜ][^\W\d_]+) $", tarama[:m.start()])
        sonra = re.match(r" [A-ZÇĞİÖŞÜ][^\W\d_]", tarama[m.end():])
        if once and (sonra or not self.dogru_mu(duz(once.group(1)).lower()) and not self.ad_mi(duz(once.group(1)).lower())):
            return True
        return len(m.group()) <= 4 and (tarama[m.start() - 1:m.start()] + tarama[m.end():m.end() + 1] == "()"
                                        or bool(SES_RE.search(tarama)))

    def _bolunmus_mu(self, tarama, m) -> bool:
        """PDF'te araya boşluk girmiş kelimenin parçası mı (f inish, T imetable, Def initely) ya da i harfi ı mı çıkmış?"""
        k = m.group()
        once, sonra = re.search(r"([A-Za-z]+) $", tarama[:m.start()]), re.match(r" ([a-z]+)", tarama[m.end():])
        return bool("ı" in k and self.dogru_mu(k.replace("ı", "i").lower())
                    or once and self.dogru_mu((once.group(1) + k).lower())
                    or sonra and self.dogru_mu((k + sonra.group(1)).lower())
                    or re.search(r"- $", tarama[:m.start()]) and k in ("ing", "ed", "ly", "er", "est"))

    def _yabanci_soz_mu(self, tarama, m) -> bool:
        """Kitabın tanıttığı yabancı söz: “ikigai”, "pad thai,", natto, a traditional breakfast / risotto alla milanese.
        Sözlük bölümündeki Türkçe karşılık da (main course (n): ana yemek) denetlenmez."""
        once, sonra = tarama[:m.start()], tarama[m.end():]
        if re.search(r"[“\"‘'«](?:[A-Za-z]+ )?$", once) and re.match(r"(?: [A-Za-z]+)?[,.]?[”\"’'»]", sonra):
            return True
        if re.match(r", (?:an?|the|which is|or) [a-z]", sonra) or re.search(r"\((?:n|v|adj|adv|phr)\.?\)\s*:\s*$", once):
            return True
        yan = re.search(r"([a-z]{3,}) $", once)
        return bool(yan) and not self.dogru_mu(yan.group(1))

    def ozel_adlar(self, paragraflar) -> Counter:
        """Cümle ortasında büyük harfle başlayan ve sıradan kelime olmayan adlar."""
        sayac = Counter()
        for _, _, metin in paragraflar:
            tarama = adresleri_ort(metin)
            for m in KELIME_RE.finditer(tarama):
                kelime = re.sub(r"'s$", "", duz(m.group()))
                k = kelime.lower()
                if (len(kelime) > 2 and not kelime.startswith("I'") and kelime[0].isupper() and not kelime[1:].isupper() and not self.dogru_mu(k)
                        and k not in self.yanlislar and k not in HAFTA_AY and not kelime_parcasi(tarama, m)
                        and (self.ad_mi(k) or not cumle_basi_mi(tarama, m.start()))):
                    sayac[kelime] += 1
        return sayac

    # ---- Paragraf denetimi ----------------------------------------------------------------------------------
    def paragraf_denetle(self, sayfa, par_no, metin, pdf=False, adlar=frozenset(), izinli=frozenset(),
                         noktalama=True) -> list[Bulgu]:
        if KOD_RE.search(metin) or harf_harf_yazilmis(metin):
            return []
        tarama = adresleri_ort(metin)
        bulgular = []

        def ekle(kriter, kelime, aciklama, oneri, bas, son):
            if kriter != "YAZIM" or duz(kelime).lower() not in izinli:
                bulgular.append(Bulgu(sayfa, par_no, kriter, kelime, aciklama, oneri, baglam_al(metin, bas, son)))

        # 1. Argo ve yazım
        kelimeler = list(KELIME_RE.finditer(tarama))
        okunuslar = [m.span() for m in OKUNUS_RE.finditer(tarama)]
        for m in kelimeler:
            k = duz(m.group()).lower()
            if k in self.argo or re.sub(r"(?:'s|s)$", "", k) in self.argo:
                ekle("ARGO", m.group(), f"\"{m.group()}\" argo, kaba ya da hakaret içeren bir İngilizce söz. Ders kitabında "
                     "kullanılmamalı.", "Yerine ders kitabına uygun bir söz kullanın.", m.start(), m.end())
                continue
            tireli = metin[m.end():m.end() + 1] == "-" and metin[m.end() + 1:m.end() + 2].isalpha()
            if kelime_parcasi(tarama, m) or (tireli and k not in self.yanlislar):
                continue
            if m.group().islower() and (re.search(r"\.$", tarama[:m.start()]) or re.match(r"\.[a-z]", tarama[m.end():])):
                continue                                           # dosya ve alan adı parçası: .exe, turtle.cfg
            if tarama[m.end():m.end() + 1] == "@" or any(b <= m.start() < s for b, s in okunuslar):
                continue
            if pdf and m.group().islower() and self._ad_parcasi_mi(tarama, m):
                continue
            hata = self.kelime_hatasi(m.group(), cumle_basi_mi(tarama, m.start()), pdf, adlar)
            if hata and (pdf and self._bolunmus_mu(tarama, m) or self._yabanci_soz_mu(tarama, m)):
                continue
            if hata:
                ekle("YAZIM", m.group(), *hata, m.start(), m.end())

        # 2. "ben" anlamındaki I her yerde büyük yazılır: "and i like" (i) ve i. madde işaretidir)
        for m in re.finditer(r"(?<=[A-Za-z,] )i(?=(?:['’](?:m|ve|ll|d)\b)| [a-z]{2})", tarama):
            if MADDE_ADI_RE.search(tarama[:m.start()]) and not re.search(r"\b(?:and|or)\s$", tarama[:m.start()]):
                continue                                           # Exercise i
            if len(re.findall(r"\b[b-hj-z] an? [a-z]", tarama)) >= 2 or pdf and re.match(r" an? ", tarama[m.end():]):
                continue                                           # g a cheetah i an eagle: seçenek harfi
            son = m.end() + len(re.match(r"(?:['’][a-z]+)?", tarama[m.end():]).group())
            ekle("YAZIM", metin[m.start():son], "\"Ben\" anlamındaki I İngilizcede her zaman büyük yazılır.",
                 "I" + metin[m.end():son], m.start(), son)

        # 3. a / an. "a apple b pear" gibi seçeneklerle karışmasın diye önünde küçük harfli bir kelime aranır.
        for m in re.finditer(r"(?<=[a-z,] )(an?) ([a-z]{3,})(?![A-Za-z'’-])", tarama):
            belirtec, ad = m.groups()
            # "Exercise a and", "Listen to Exercise a again": buradaki a, madde harfidir
            if not self.dogru_mu(ad) or ad in A_ARDINA_GELMEZ or MADDE_ADI_RE.search(tarama[:m.start()]):
                continue
            an_olmali = bool(UNSUZ_AMA_AN.match(ad) or (ad[0] in "aeiou" and not UNLU_AMA_A.match(ad)))
            if an_olmali != (belirtec == "an") and not re.search(r"\bb [a-z]", tarama[m.end():m.end() + 25]):
                ekle("YAZIM", m.group(), "Sesli harf sesiyle başlayan kelimelerden önce an, sessiz harf sesiyle "
                     "başlayanlardan önce a kullanılır.", f"{'an' if an_olmali else 'a'} {ad}", m.start(), m.end())

        # 4. Cümle küçük harfle başlamış: "He is tall. she is short."
        for m in re.finditer(r"([A-Za-z]{2,})[.?!] ([a-z][a-z'’]*)(?= )", tarama):
            # PDF'te kelime kutuları ve tablo satırları cümlenin arkasına eklenebilir: "...an extra word. employment advances"
            soru = m.group(2) in ("what", "where", "when", "why", "who", "how")
            if pdf and soru and "?" not in tarama[m.start(2):]:
                continue                                           # yan hücreden gelen "what other people like"
            if pdf and (m.group(2) not in CUMLE_BASLATAN or not FIIL_RE.search(re.split(r"[.!?]", tarama[m.start(2):])[0])):
                continue
            if m.group(1).lower() not in KISALTMALAR_EN and len(m.group(2)) > 1:
                ekle("YAZIM", m.group(2), "Cümle büyük harfle başlar.", m.group(2)[0].upper() + m.group(2)[1:],
                     m.start(2), m.end(2))

        if noktalama:
            self._noktalama(metin, tarama, kelimeler, pdf, ekle)
        return bulgular

    def _noktalama(self, metin, tarama, kelimeler, pdf, ekle):
        for kural, aciklama, duzelt in KURALLAR_EN:
            for m in kural.finditer(tarama):
                bas, acikla = m.start(), aciklama
                if m.group()[0] in "!?" and UZATMA_RE.search(re.search(r"\S*$", tarama[:bas]).group()):
                    continue                                       # Nooooo!!
                if m.group() == "," and tarama[bas - 1:bas] == " ":
                    bas = len(tarama[:bas].rstrip(" "))
                    acikla = "Virgülden önce boşluk bırakılmaz, virgülden sonra bir boşluk bırakılır."
                ekle("NOKTALAMA", cevre(metin, bas, m.end(), metin[bas:m.end()]), acikla,
                     "Doğrusu: " + dogrusu(metin, bas, m.end(), duzelt(m.group())), bas, m.end())
        for m in SORU_RE.finditer(tarama):
            son = m.end()
            ekle("NOKTALAMA", cevre(metin, son - 1, son, "."), "Soru cümlesinin sonuna nokta değil soru işareti konur.",
                 "Doğrusu: " + dogrusu(metin, son - 1, son, "?"), son - 1, son)
        for a, b in zip(kelimeler, kelimeler[1:]):
            if (a.group().lower() == b.group() and b.group() in TEKRAR_OLMAZ
                    and metin[a.end():b.start()].strip() == "" and not (pdf and (b.start() - a.end() > 1 or b.group() == "a"))):    # "a a horse b a donkey": a) şıkkı
                ekle("YAZIM", metin[a.start():b.end()], "Aynı kelime yanlışlıkla iki kez yazılmış.",
                     f"Doğrusu: «{a.group()}»", a.start(), b.end())
        if pdf:                                                    # PDF'te paragrafın sonu sayfa düzeninden kesilmiş olabilir
            return
        son_cumle = KELIME_RE.findall(re.split(r"[.!?…]\s", tarama)[-1])
        buyuk = sum(1 for k in son_cumle if k[0].isupper())
        if (len(son_cumle) >= 5 and son_cumle[0][0].isupper() and buyuk * 2 < len(son_cumle) and metin[-1].isalnum()
                and FIIL_RE.search(" ".join(son_cumle))):
            ekle("NOKTALAMA", son_cumle[-1], "Cümle bitmiş ama sonuna noktalama işareti konmamış.",
                 "Doğrusu: " + dogrusu(metin, len(metin), len(metin), "."), len(metin) - len(son_cumle[-1]), len(metin))

    # ---- PDF metnini düzeltme -----------------------------------------------------------------------------
    def metni_hazirla(self, metin: str) -> str:
        """Satır sonunda bölünen kelimeyi birleştirir (informa- / tion); well- / known gibi tireli kelime tireli kalır."""
        def karar(m):
            sol, sag = m.groups()
            if self.dogru_mu(duz(sol + sag).lower()):
                return sol + sag
            iki_kelime = self.dogru_mu(duz(sol).lower()) and self.dogru_mu(duz(sag).lower())
            if len(sol) <= 3 and self.dogru_mu(duz(sag).lower()):
                return f"{sol}-{sag}"                              # wh- / questions
            return f"{sol}-{sag}" if iki_kelime else sol + sag
        metin = re.sub(rf"([{HARFLER}]+){BOLUNME}([{HARFLER}]+)", karar, metin)
        return metin.replace(BOLUNME, "")

    def denetle(self, paragraflar, sonuc, veri_klasoru: Path, ilerleme, pdf=True) -> list[Bulgu]:
        """Bütün paragrafları denetler, sonuc nesnesinin sayılarını doldurur ve ham bulguları döndürür."""
        izinli = liste_oku_en(veri_klasoru / IZINLI_DOSYASI)
        hazir, turkce, bozuk = [], 0, []
        for sayfa, no, metin in paragraflar:
            if SUSLU in metin:                                    # harfleri tek tek dizilmiş süslü başlık: güvenilmez
                sonuc.atlanan_kelime += kelime_say(metin)
                continue
            metin = self.metni_hazirla(metin)
            dil = self.dil(metin.replace(MATEMATIK, " "))
            if dil == "en":
                hazir.append((sayfa, no, metin))
            elif dil == "tr":
                turkce += 1
                sonuc.atlanan_kelime += kelime_say(metin)
            elif pdf:
                bozuk.append(sayfa)
                sonuc.atlanan_kelime += kelime_say(metin)
            else:
                hazir.append((sayfa, no, metin))
        ilerleme("Özel isimler ayrılıyor…", 60)
        sonuc.ozel_adlar = self.ozel_adlar(hazir)
        adlar, ham = frozenset(sonuc.ozel_adlar), []
        for i, (sayfa, no, metin) in enumerate(hazir, start=1):
            matematik = MATEMATIK in metin
            metin = metin.replace(MATEMATIK, " ")
            sonuc.kelime_sayisi += len(KELIME_RE.findall(adresleri_ort(metin)))
            ham += self.paragraf_denetle(sayfa, no, metin, pdf, adlar, izinli, noktalama=not matematik)
            if i % 50 == 0 or i == len(hazir):
                ilerleme(f"Metin denetleniyor (paragraf {i}/{len(hazir)})", 62 + int(36 * i / len(hazir)))
        isareti_sil(ham)
        sonuc.okunamayan_sayfalar = sorted(set(bozuk))
        # Metnin çoğu Türkçeyse kullanıcı türü yanlış seçmiştir; "hata yok" sanılmasın diye sitede uyarı gösterilir.
        sonuc.tdk_durum = "ingilizce_degil" if turkce > len(hazir) else "ingilizce_kismen" if turkce else "ingilizce"
        return ham


def harf_farki(a: str, b: str) -> int:
    """İki kelime arasındaki harf farkı. Yan yana iki harfin yer değiştirmesi (freind / friend) bir fark sayılır."""
    onceki2, onceki = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        satir = [i]
        for j, y in enumerate(b, 1):
            d = min(onceki[j] + 1, satir[-1] + 1, onceki[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                d = min(d, onceki2[j - 2] + 1)
            satir.append(d)
        onceki2, onceki = onceki, satir
    return onceki[-1]
