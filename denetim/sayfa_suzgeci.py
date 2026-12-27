"""
Bir bulgunun hata olup olmadığı bazen tek başına kelimeye bakınca anlaşılmaz, sayfanın bütününe bakmak gerekir:

  * Harita etiketleri:      üzerinde tek tek duran yer adları (Otrar, Mirbat, KEŞİŞKENT) sözlükte bulunmaz.
  * Eski metin alıntıları:  bir sayfada çok sayıda bilinmeyen kelime varsa sayfada şiir, eski mektup ya da eski Türkçe bir
                            eser vardır (kılgıl, deseng / unutduğum, gitdi). Bugünkü yazım kuralları uygulanmaz.
  * Yazı tipi eksikleri:    ş ve ğ harfini PDF'e s ve g diye yazan süslü yazı tipleri (yasamın kaynagı).
  * Üslup:                  şiirde art arda tekrarlar (geceden geceden, heceden heceden).

Ayrılan kelimeler sessizce silinmez: adlar "Ayrılan özel isimler", eski sözler "Terim sayılan kelimeler" kutusuna yazılır.
"""

import re
from collections import Counter, defaultdict

from .kelime import yazim_hatasina_benzer
from .metin import KELIME_RE, tr_kucuk
from .ingilizce import harf_farki

ISARETSIZ = str.maketrans("ıöüşçğâîû", "iouscgaiu")
ESKI_SINIR = 4                 # sayfada bu kadar farklı eski/bilinmeyen kelime varsa sayfada eski metin vardır
ESKI_ORAN = 0.6                # ... ve bilinmeyen kelimelerin çoğu bunlarsa (yanlışlarla dolu bir sayfa eski metin sayılmaz)
CEVIRI_YAZI_RE = re.compile(r"[a-zçğıöşüī][.:][a-zçğıöşüī]")                # tu.yma.s, lisa:ne
ETIKET_SINIR = 8               # bu kadar tek başına duran büyük harfli etiket varsa sayfada harita vardır
ESKI_YAZIM_RE = re.compile(r"[çfhkpsşt]d[aeıioöuü]|[bd]$|[ñŋ]")            # gitdi, unutduğum, kısıb, münferid


def sozlukte_yok_mu(b) -> bool:
    return b.kriter == "YAZIM" and bool(re.search(r"sözlükte (?:bulunamadı|yok)", b.aciklama))


def isaret_yanlisi_mi(b) -> bool:
    """Kelime ile önerisi arasında yalnızca Türkçe harf işareti farkı mı var? (onemli / önemli)"""
    sade = tr_kucuk(b.kelime).translate(ISARETSIZ)
    return any(tr_kucuk(o).translate(ISARETSIZ) == sade for o in b.oneri.split(", "))


def yanlisa_benzer_mi(b) -> bool:
    """Bilinen bir kelimenin bir harfi eksik, fazla ya da karışmış hâli mi? (öğrencilr, öğrenicler)
    Kısa kelimelerin her zaman bir harflik komşusu bulunur (yavuk / yavru); onlarda bu bir şey göstermez."""
    return len(b.kelime) >= 7 and any(yazim_hatasina_benzer(b.kelime, o) for o in b.oneri.split(", ") if o)


def belirgin_yanlis_mi(b) -> bool:
    """Uzun bir kelimede tek harflik fark: gelişimesine / gelişmesine. Eski söz ya da terim değil, yazım yanlışıdır."""
    k = tr_kucuk(b.kelime)
    return len(k) >= 9 and not ESKI_YAZIM_RE.search(k) and any(
        harf_farki(k, tr_kucuk(o)) == 1 for o in b.oneri.split(", "))


def _etiket_mi(metin: str) -> bool:
    """Cümle değil, tek başına duran ad: "Otrar", "TURFAL DAĞLARI", "Koço,Hoço" """
    kelimeler = [k for k in KELIME_RE.findall(metin) if len(k) > 2]
    return 0 < len(kelimeler) <= 3 and all(k[0].isupper() for k in kelimeler) and not re.search(r"[.!?:]\s*$", metin)


def sayfaya_gore_ayir(bulgular, paragraflar, eksik_harfli=frozenset(), sozel=True):
    """Döndürür: (kalan bulgular, eski sözler sayacı, özel adlar sayacı)."""
    metinler, etiket_sayisi, haritali = {}, Counter(), set()
    for sayfa, no, metin in paragraflar:
        metinler[sayfa, no] = metin
        etiket_sayisi[sayfa] += _etiket_mi(metin)
        if re.search(r"\bHarita(?:\s|\b)", metin):
            haritali.add(sayfa)
    harita_sozu = set(haritali)                    # "Harita 2.6" yazan sayfa; öbürü şema da olabilir (Başcık / Başçık)
    haritali |= {s for s, n in etiket_sayisi.items() if n >= ETIKET_SINIR}

    eski, bilinmeyen, ceviri, tekrar = (defaultdict(set) for _ in range(4))
    for b in bulgular:
        if sozlukte_yok_mu(b) and b.kelime.islower():
            bilinmeyen[b.sayfa].add(b.kelime)
            if ESKI_YAZIM_RE.search(b.kelime) or not isaret_yanlisi_mi(b) and not yanlisa_benzer_mi(b):
                eski[b.sayfa].add(b.kelime)                                      # öğrencilr eski söz değil, yanlıştır
        elif b.kriter == "NOKTALAMA" and CEVIRI_YAZI_RE.search(b.kelime):
            ceviri[b.sayfa].add(b.kelime)
        elif "iki kez yazılmış" in b.aciklama:
            tekrar[b.sayfa].add(tr_kucuk(b.kelime).split()[0])
    eski_sayfalar = {b.sayfa for b in bulgular if sozel and (
        len(ceviri[b.sayfa]) >= ESKI_SINIR
        or len(eski[b.sayfa]) >= max(ESKI_SINIR, ESKI_ORAN * len(bilinmeyen[b.sayfa])))}

    def uyakli(sayfa, kelime):
        """Şiirde tekrarlar uyaklıdır: geceden geceden, heceden heceden, niceden niceden."""
        return sum(k[-4:] == tr_kucuk(kelime)[-4:] for k in tekrar[sayfa] if len(k) > 5) >= 3

    butun = "\n".join(metinler.values())

    def ad_olarak_geciyor(kelime):
        """Basmılların: çoğul bir halk adı, kitabın başka yerinde cümle ortasında da büyük harfle geçiyor (Basmıl).
        Sabar: tekili burada, çoğulu (Sabarlar) kitabın başka yerinde geçiyor."""
        if len(kelime) <= 7 and len(re.findall(rf"[a-zçğıöşü,] {re.escape(kelime)}l[ae]r", butun)) >= 2:
            return True
        kok = re.match(r"([A-ZÇĞİÖŞÜ][a-zçğıöşü]{3,}?)l[ae]r", kelime)
        return bool(kok) and bool(re.search(rf"[a-zçğıöşü,] {kok.group(1)}", butun))

    kalan, sozler, adlar = [], Counter(), Counter()
    for b in bulgular:
        metin = metinler.get((b.sayfa, b.paragraf), "")
        if b.kriter == "YAZIM" and tr_kucuk(b.kelime) in eksik_harfli and isaret_yanlisi_mi(b):
            continue
        if sozlukte_yok_mu(b):
            haritada, etiket = b.sayfa in haritali, _etiket_mi(metin)
            if b.kelime[0].isupper() and (etiket and haritada and not belirgin_yanlis_mi(b)
                                          and (b.sayfa in harita_sozu or not isaret_yanlisi_mi(b)) or haritada and b.kelime.isupper()
                                          or etiket and len(b.kelime) < 8 and not isaret_yanlisi_mi(b)
                                          or ad_olarak_geciyor(b.kelime)):
                adlar[b.kelime] += 1
                continue
            # Harita adının bölünmüş parçası: "Can daro" (Candaroğulları), "Vizig ot lar" (Vizigotlar)
            if haritada and re.fullmatch(r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?: [a-zçğıöşü]{2,4}){1,2}", metin.strip()) and len(b.kelime) <= 5:
                adlar[metin.strip()] += 1
                continue
            if (b.sayfa in eski_sayfalar or re.search("[ñŋḍūǖ]", metin)) and (
                    len(eski[b.sayfa]) >= 2 * ESKI_SINIR or not belirgin_yanlis_mi(b)):
                sozler[b.kelime] += 1
                continue
        if b.sayfa in eski_sayfalar and CEVIRI_YAZI_RE.search(b.kelime):
            continue                                                              # çeviri yazı: tu.yma.s, lisa:ne
        if "iki kez yazılmış" in b.aciklama and uyakli(b.sayfa, b.kelime):
            continue                                                              # şiirde tekrar
        kalan.append(b)
    return kalan, sozler, adlar
