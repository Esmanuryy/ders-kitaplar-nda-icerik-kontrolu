"""
PDF'ten ve yapıştırılan metinden paragraf çıkarma.

PDF'teki metin ekranda görünenle her zaman aynı değildir. Bu modül şunları düzeltir:
  * bozuk yazı tiplerinden gelen harfler (yÕldÕz -> yıldız, teĢkil -> teşkil)
  * yan yana sütunların karışması ("oldu-" + "kişiye" = "oldukişiye")
  * satır sonu tirelemesi ("kita-" + "plar")
  * sayfa, sütun veya resim yüzünden bölünen cümleler
  * kenardaki dikey ve eğik süs yazıları
"""

import re
import unicodedata

import pymupdf

from .etkinlik import sorulari_ayikla
from .metin import KELIME_RE, adresleri_ort, tr_kucuk

# Eski Türkçe yazı tiplerinde PDF'ten bozuk çıkan harfler. Bu harfler Türkçede kullanılmaz, o yüzden yalnızca
# görüldüğü blokta düzeltilir.
BOZUK_YAZI_TIPLERI = [
    (re.compile(r"[Õúù÷ø]"), str.maketrans({"Õ": "ı", "ú": "ş", "ù": "Ş", "÷": "ğ", "ø": "İ"})),
    (re.compile(r"[ýþðÝÞÐ]"), str.maketrans({"ý": "ı", "þ": "ş", "ð": "ğ", "Ý": "İ", "Þ": "Ş", "Ð": "Ğ"})),
    (re.compile(r"[ĢĠġ]"), str.maketrans({"Ģ": "ş", "Ġ": "İ", "ġ": "Ş"})),
]
HARF_DUZELT = str.maketrans({" ": " ", " ": " ", " ": " ", " ": " ",
                             "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
                             "‐": "-", "‟": "'", "​": None, "‌": None, "﻿": None,
                             chr(0xF0F5): "ı"})          # bazı Times New Roman gömmelerinde ı harfi
BITTI_RE = re.compile(r"[.!?:;…][\"”’')\]]*$")
MADDE_ISARETI = "•›>▪◦‣●○■□▶"
MADDE_RE = re.compile(rf"^(?:[{MADDE_ISARETI}]|[–-]\s|\d+[.)]\s|[a-zA-Z]\)\s)")
EN_FAZLA_BIRLESIK = 400        # yarım kalan tırnak/parantez için birleştirilecek en uzun paragraf
# Satır sonunda tireyle bölünmüş kelimenin bölündüğü yer. Burada birleştirilmez: "kita-plarını" birleşince
# doğru bir kelime olur, ama yan yana sütunlardan gelen "konul-kurallar" birleşince anlamsız bir kelime olur.
# Hangisi olduğuna Denetleyici sözlüğe bakarak karar verir (bolunmus_kelimeleri_birlestir).
# Harf harf yazılmış süslü başlıkların başına konan işaret. Böyle bir başlık sözlükte bulunan kelimelerden
# oluşuyorsa denetlenir, harfleri eksik ya da karışık okunduysa atlanır (Denetleyici.suslu_basliklari_ayikla).
SUSLU = "\ue001"
BOLUNME = "\ue000"
# Matematik ifadesinin yeri. Matematik yaz\u0131 tiplerindeki i\u015faretler (\u2208, \u222a, \u2229, { }) PDF'ten harf ya da noktalama
# i\u015fareti gibi \u00e7\u0131kar ("a !A", "A ,B"). Bu yaz\u0131 tiplerindeki metnin yerine bu i\u015faret konur; b\u00f6yle paragraflarda
# kelimeler denetlenir ama noktalama denetlenmez.
MATEMATIK = chr(0xE002)
# İki yanındaki aynı kelime kitapta ayrı yerlerde (iki tablo hücresi, grafik etiketi, liste satırı) duruyor:
# "Yağ içeren atıklar" + "atıklar". Metin birleşince yan yana gelirler ama kelime iki kez yazılmış sayılmaz.
AYRI_YER = chr(0xE003)
# Bu sözlerle bir etiket ya da liste satırı bitmez; satır sonunda bitip alt satırda yeniden başlıyorlarsa
# ("based on the / the information") dar sütunda bile gerçekten iki kez yazılmışlardır.
CUMLE_SOZU = frozenset("""bu şu ve veya ile için gibi ama fakat ancak ki de da en
    the a an and or but of to in on at for from with by is are was were as if it i my your his their our its this he she
    we they""".split())
MATEMATIK_YAZI_TIPI = re.compile(r"^(?:[A-Z]{6}\+)?(?:MM|Cambria-?Math|Symbol|Euclid|MT-?Extra|MathType|STIX|ESRI)", re.I)


# Etkinlik bölümünün başladığını gösteren satırlar. Etkinliklerde öğrenciden düzeltmesi istenen yanlışlar bilerek
# yazılır ("Aşağıdaki kelimelerin yanlışlarını bulunuz"); bu yüzden etkinlik bölümleri denetlenmeden atlanabilir.
ETKINLIK_RE = re.compile(
    r"^(?:\d+\.\s*)?ETK[İI]NL[İI]K\b"                          # 4. ETKİNLİK
    r"|^(?:\d+\.\s*)?Etkinlik\s*$"                              # Etkinlik (tek başına başlık)
    r"|^[a-zçğıöşüA-ZÇĞİÖŞÜ]\.[a-zçğıöşüA-ZÇĞİÖŞÜ]\.(?:\s|$|[A-ZÇĞİÖŞÜ])"   # a.a. / B.B. etkinlik maddeleri
    r"|^(?:\d+\.\s*)?(?:Tema\s+)?(?:Sıra Sizde|Konuya Başlarken|Ölçme ve Değerlendirme|Ölçme Değerlendirme|Değerlendirme Soruları|Haydi Uygulayalım|Uygulayalım)"
    r"|^(?:ÖZ DEĞERLENDİRME ÖLÇEĞİ|Öz Değerlendirme Ölçeği|Akran Değerlendirme Formu|[A-ZÇĞİÖŞÜ /]+ ÖZ DEĞERLENDİRME ÖLÇEĞİ)")

# Satırın tamamı bir çalışma başlığıysa (büyük ya da küçük harfle, "1.", "2.11." gibi numarayla): "2.11. KONTROL
# NOKTASI", "1. ÜNİTE ÖLÇME VE DEĞERLENDİRME SORULARI", "Etkinlik-3", "Performans Görevi". Küçük harfe çevrilmiş
# satırda aranır.
_NO = r"^(?:\d+\s*\.\s*)*"
_SON = r"\s*(?:[-–]?\s*\d+)?\s*[.:]?\s*$"
CALISMA_SATIRI_RE = re.compile(
    _NO + r"etkinlik\s*[-–]?\s*\d+"
    r"|^(?:\d+\s*\.\s*sınıf\s*/\s*)?(?:\d+\s*\.\s*)?(?:tema|ünite|bölüm) sonu (?:ek )?(?:çalışma|değerlendirme|etkinlik|soru)\w*" + _SON +
    r"|^(?:\d+\s*\.\s*sınıf\s*/\s*)?pekiştirme (?:etkinlik|çalışma)\w*" + _SON +
    # Yanlışı öğrencinin bulacağı alıştırma: "Paragrafta yazım yanlışları yapılmıştır", "Hatalı kısmı bulup ... yazınız"
    r"|\byazım (?:ve noktalama )?(?:işareti )?(?:yanlış|hata)\w* (?:yapıl|bul|düzelt|vardır|olan)|\bhatalı (?:kısmı|yeri|kelime|sözcü|cümle)"
    r"|\byanlış\w* düzelt|\bcümle\w* düzelterek|\b(?:yanlış yazıl|doğru yazılışını|yazım yanlışı bulunan)\w*"
    r"|^(?:\d+\s*\.\s*)+etkinlik\b"
    r"|" + _NO + r"(?:(?:tema|ünite|bölüm)\s*(?:sonu)?\s*/?\s*)?ölçme (?:ve )?değerlendirme(?: soruları| çalışmaları| testi)?" + _SON +
    r"|" + _NO + r"(?:sıra sizde|kontrol noktası|performans görevi|proje görevi|çalışma (?:yaprağı|kâğıdı)|ara değerlendirme"
    r"|ön değerlendirme|(?:öz|akran|grup) değerlendirme(?: formu| ölçeği)?|öz farkındalık formu|değerlendirme(?: ölçütleri)?"
    r"|hazırlık (?:çalışmaları|soruları)|kanıt sorgulama|okuyorum|başlarken|neler öğrendim\??)" + _SON +
    r"|^\d+\s*[-–]\s*\d+\s*\.\s.*\bsoru"                                    # 17-34. açık uçlu soruları cevaplayınız
    r"|^aşağıdaki (?:çoktan seçmeli|açık uçlu|soru)")
SAYISAL_SATIRI_RE = re.compile(
    _NO + r"(?:örnek(?:ler)?|çözüm(?:ler)?|cevap(?:lar)?|uygulama(?: noktası|lar)?|alıştırma(?:lar)?|problem(?:ler)?"
    r"|deney raporu|araştırma ödevi|teknoloji uygulaması)" + _SON)
OLCME_RE = re.compile(r"ölçme (?:ve )?değerlendirme|^\d+\s*[-–]\s*\d+\s*\.\s.*\bsoru|çoktan seçmeli|açık uçlu")


ICINDEKILER_RE = re.compile(r"(?:\.{3,}|…{2,})\s*\d*\s*$|\t\s*\d+\s*$")

# Bir önceki sayfadaki etkinlik bu sayfada sürüyor mu? Sayfa numaralı ya da madde işaretli bir yönergeyle başlıyorsa
# ("5. Aşağıdaki bilgi kartlarını inceleyiniz.") etkinliğin devamıdır; yeni bir konu başlığına kadar atlanır.
# Yalnızca sayısal kitaplarda uygulanır: sözel kitaplarda okuma öncesi sorulardan sonra denetlenmesi gereken
# okuma metni gelir.
UST_BILGI_RE = re.compile(r"\d+|\d+\.\s*(?:Tema|TEMA)\b(?:\s*[/|–-].*)?|[A-ZÇĞİÖŞÜ][a-zçğıöşü]+")   # 54, "1. Tema / Sayılar", "Yaşam"
YONERGE_RE = re.compile(r"[a-zçğıöşü](?:ınız|iniz|unuz|ünüz)\b")              # yazınız, inceleyiniz, cevaplayınız
KONU_BASLIGI_RE = re.compile(r"^(?:\d+\.){1,3}\d+\.?\s+[^\W\d_]|^(?:\d+\.){2,4}$")                            # 1.6. ORGANİK MOLEKÜLLER


def ayni_kelimeyle_mi(onceki: str, sonraki: str) -> bool:
    """onceki metnin son kelimesi, sonraki metnin ilk kelimesiyle aynı mı?"""
    son, ilk = re.search(r"[^\W\d_]{2,}$", onceki.rstrip()), re.match(r"[^\W\d_]{2,}", sonraki.lstrip())
    return bool(son and ilk) and son.group().lower() == ilk.group().lower()


def isareti_sil(bulgular) -> None:
    """AYRI_YER işareti sitede ve raporlarda görünmesin diye bulguların yazılarından silinir."""
    for b in bulgular:
        b.kelime, b.oneri, b.baglam = (y.replace(AYRI_YER, "") for y in (b.kelime, b.oneri, b.baglam))


def ayri_yerleri_isaretle(parca) -> str:
    """Parçanın satır sonlarında tekrar eden kelimelerden ayrı yerlerde duranların arasına AYRI_YER koyar.
    Yalnızca dolu bir cümle satırı alt satıra geçerken tekrar eden kelime ("... ve / ve ...") gerçek tekrar olabilir:
    satır en az 4 kelimedir, hücrelerden oluşmaz ve alt satırın ilk kelimesi sığmayacak kadar doludur.
    "ve", "bu", "the" gibi sözlerde (CUMLE_SOZU) satırın uzunluğuna bakılmaz."""
    metin, satirlar = parca["metin"], parca["satirlar"]
    sag = max(s["x1"] for s in satirlar)
    for yer, i in reversed(parca["tekrarlar"]):
        ust, kelime = satirlar[i], re.match(r"\s*(\w+)", metin[yer:]).group(1)
        harf = (ust["x1"] - ust["x0"]) / max(1, ust["harf"])
        kisa = ust["kelime"] < 4 or sag - ust["x1"] > harf * (len(kelime) + 1)
        if ust["hucre"] or (kisa and kelime.lower() not in CUMLE_SOZU):
            metin = metin[:yer].rstrip() + AYRI_YER + metin[yer:]
    return metin


def kelime_say(metin: str) -> int:
    """Metindeki kelime sayısı. Satır sonunda bölünen kelime bir, matematik işaretleri sıfır sayılır."""
    metin = re.sub(r"[-­][ \t]*\n\s*(?=[a-zçğıöşü])", "", metin.replace(MATEMATIK, " "))
    return len(KELIME_RE.findall(adresleri_ort(metin.replace(BOLUNME, "").replace(SUSLU, ""))))


def etkinlik_devami_mi(satirlar, sayfa_boyu=842, olcme=False) -> bool:
    """Önceki sayfadaki etkinlik bu sayfada sürüyor mu? Sayfa numaralı bir soruyla ya da yönergeyle başlıyorsa sürer.
    olcme: ünite sonu soruları. Bunlar sayfalarca sürer ve her sayfa numarayla başlamaz; şıklar, sorular, yönergeler
    ve boşluk noktaları çoksa sayfa yine soru sayfasıdır."""
    govde = [s[4].strip() for s in satirlar if not UST_BILGI_RE.fullmatch(s[4].strip())
             and not re.fullmatch(r"[\W_]*", s[4]) and not (s[3] < sayfa_boyu * 0.065 and len(s[4]) < 60)]
    if not govde:
        return False
    # "3. Bir Peygamber Tanıyorum: Hz. Yusuf (as)": numaralı konu başlığı, altındaki giriş sorusu onu etkinlik yapmaz.
    if not olcme and len(govde) > 1 and re.match(r"\d+\.\s*[A-ZÇĞİÖŞÜ]", govde[0]) and len(govde[0]) < 60 and not re.search(
            r"[.?!:,]$", govde[0]) and re.match(r"[“\"A-ZÇĞİÖŞÜ]", govde[1]):
        return False
    isaret = sum(1 for g in govde if YONERGE_RE.search(g) or g.endswith("?") or re.search(r"\.{6}|…{3}|^[A-E]\)", g))
    if olcme and isaret >= 3:
        return True
    ilk_uc = bool(YONERGE_RE.search(" ".join(govde[:3])))
    if re.match(r"\d+[.)](?:\s|$)", govde[0]) and not KONU_BASLIGI_RE.match(govde[0]):
        return ilk_uc or isaret >= 1
    # "c) Endüstri Alanındaki Uygulamalar" bir konu başlığıdır; harfli madde ancak yönerge ya da soruysa etkinliktir.
    return bool(MADDE_RE.match(govde[0]) or re.match(r"[çğıöşü]\)\s", govde[0])) and (
        ilk_uc or any(g.endswith("?") for g in govde[:3]))


# Sayısal derslerin (matematik, fizik, kimya, biyoloji) kitaplarında örnek çözümler ve alıştırmalar. Bunlar formül
# ve işlem doludur; kitap türü "sayısal" seçilince etkinliklerle birlikte bunlar da atlanır.
SAYISAL_CALISMA_RE = re.compile(
    r"^(?:\d+\.\s*)?(?:ÖRNEK|Örnek|UYGULAMA|Uygulama|ALIŞTIRMALAR?|Alıştırmalar?|KONTROL NOKTASI|Kontrol Noktası"
    r"|ÇÖZÜM|Çözüm|PROBLEM|Problem)\s*:?\s*$")

# Kitap türleri. Sözel: Türkçe, tarih, coğrafya, hayat bilgisi... Sayısal: matematik, fizik, kimya, biyoloji...
# İngilizce: Türkçe kurallar yerine ingilizce.py çalışır.
KITAP_TURLERI = {"sozel": "Sözel ders", "sayisal": "Sayısal ders", "ingilizce": "İngilizce ders"}


# Edebiyat, Türkçe ve sosyal kitaplarında okuma metninin çevresindeki soru bölümleri. Satırın tamamı bu başlık olmalıdır.
# Soruları sonraki sayfada da sürer.
SORU_BOLUMU_RE = re.compile(
    _NO + r"(?:hazırlık|hazırlık vakti|(?:metne|temaya|ünitemize|üniteye) hazırlanalım|temaya başlarken|metni anlama ve çözümleme"
    r"|metni anlayalım|dil bilgisi|(?:[a-e]\)\s*)?uygulama|fark edelim|söz varlığımız|birlikte çalışalım|düşünelim(?: paylaşalım)?"
    r"|karşılaştıralım|değerlendirelim|uygulayalım|(?:yazma|konuşma) vakti"
    r"|ders dışı etkinlik|çıkış kartı|kontrol listesi|gözlem formu|sorular|etkinlikler"
    r"|(?:[\w/]+ ){0,4}(?:değerlendirebilme|yönetebilme|oluşturabilme|uygulayabilme|çözümleyebilme))" + _SON +
    # "Aşağıdaki metinden yararlanarak soruları cevaplayınız.": altındaki kısa metin de sorunun parçasıdır.
    r"|^(?:aşağıda|yukarıda|okuduğunuz)\w*\s.*\b(?:soru|çalışma)\w*\s.*(?:cevaplay|yanıtlay|yap)(?:ınız|alım)\b")
# Konu anlatımının ortasında çerçeve içinde duran etkinlikler: yalnızca çerçevenin içi atlanır.
KUTU_ETKINLIGI_RE = re.compile(_NO + r"(?:düşünelim|değerlendirelim|tamamlayalım|yorumlayalım|yazalım|bulalım|listeleyelim|tartışalım|araştıralım|eşleştirelim)" + _SON)
# Soru bölümünü bitiren, altında denetlenecek metin bulunan başlıklar
OKUMA_BASLIGI_RE = re.compile(
    _NO + r"(?:metni okuyalım|okuma metni|ara metin|okuyalım|(?:yazar|şair)ın biyografisi|bilgi (?:köşesi|kutusu)|hatırlayalım"
    r"|keşfedelim|öğrenelim|metinde geçen bazı kelime ve kelime grupları|metin ve türle ilgili açıklamalar)" + _SON)


def etkinlik_kutusu(sayfa, satir):
    """Başlığı çevreleyen (ya da başlığın hemen altından başlayan) çerçeve; çerçeve yoksa None."""
    x0, y0, x1, y1 = satir[:4]
    kutular = [r for r in (c["rect"] for c in sayfa.get_drawings())
              if r.x0 <= x0 + 5 and r.x1 >= x1 and abs(r.y0 - y0) < 40 and r.y1 > y1 + 25 and r.width > sayfa.rect.width * 0.25
              and r.height < sayfa.rect.height * 0.7]
    return min(kutular, key=lambda r: r.y1, default=None)


def soru_bolumu_mu(metin: str) -> bool:
    return not ICINDEKILER_RE.search(metin) and bool(SORU_BOLUMU_RE.search(tr_kucuk(metin.replace(SUSLU, "").strip())))


def okuma_basligi_mi(metin: str, buyuk: bool, hazirlik: bool) -> bool:
    """Okuma metninin başlığı mı? Bilinen bir başlık ya da (sayfada "Hazırlık" soruları varsa) büyük puntolu, tamamı büyük harfli ad: RİCAT, 3 HARİTA"""
    metin = metin.replace(SUSLU, "").strip()
    return bool(OKUMA_BASLIGI_RE.search(tr_kucuk(metin))
                or buyuk and hazirlik and re.fullmatch(r"(?:\d+\s*\W?\s*)?[A-ZÇĞİÖŞÜÂÎÛ’'\- ]{3,}[.…?!]*", metin) and not re.search(r"ÜNİTE|TEMA", metin))


def calisma_basligi_mi(metin: str, sayisal: bool) -> bool:
    """Atlanacak bölümün (etkinlik, sayısal kitaplarda örnek ve alıştırma) başlığı mı?"""
    if ICINDEKILER_RE.search(metin):                 # içindekiler satırı ("Ölçme ve Değerlendirme ......84")
        return False
    kucuk = tr_kucuk(metin.replace(SUSLU, "").strip())
    if not sayisal and soru_bolumu_mu(metin):
        return True
    return bool(ETKINLIK_RE.search(metin) or CALISMA_SATIRI_RE.search(kucuk)
                or (sayisal and (SAYISAL_CALISMA_RE.match(metin) or SAYISAL_SATIRI_RE.match(kucuk))))


def konu_basligi_mi(metin: str, sayisal: bool, buyuk=False) -> bool:
    """Yeni konu başlığı mı? Numaralı (1.1.3. HÜCRE ZARI) ya da metinden belirgin büyük puntolu (Kadere İman).
    "1.2. ETKİNLİK" konu başlığı değildir."""
    metin = metin.strip()
    if calisma_basligi_mi(metin, sayisal):
        return False
    return bool(KONU_BASLIGI_RE.match(metin)) or (
        buyuk and bool(re.match(r"[A-ZÇĞİÖŞÜ]", metin)) and len(re.findall(r"[^\W\d_]{3,}", metin)) >= 2
        and not YONERGE_RE.search(metin) and not re.search(r"[?:.,;]$|\.{4}", metin))


def satir_metni(spanlar) -> str:
    """Satırın yazısı. Matematik yazı tiplerinin yerine MATEMATIK konur; F, V, t gibi bir simgeye bitişik küçük alt
    simge (F_net, V_asit, t_ilk) alt çizgiyle ayrılır, yoksa "Fnet" diye bir kelime sanılırdı."""
    metin, onceki = "", None
    for s in spanlar:
        yazi = s["text"]
        if MATEMATIK_YAZI_TIPI.match(s["font"]) and yazi.strip():
            yazi = MATEMATIK
        elif (onceki and s["size"] < onceki["size"] * 0.75 and re.match(r"[^\W\d_]{2,}\s*$", yazi)
              and re.search(r"(?:^|[\W\d_])[^\W\d_]{1,2}$", metin)):
            yazi = "_" + yazi
        metin += yazi
        if s["text"].strip():
            onceki = s
    return re.sub(f"{MATEMATIK}+", MATEMATIK, metin)


def bas_harfi_ekle(normal, suslu) -> None:
    """Paragrafın başındaki birkaç satır boyundaki süslü büyük harf (G + "alileo") kelimesine eklenir."""
    for harf in [h for h in suslu if re.fullmatch(r"[^\W\d_]", h[4].strip()) and h[4].strip().isupper()]:
        for i, (satir, buyuk) in enumerate(normal):
            x0, y0, x1, y1, metin = satir
            if (harf[3] - harf[1] > 1.8 * (y1 - y0) and harf[1] - 3 <= y0 <= harf[1] + 0.5 * (harf[3] - harf[1])
                    and -0.3 * (y1 - y0) <= x0 - harf[2] < 0.6 * (y1 - y0) and re.match(r"[a-zçğıöşü]", metin)):
                normal[i] = ((x0, y0, x1, y1, harf[4].strip() + metin), buyuk)
                suslu.remove(harf)
                break


def harfleri_duzelt(metin: str) -> str:
    metin = unicodedata.normalize("NFC", metin).translate(HARF_DUZELT)
    for kural, tablo in BOZUK_YAZI_TIPLERI:
        if kural.search(metin):
            metin = metin.translate(tablo)
    return metin


def blok_temizle(metin: str) -> str:
    """Satır sonu tirelemesini ve satır sonlarındaki boşlukları temizler."""
    metin = re.sub(r"­[ \t]*\n\s*(?=[a-zçğıöşü])", BOLUNME, metin)        # yumuşak tire: mü-/hendislik
    metin = re.sub(r"­[ \t]*\n\s*", "", metin).replace("­", "")
    metin = re.sub(r"(?<=\w)-[ \t]*\n\s*(?:\d{1,3}\s+)?(?=[a-zçğıöşü])", BOLUNME, metin)   # kita-\nplar, pen- 2 cereden
    metin = re.sub(r"(?<=\w)(['’])[ \t]*\n\s*(?=[a-zçğıöşü])", r"\1", metin)                 # İzmir'\nde -> İzmir'de
    metin = re.sub(r"(?<=[A-ZÇĞİÖŞÜ])-[ \t]*\n\s*(?=[A-ZÇĞİÖŞÜ])", "", metin)     # STRA-\nTEJİ
    return re.sub(r"[ \t]*\n\s*", " ", metin).strip()


def blok_parcala(ham: str) -> list[str]:
    """Bir metin bloğunu paragraflara böler. Madde işaretli satırlar ve noktasız kısa liste satırları ayrı
    paragraf olur; yoksa sonraki satırın ilk kelimesi yanlışlıkla "cümle ortası" sayılırdı."""
    # Kalın görünsün diye iki kez basılmış şık harfleri PDF'ten "a.a." diye çıkar.
    ham = re.sub(r"(?<![^\W\d_])([a-zçğıöşüA-ZÇĞİÖŞÜ])\.\1\.", r"\1.", harfleri_duzelt(ham))
    satirlar = [s.strip() for s in ham.split("\n")]
    satirlar = [s for s in satirlar if s and not re.fullmatch(r"[\W_]+", s)]
    if not satirlar:
        return []
    en_uzun = max(map(len, satirlar))
    gruplar = [[satirlar[0]]]
    for satir in satirlar[1:]:
        onceki = gruplar[-1][-1]
        kisa_liste = (len(onceki) < max(en_uzun * 0.7, 45) and not onceki.endswith(("-", ",", "­"))
                      and not BITTI_RE.search(onceki) and satir[0].isupper())
        if MADDE_RE.match(satir) or kisa_liste:
            gruplar.append([satir])
        else:
            gruplar[-1].append(satir)
    # Madde işareti silinir. Küçük harfle başlayan maddelerde ("› istemediğimiz kişilere...") işaret bırakılır:
    # iki noktadan sonra gelen maddeler küçük harfle başlayabilir, "cümle küçük harfle başlamış" hatası verilmez.
    return [re.sub(rf"^[{MADDE_ISARETI}]\s*+(?![a-zçğıöşü])", "", blok_temizle("\n".join(g))) for g in gruplar]


def _harf_parcalarini_birlestir(parcalar, atilan=()) -> list:
    """Süslü başlıklarda harfler PDF'te tek tek ya da küçük gruplar hâlinde, hafif eğik ve dalgalı durur
    (O·Y·U·N DÜ·N·Y·A·S·I). Yan yana duran parçalar soldan sağa sırayla birleştirilir. Harf arası (kerning)
    boşluk sayılmaz; yalnızca bir boşluk genişliği kadar açıklık kelime arası sayılır.
    atilan: çok eğik olduğu için alınmayan harflerin kutuları (yay biçimli yazının parçaları)."""
    gruplar = []
    for x0, y0, x1, y1, metin, egik in sorted(parcalar, key=lambda p: p[0]):
        h = y1 - y0
        orta = (y0 + y1) / 2
        kisa = len(metin.strip()) <= 3
        for g in gruplar:
            aralik = x0 - g["x1"]
            if kisa and g["son_kisa"]:
                # Harf harf yazılmış süslü yazı: harfler üst üste binebilir, dalgalı ya da yay biçiminde dizilebilir.
                # Harf arası (kerning) boşluk sayılmaz; yalnızca bir boşluk genişliği kadar açıklık kelime arasıdır.
                uygun = abs(orta - g["orta"]) < h * (1.0 if len(metin.strip()) <= 2 else 0.5) and -0.4 * h <= aralik < 0.6 * h
                bosluk = aralik > 0.18 * h
            else:
                # Normal satır parçaları: yalnızca aynı hizada ve aralarında üst üste binme yoksa birleşir.
                uygun = abs(orta - g["orta"]) < h * 0.5 and -2 <= aralik < h
                # Eğik (dalgalı) süs yazısı parçaları arasında boşluk yoksa aynı kelimenin devamıdır: TAN + IYORUM.
                bosluk = aralik > 0.18 * h or not (egik or g["egik"])
            if uygun:
                bosluk = bosluk and not g["metin"].endswith(" ") and not metin.startswith(" ")
                g["metin"] += (" " if bosluk else "") + metin
                g.update(x1=max(x1, g["x1"]), y0=min(y0, g["y0"]), y1=max(y1, g["y1"]), orta=orta, n=g["n"] + 1,
                         egik=g["egik"] or egik, orta_son=orta, en_uzun=max(g["en_uzun"], len(metin.strip())), son_kisa=kisa)
                break
        else:
            gruplar.append({"x0": x0, "x1": x1, "y0": y0, "y1": y1, "orta": orta, "orta_ilk": orta, "orta_son": orta,
                            "metin": metin, "n": 1, "egik": egik, "en_uzun": len(metin.strip()), "son_kisa": kisa})
    # Kıvrım kıvrım dizilmiş yazı ("Lilly's lemon muffins" tekerlemesi): yanında eğik parçalar olan kısa ve eğik parça
    # yığını. Harflerin çoğu eğikse kalan düz parçalar tek başına kelime parçası olur ("oodl", "anca"); hepsi atılır.
    def kivrimli(g):
        h = g["y1"] - g["y0"]
        yakin = [p for p in parcalar if g["x0"] - 2 * h <= p[0] <= g["x1"] + 2 * h and abs((p[1] + p[3]) / 2 - g["orta"]) < 1.5 * h]
        return len(yakin) >= 6 and sum(p[5] for p in yakin) * 2 > len(yakin) and all(len(p[4].strip()) <= (8 if p[5] else 5) for p in yakin)
    kivrik = [g for g in gruplar if kivrimli(g)]
    gruplar = [g for g in gruplar if not any(g is k for k in kivrik)]
    # Yay biçiminde dizilmiş süs yazısı ("Materyalimi Seçiyorum") ve tek başına eğik uzun satır alınmaz.
    atilan = list(atilan)
    atilan += [(g["x0"], g["y0"], g["x1"], g["y1"]) for g in kivrik]
    kalan = []
    for g in gruplar:
        egim = abs(g["orta_son"] - g["orta_ilk"]) / max(1.0, g["x1"] - g["x0"])
        if egim > 0.2 or (g["egik"] and g["n"] == 1 and len(g["metin"].strip()) > 3):
            atilan.append((g["x0"], g["y0"], g["x1"], g["y1"]))
        else:
            kalan.append(g)
    satirlar = []
    for g in sorted(kalan, key=lambda g: g["x0"]):
        # Yayın düzleşen ucu ("…eçiyorum") tek başına düz görünür: harf harf yazılmışsa ve hemen solunda atılan bir
        # yay parçası varsa alınmaz. Normal satırlar (uzun parçalar) bu kurala girmez.
        if g["en_uzun"] <= 3 and yay_ucu_mu((g["x0"], g["y0"], g["x1"], g["y1"]), atilan):
            atilan.append((g["x0"], g["y0"], g["x1"], g["y1"]))
            continue
        suslu = g["n"] >= 3 and g["en_uzun"] <= 3
        satirlar.append((g["x0"], g["y0"], g["x1"], g["y1"], (SUSLU if suslu else "") + g["metin"]))
    return satirlar, atilan


def yay_ucu_mu(kutu, atilan) -> bool:
    """Kutunun hemen solunda, aynı yükseklik civarında atılmış bir yay parçası var mı?"""
    x0, y0, x1, y1 = kutu
    h = y1 - y0
    orta = (y0 + y1) / 2
    return any(-0.2 * h <= x0 - a1 <= 0.8 * h and abs((b0 + b1) / 2 - orta) < 1.5 * h for a0, b0, a1, b1 in atilan)


def vurgulu_kelimeler(span, vurgulu) -> None:
    """İtalik ya da kalın yazılmış kısa ifadelerdeki kelimeleri vurgulu kümesine ekler. Ders kitaplarında bilimsel
    adlar (Canis familiaris) italik, tanımı yapılan terimler (pürin, hif) kalın yazılır. Büyük harfli başlıklar ve
    uzun italik paragraflar alınmaz."""
    metin = span["text"].strip()
    if not metin or metin.isupper():
        return
    italik = span["flags"] & 2 or re.search(r"italic|oblique|-it$", span["font"], re.I)
    kalin = span["flags"] & 16 or re.search(r"bold|black|heavy", span["font"], re.I)
    kelimeler = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîû]+", metin)
    if (italik or kalin) and 0 < len(kelimeler) <= 4:
        vurgulu.update(k.replace("I", "ı").replace("İ", "i").lower() for k in kelimeler)


def yazi_tipi_say(span, tipler) -> None:
    """Yazı tipine göre harf sayısı, ş/ğ sayısı ve kelimeler (harfi_eksik_kelimeler için)."""
    t = tipler.setdefault(span["font"], [0, 0, set()])
    t[0] += sum(h.isalpha() for h in span["text"])
    t[1] += len(re.findall("[şğŞĞ]", span["text"]))
    if not t[1]:
        t[2].update(re.findall(r"[^\W\d_]+", span["text"].lower()))


def harfi_eksik_kelimeler(tipler) -> frozenset:
    """Bazı süslü yazı tipleri sayfada ş ve ğ gösterir ama PDF'e s ve g diye yazılmıştır ("yasamın kaynagı"). Uzunca bir
    metinde hiç ş ve ğ geçmiyorsa yazı tipi böyledir; o kelimelerdeki eksik işaret kitabın hatası değildir."""
    return frozenset().union(*(k for harf, isaretli, k in tipler.values() if harf >= 80 and not isaretli))


def ortulenleri_at(normal) -> None:
    """Başka bir yazının altında kalmış, sayfada görünmeyen eski metni atar: aynı yere sonradan başka yazı basılmıştır."""
    for i in range(len(normal) - 1, -1, -1):
        (x0, y0, x1, y1, metin), _ = normal[i]
        for (a0, b0, a1, b1, m), _ in normal[i + 1:]:              # kontur ve gölge için iki kez basılan yazı atılmaz
            a, b = metin.strip(), m.strip()
            if (len(a.split()) > 1 and len(b.split()) > 1 and a not in b and b not in a and abs((y0 + y1) - (b0 + b1)) < 0.4 * (y1 - y0) and abs((y1 - y0) - (b1 - b0)) < 0.4 * (y1 - y0)
                    and min(x1, a1) - max(x0, a0) > 0.7 * (x1 - x0)):
                del normal[i]
                break


def sayfa_bloklari(sayfa, etkinlik_atla=False, sayisal=False, vurgulu=None, devam=False,
                  sayac=None) -> tuple[list[str], bool, bool]:
    """Sayfanın metnini okuma sırasıyla verir. Her satır, hemen üstünde ve aynı yatay konumda olan satırın
    devamı sayılır; böylece yan yana sütunlar karışmaz. Dikey ve yay biçimli süs yazıları alınmaz.
    vurgulu verilirse sayfada italik ya da kalın yazılmış kelimeler bu kümeye eklenir.
    devam: önceki sayfadaki etkinlik sayfa sonuna kadar sürüyordu; bu sayfa onun devamıysa yeni konu başlığına
    kadar atlanır. sayac verilirse atlanan bölümlerdeki kelimeler sayac["atlanan"] sayısına eklenir.
    Döndürür: (metinler, sayfada atlanan etkinlik var mı, etkinlik sayfa sonunda sürüyor mu)."""
    bayrak = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_LIGATURES & ~pymupdf.TEXT_PRESERVE_IMAGES
    normal, suslu, gorulen, atilan = [], [], [], []
    for blok in sayfa.get_text("dict", flags=bayrak)["blocks"]:
        for l in blok.get("lines", []):
            # Bazı PDF'lerde kelimeler arasında bölünmez boşluk vardır; başlıklar tanınsın diye düz boşluğa çevrilir.
            metin = satir_metni(l["spans"]).replace("\xa0", " ")
            if vurgulu is not None:
                for s in l["spans"]:
                    vurgulu_kelimeler(s, vurgulu)
            if getattr(sayac, "yazi_tipleri", None) is not None:
                for s in l["spans"]:
                    yazi_tipi_say(s, sayac.yazi_tipleri)
            if not metin.strip():
                continue
            x0, y0, x1, y1 = l["bbox"]
            # Gölge ya da kontur için aynı yazı ikinci kez basılmışsa (birkaç nokta kaymış) bir kez alınır.
            if any(t == metin and abs(x0 - a) < 6 and abs(y0 - b) < 6 for t, a, b in gorulen):
                continue
            gorulen.append((metin, x0, y0))
            buyuk = max(s["size"] for s in l["spans"])
            # Süslü yazı tiplerinde büyük/küçük harf karışık çıkabilir (atatürk'ü TANImak): böyle yazılar büyük harfe
            # çevrilir. Düzgün yazılmış büyük puntolu metinlere (1. sınıf kitapları) dokunulmaz.
            if buyuk >= 14 and re.search(r"[a-zçğıöşü][A-ZÇĞİÖŞÜ]|[A-ZÇĞİÖŞÜ]{2}[a-zçğıöşü]", metin):
                metin = metin.replace("i", "İ").replace("ı", "I").upper()
            yatay = l["dir"][0] >= 0.9995 and abs(l["dir"][1]) <= 0.03
            if len(metin.strip()) > 3 and (yatay or buyuk < 14):
                # Normal metin satırı: yalnızca yatay olanlar alınır.
                if yatay:
                    normal.append(((x0, y0, x1, y1, metin), buyuk))
                else:
                    atilan.append(tuple(l["bbox"]))
                continue
            # Süslü yazı (büyük başlık ya da tek tek harfler): harfleri daha eğik durabilir; yay biçimli olanlar
            # sonra eğimden ayıklanır. Tek başına duran kısa rakamlar (sayfa ve dipnot numarası) alınmaz.
            if metin.strip().isdigit():
                continue
            sinir = 0.65 if len(metin.strip()) <= 2 else 0.45
            if l["dir"][0] < 0.75 or abs(l["dir"][1]) > sinir:
                atilan.append(tuple(l["bbox"]))
                continue
            suslu.append((x0, y0, x1, y1, metin, abs(l["dir"][1]) > 0.03))
    ortulenleri_at(normal)
    bas_harfi_ekle(normal, suslu)
    suslu_satirlar, atilan = _harf_parcalarini_birlestir(suslu, atilan)
    # Büyük puntolu yay biçimli başlığın son, düz kalan parçası ("…A STR ATEJİSİ") da alınmaz.
    duz = []
    for satir, buyuk in sorted(normal, key=lambda n: n[0][0]):
        if yay_ucu_mu(satir[:4], atilan) and (buyuk >= 14 or len(satir[4].strip()) <= 16):
            atilan.append(satir[:4])
        else:
            duz.append(satir)
    satirlar = duz + suslu_satirlar
    satirlar.sort(key=lambda s: (round(s[1]), s[0]))

    # Etkinlik başlığı varsa, başlığın olduğu yerden sayfa sonuna kadar olan metin alınmaz.
    # Aynı sayfada numaralı yeni bir konu başlığı gelirse (1.1.3. ...) oradan sonrası yine alınır.
    etkinlik_y, suruyor = None, False
    butun_satirlar = satirlar
    if etkinlik_atla:
        # Sözel kitaplarda yalnızca ölçme soruları sonraki sayfada da sürer: öteki etkinliklerden sonra okuma metni gelir.
        atliyor = (devam if devam and (sayisal or devam in ("olcme", "soru"))
                   and etkinlik_devami_mi(satirlar, sayfa.rect.height, devam == "olcme") else False)
        puntolar = sorted(b for (*_, m), b in normal for _ in range(len(m) // 10))
        orta = puntolar[len(puntolar) // 2] if puntolar else 0
        buyukler = {m for (*_, m), b in normal if orta and b >= orta * 1.18}
        irice = {m for (*_, m), b in normal if orta and b >= orta * 1.05}
        etkinlik_y = 0 if atliyor else None
        ust = sayfa.rect.height * 0.075                    # sayfa üstündeki ünite adı ("ŞİİR") soru bölümünü bitirmez
        hazirlik = any(re.fullmatch(r"hazırlık(?: vakti)?", tr_kucuk(s[4].strip())) for s in satirlar)
        olaylar = sorted([(s[1], False) for s in satirlar if not (atliyor == "soru" and s[1] < ust)
                          and (konu_basligi_mi(s[4], sayisal, s[4] in buyukler)
                               or not sayisal and s[1] >= ust and okuma_basligi_mi(s[4], s[4] in irice, hazirlik)
                               and not calisma_basligi_mi(s[4], sayisal))]
                         + [(s[1], "olcme" if OLCME_RE.search(tr_kucuk(s[4])) else
                             "soru" if not sayisal and soru_bolumu_mu(s[4]) else "etkinlik") for s in satirlar
                            if calisma_basligi_mi(s[4].strip(), sayisal)], key=lambda o: o[0])
        cercevede = set()                                        # çerçeveli etkinliğin satırları; yanındaki metin kalır
        for s in satirlar if not sayisal else ():
            kutu = etkinlik_kutusu(sayfa, s) if KUTU_ETKINLIGI_RE.search(tr_kucuk(s[4].replace(SUSLU, "").strip())) else None
            if kutu:
                ici = [t for t in satirlar if t is s or kutu.x0 - 3 <= (t[0] + t[2]) / 2 <= kutu.x1 + 3
                       and s[1] - 2 <= (t[1] + t[3]) / 2 <= kutu.y1 + 3]
                # "Düşünelim: Metinden yararlanarak soruyu cevaplayınız.": çerçeve yalnızca yönergedir, etkinlik altında sürer.
                if soru_bolumu_mu(s[4]) and any(re.search(r"\b(?:soru|etkinlik)\w* (?:cevaplay|yanıtlay|yap)", tr_kucuk(t[4]))
                                                for t in ici):
                    continue
                cercevede |= {id(t) for t in ici}
                olaylar = [o for o in olaylar if all(o[0] != t[1] for t in ici)]
        kalan = []
        for s in satirlar:
            if id(s) in cercevede:
                continue
            durum = next((d for y, d in reversed(olaylar) if s[1] >= y - 3), atliyor)
            if not durum:
                kalan.append(s)
        if cercevede:
            etkinlik_y = min(s[1] for s in satirlar if id(s) in cercevede)
        if olaylar:
            etkinlik_y = etkinlik_y if etkinlik_y is not None else next((y for y, d in olaylar if d), None)
            atliyor = olaylar[-1][1]
        satirlar, suruyor = kalan, atliyor
    if sayac is not None and len(satirlar) < len(butun_satirlar):
        kalan = {id(s) for s in satirlar}
        sayac["atlanan"] += kelime_say("\n".join(s[4] for s in butun_satirlar if id(s) not in kalan))

    parcalar = []
    # Sütun başları: aynı hizadan başlayan en az üç satır varsa orada bir sütun (ya da tablo sütunu) vardır.
    baslar = [(s[0], s[1]) for s in satirlar if len(s[4].strip()) > 3]

    def sutun_basi_mi(x, y):
        return sum(1 for a, b in baslar if abs(a - x) < 1.5 and abs(b - y) < 60) >= 3

    for x0, y0, x1, y1, metin in satirlar:
        yukseklik = y1 - y0
        if metin.startswith(SUSLU):                       # süslü başlık başka metne eklenmez
            parcalar.append({"ilk": (round(y0), x0), "x0": x0, "y0": y0, "x1": x1, "y1": y1, "metin": metin, "suslu": 1,
                             "satirlar": [], "tekrarlar": []})
            continue
        def alt_satir(p):
            # Satır aralığı dar kitaplarda satır kutuları üst üste biner; alt satır yine de üsttekinin altında başlar.
            return (y0 >= p["y0"] + yukseklik * 0.5
                    and -0.5 * yukseklik <= y0 - p["y1"] + yukseklik * 0.3 < yukseklik * 1.2
                    and min(x1, p["x1"]) - max(x0, p["x0"]) > 0.3 * min(x1 - x0, p["x1"] - p["x0"]))

        def ayni_satir(p):
            if not (abs(y0 - p["y0"]) < yukseklik * 0.5 and -2 <= x0 - p["x1"] < yukseklik):
                return False
            # Satır tireyle bitiyorsa kelime alt satırda sürer; sağdaki yazı başka bir sütundur. Sağdaki yazı bir
            # sütun hizasından başlıyorsa da (madde numarası olmayan bir yazının yanında) ayrı sütundur.
            son = p["metin"].rsplit("\n", 1)[-1].strip()
            return not (son.endswith(("-", "\xad")) and len(son) > 3) and not (
                x0 - p["x1"] > yukseklik * 0.2 and len(re.findall(r"[^\W\d_]{2,}", son)) >= 2 and sutun_basi_mi(x0, y0))

        adaylar = [p for p in reversed(parcalar) if not p.get("suslu")]
        # Üstteki satır tireyle bitiyorsa bu satır onun devamıdır; yanındaki başka bir sütuna eklenmez.
        tireli = next((p for p in adaylar if p["metin"].rstrip().endswith(("-", "­")) and alt_satir(p)), None)
        for p in ([tireli] if tireli else adaylar):
            ayni = ayni_satir(p)
            if ayni or alt_satir(p):
                tekrar = ayni_kelimeyle_mi(p["metin"], metin)
                if ayni:
                    hucre = x0 - p["x1"] > yukseklik * 0.35          # kelime arasından geniş boşluk: yan hücre
                    if hucre and tekrar:
                        p["metin"] = p["metin"].rstrip() + AYRI_YER
                    ust = p["satirlar"][-1]
                    ust.update(x1=x1, kelime=ust["kelime"] + len(metin.split()), harf=ust["harf"] + len(metin.strip()),
                               hucre=ust["hucre"] or hucre)
                else:
                    if tekrar:
                        p["tekrarlar"].append((len(p["metin"]), len(p["satirlar"]) - 1))
                    p["satirlar"].append(satir_bilgisi(x0, x1, metin))
                p["metin"] += (" " if ayni else "\n") + metin
                p.update(x0=min(x0, p["x0"]) if ayni else x0, y0=y0, x1=x1, y1=y1)
                break
        else:
            parcalar.append({"ilk": (round(y0), x0), "x0": x0, "y0": y0, "x1": x1, "y1": y1, "metin": metin,
                             "satirlar": [satir_bilgisi(x0, x1, metin)], "tekrarlar": []})
    parcalar.sort(key=lambda p: p["ilk"])
    return [ayri_yerleri_isaretle(p) if p["tekrarlar"] else p["metin"] for p in parcalar], etkinlik_y is not None, suruyor


def satir_bilgisi(x0, x1, metin) -> dict:
    return {"x0": x0, "x1": x1, "kelime": len(metin.split()), "harf": len(metin.strip()), "hucre": False}


def _yarim_kalmis(metin: str) -> bool:
    return not BITTI_RE.search(metin) and not metin.isupper()


def _acik_kalmis(metin: str) -> bool:
    """Tırnak ya da parantez açılmış ama kapanmamış mı? (sayfa düzeni yüzünden bölünmüş olabilir)"""
    tirnak = metin.count('"') % 2 or metin.count("“") > metin.count("”")
    return len(metin) < EN_FAZLA_BIRLESIK and (tirnak or metin.count("(") > metin.count(")"))


def paragraflari_birlestir(parcalar, yakin=False):
    """(sayfa, metin) parçalarından (sayfa, paragraf_no, metin) üretir. Bölünmüş cümleleri birleştirir:
    küçük harfle devam eden parça son yarım paragrafa, açık kalan tırnak/parantezin devamı öncekine eklenir.
    yakin (İngilizce kitaplar): parça yalnızca aynı ya da bir önceki sayfadaki uzunca bir paragrafa eklenir. Bu
    kitaplarda küçük harfle başlayan kelime kutuları ve tablolar çoktur; uzak bir sayfaya eklenmemelidir."""
    bekleyen, son_sayfa, par_no = [], None, 0
    for sayfa_no, metin in parcalar:
        if sayfa_no != son_sayfa:
            son_sayfa, par_no = sayfa_no, 0
            while len(bekleyen) > 12:
                yield tuple(bekleyen.pop(0))
        if len(metin.replace(AYRI_YER, "")) < 3 or metin.isdigit():                 # sayfa numarası gibi parçalar
            continue
        if re.match(r"[a-zçğıöşü]", metin):
            onceki = next((p for p in reversed(bekleyen) if _yarim_kalmis(p[2]) and SUSLU not in p[2]
                           and (not yakin or sayfa_no - p[0] <= 1 and len(p[2].split()) >= 6)), None)
            if onceki:
                if onceki[2].endswith("-") and onceki[2][-2:-1].isalpha():
                    onceki[2] = onceki[2][:-1] + BOLUNME + metin          # sayfa/sütun sonunda bölünen kelime
                elif onceki[2].endswith(("'", "’")):
                    onceki[2] += metin                                     # İzmir' + de
                else:
                    # Ayrı bir kutudan ya da sütundan gelen parça: ortak kelime iki kez yazılmış sayılmaz.
                    # "Nişastanın yapısı," + "ve tohumlarda": virgülle bağlaç da ayrı yerlerden gelmiştir.
                    ayri = ayni_kelimeyle_mi(onceki[2], metin) or (onceki[2].endswith(",") and re.match(r"(?:ve|veya)\b", metin))
                    # Türkçe kitaplarda her ek yeri işaretlenir: yarım kelimeyle başlayan parça ("ken-" / "disine")
                    # böylece yazım hatası sanılmaz.
                    onceki[2] += (AYRI_YER if ayri or not yakin else "") + " " + metin
                continue
        if bekleyen and _acik_kalmis(bekleyen[-1][2]) and not metin.startswith(SUSLU) and SUSLU not in bekleyen[-1][2]:
            bekleyen[-1][2] += (" / " if metin[0].isupper() else " ") + metin
            continue
        par_no += 1
        bekleyen.append([sayfa_no, par_no, metin])
    yield from map(tuple, bekleyen)


def pdf_parcalari(yol: str, ilerleme=None, etkinlik_atla=False, atlanan=None, sayisal=False, aralik=None,
                  vurgulu=None, sayac=None):
    """PDF'teki her metin parçasını (sayfa_no, metin) olarak verir. etkinlik_atla açıksa etkinlik bölümleri alınmaz
    ve bu sayfaların numaraları atlanan listesine eklenir. aralik=(ilk, son): yalnızca bu sayfalar okunur.
    vurgulu verilirse kitapta italik ya da kalın yazılmış kelimeler bu kümeye eklenir."""
    with pymupdf.open(yol) as belge:
        ilk, son = aralik or (1, belge.page_count)
        ilk, son = max(1, ilk), min(belge.page_count, son)
        toplam = max(1, son - ilk + 1)
        suruyor = False
        for sayfa_no in range(ilk, son + 1):
            sayfa = belge[sayfa_no - 1]
            bloklar, etkinlik_var, suruyor = sayfa_bloklari(sayfa, etkinlik_atla, sayisal, vurgulu, devam=suruyor,
                                                         sayac=sayac)
            metinler = [metin for blok in bloklar for metin in blok_parcala(blok)]
            if etkinlik_atla:                              # başlığı olmayan sorular, yönergeler, boşluklar ve şıklar
                metinler, sorular = sorulari_ayikla(metinler)
                etkinlik_var = etkinlik_var or bool(sorular)
                if sayac is not None:
                    sayac["atlanan"] += sum(map(kelime_say, sorular))
            if etkinlik_var and atlanan is not None:
                atlanan.append(sayfa_no)
            for metin in metinler:
                yield sayfa_no, metin
            okunan = sayfa_no - ilk + 1
            if ilerleme and (okunan % 5 == 0 or okunan == toplam):
                ilerleme(okunan, toplam)


def pdf_paragraflari(yol: str, ilerleme=None, etkinlik_atla=False, atlanan=None, sayisal=False, aralik=None,
                     vurgulu=None, sayac=None):
    """PDF'teki paragrafları (sayfa_no, paragraf_no, metin) olarak verir."""
    return paragraflari_birlestir(pdf_parcalari(yol, ilerleme, etkinlik_atla, atlanan, sayisal, aralik, vurgulu,
                                               sayac))


def metin_paragraflari(metin: str) -> list:
    """Yapıştırılan metni paragraflara böler (boş satır yeni paragraf demektir). Hepsi 1. sayfa sayılır."""
    parcalar = [(1, p) for blok in re.split(r"\n\s*\n", metin) for p in blok_parcala(blok)]
    return list(paragraflari_birlestir(parcalar))
