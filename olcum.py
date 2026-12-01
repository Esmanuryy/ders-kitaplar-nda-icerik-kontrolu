#!/usr/bin/env python3
"""
Doğruluk ölçümü: programın hataların ne kadarını bulduğunu ve ne kadar yanlış alarm verdiğini ölçer.

    py -3.12 olcum.py

Hatasız bir metne (testler/olcum_metni.txt) türü ve yeri bilinen hatalar yerleştirilir, sonra program çalıştırılır:
  * Yakalama oranı: yerleştirilen hataların yüzde kaçı bulundu
  * İsabet oranı:   programın gösterdiği bulguların yüzde kaçı gerçekten yerleştirilen hataydı
Ölçüm hem yapıştırılan metin hem PDF üzerinden yapılır. TDK kullanılmaz; sonuç her çalıştırmada aynıdır.
Sonuçlar testler/olcum_sonucu.md dosyasına yazılır.
"""

import random
import re
import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import pymupdf  # noqa: E402

from denetim import Denetleyici  # noqa: E402
from denetim.metin import tr_kucuk  # noqa: E402

KLASOR = Path(__file__).resolve().parent
METIN = (KLASOR / "testler" / "olcum_metni.txt").read_text(encoding="utf-8").split("\n")
CUMLELER = [c.strip() for c in METIN if c.strip()]
KELIME = re.compile(r"(?<![\wçğıöşüÇĞİÖŞÜ’'])[a-zçğıöşü]{6,}(?![\wçğıöşü’'])")
TR_ASCII = {"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"}
OZEL = ["Ankara", "Türkiye", "İstanbul", "Atatürk", "Samsun", "Anadolu"]


def kelime_sec(r, cumle, kosul=lambda k: True):
    adaylar = [m for m in KELIME.finditer(cumle) if m.start() > 0 and kosul(m.group())]
    return r.choice(adaylar) if adaylar else None


def harf_eksik(r, c):
    m = kelime_sec(r, c)
    if not m:
        return None
    k = m.group()
    i = r.randrange(2, len(k) - 1)
    yeni = k[:i] + k[i + 1:]
    return c[:m.start()] + yeni + c[m.end():], yeni, "YAZIM"


def harf_takasi(r, c):
    m = kelime_sec(r, c)
    if not m:
        return None
    k = m.group()
    adaylar = [i for i in range(2, len(k) - 2) if k[i] != k[i + 1]]
    if not adaylar:
        return None
    i = r.choice(adaylar)
    yeni = k[:i] + k[i + 1] + k[i] + k[i + 2:]
    return c[:m.start()] + yeni + c[m.end():], yeni, "YAZIM"


def turkce_karakter(r, c):
    m = kelime_sec(r, c, lambda k: any(h in k for h in TR_ASCII))
    if not m:
        return None
    k = m.group()
    i = r.choice([i for i, h in enumerate(k) if h in TR_ASCII])
    yeni = k[:i] + TR_ASCII[k[i]] + k[i + 1:]
    return c[:m.start()] + yeni + c[m.end():], yeni, "YAZIM"


def ozel_isim_kucuk(r, c):
    adaylar = [m for ad in OZEL for m in re.finditer(rf"\b{ad}", c) if m.start() > 0]
    if not adaylar:
        return None
    m = r.choice(adaylar)
    yeni = tr_kucuk(m.group())
    return c[:m.start()] + yeni + c[m.end():], yeni, "YAZIM"


def virgulden_sonra_bosluk_yok(r, c):
    adaylar = [m for m in re.finditer(r", ", c)]
    if not adaylar:
        return None
    m = r.choice(adaylar)
    sonra = re.match(r"\S+", c[m.end():]).group()
    return c[:m.start()] + "," + c[m.end():], "," + sonra[:3], "NOKTALAMA"


def virgulden_once_bosluk(r, c):
    adaylar = [m for m in re.finditer(r", ", c)]
    if not adaylar:
        return None
    m = r.choice(adaylar)
    return c[:m.start()] + " ," + c[m.end():], " ,", "NOKTALAMA"


def kelime_tekrari(r, c):
    m = kelime_sec(r, c)
    if not m:
        return None
    return c[:m.end()] + " " + m.group() + c[m.end():], m.group() + " " + m.group(), "NOKTALAMA"


def cift_nokta(r, c):
    if not c.endswith("."):
        return None
    return c + ".", "..", "NOKTALAMA"


def nokta_sonrasi_bosluk_yok(r, c):
    # İki cümle birleştirilir ve noktadan sonraki boşluk silinir: "geliştirir.Öğrenciler"
    sonraki = CUMLELER[(CUMLELER.index(c) + 1) % len(CUMLELER)]
    if not c.endswith("."):
        return None
    ilk = re.match(r"\S+", sonraki).group()
    return c + sonraki, "." + ilk[:3], "NOKTALAMA"


TURLER = [
    ("Harf eksik (öğrencilr)", harf_eksik),
    ("İki harfin yeri değişmiş (öğrenicler)", harf_takasi),
    ("Türkçe karakter yok (ogrenciler)", turkce_karakter),
    ("Özel isim küçük harfle (ankara)", ozel_isim_kucuk),
    ("Virgülden sonra boşluk yok (kalem,silgi)", virgulden_sonra_bosluk_yok),
    ("Virgülden önce boşluk (kalem ,silgi)", virgulden_once_bosluk),
    ("Noktadan sonra boşluk yok (gitti.Sonra)", nokta_sonrasi_bosluk_yok),
    ("Kelime tekrarı (okula okula)", kelime_tekrari),
    ("Çift nokta (bitti..)", cift_nokta),
]


def eslesir(bulgu, hedef, kriter) -> bool:
    if bulgu.kriter != kriter:
        return False
    a, h = tr_kucuk(bulgu.kelime), tr_kucuk(hedef)
    return h.strip() in a or a in h or h in tr_kucuk(bulgu.baglam) and kriter == "NOKTALAMA" and h.strip() in a + " "


def ornekler_uret(tohum=42):
    """Her hata türü için her cümleye bir hata yerleştirir: [(tür, cümle, hedef, kriter)]"""
    r = random.Random(tohum)
    sonuc = []
    for ad, islem in TURLER:
        for c in CUMLELER:
            u = islem(r, c)
            if u:
                sonuc.append((ad, *u))
    return sonuc


def pdf_yap(cumleler, yol):
    belge = pymupdf.open()
    yazi = "C:/Windows/Fonts/arial.ttf" if Path("C:/Windows/Fonts/arial.ttf").exists() else None
    sayfa, y = None, 0
    for c in cumleler:
        if sayfa is None or y > 760:
            sayfa = belge.new_page()
            if yazi:
                sayfa.insert_font(fontname="tr", fontfile=yazi)
            y = 60
        alan = pymupdf.Rect(50, y, 545, y + 60)
        sayfa.insert_textbox(alan, c, fontname="tr" if yazi else "helv", fontsize=10.5)
        y += 62
    belge.save(yol)
    belge.close()


def olc(denetleyici, ornekler, pdf: bool):
    """Her tür için (bulunan, yerleştirilen, yanlış alarm) sayar."""
    sayac = {ad: [0, 0, 0] for ad, _ in TURLER}
    with tempfile.TemporaryDirectory() as gecici:
        for ad, _ in TURLER:
            grup = [o for o in ornekler if o[0] == ad]
            if not grup:
                continue
            if pdf:
                yol = Path(gecici) / "olcum.pdf"
                pdf_yap([o[1] for o in grup], yol)
                bulgular = denetleyici.pdf_denetle(yol, tdk_kullan=False, etkinlik_atla=False).bulgular
            else:
                bulgular = denetleyici.metin_denetle("\n\n".join(o[1] for o in grup), False).bulgular
            hedefler = [(o[2], o[3]) for o in grup]
            bulunan = sum(1 for h, k in hedefler if any(eslesir(b, h, k) for b in bulgular))
            yanlis = sum(b.adet for b in bulgular if not any(eslesir(b, h, k) for h, k in hedefler))
            sayac[ad] = [bulunan, len(grup), yanlis]
    return sayac


def yuzde(a, b):
    return f"%{100 * a / b:.0f}" if b else "-"


def tablo(baslik, sayac):
    satirlar = [f"### {baslik}", "", "| Hata türü | Yerleştirilen | Bulunan | Yakalama | Yanlış alarm |", "|---|---|---|---|---|"]
    tb = tt = ty = 0
    for ad, (b, t, y) in sayac.items():
        if t:
            satirlar.append(f"| {ad} | {t} | {b} | {yuzde(b, t)} | {y} |")
            tb, tt, ty = tb + b, tt + t, ty + y
    satirlar.append(f"| **Toplam** | **{tt}** | **{tb}** | **{yuzde(tb, tt)}** | **{ty}** |")
    satirlar += ["", f"Yakalama oranı **{yuzde(tb, tt)}**, isabet oranı **{yuzde(tb, tb + ty)}** "
                     f"(gösterilen {tb + ty} bulgunun {tb} tanesi gerçek hata).", ""]
    return "\n".join(satirlar), (tb, tt, ty)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print("Sözlükler yükleniyor…")
    d = Denetleyici()
    temiz = d.metin_denetle("\n\n".join(CUMLELER), False).bulgular
    ornekler = ornekler_uret()
    metin_t, metin_s = tablo("Yapıştırılan metin", olc(d, ornekler, pdf=False))
    pdf_t, pdf_s = tablo("PDF", olc(d, ornekler, pdf=True))
    rapor = "\n".join([
        "# Doğruluk ölçümü", "",
        f"Hatasız {len(CUMLELER)} cümlelik metne ({sum(len(c.split()) for c in CUMLELER)} kelime) türü ve yeri bilinen "
        f"{len(ornekler)} hata tek tek yerleştirildi. TDK kullanılmadı. Hatasız metinde yanlış alarm: **{len(temiz)}**.", "",
        "- **Yakalama oranı:** yerleştirilen hataların yüzde kaçı bulundu.",
        "- **İsabet oranı:** programın gösterdiği bulguların yüzde kaçı gerçekten hataydı.", "",
        metin_t, pdf_t,
        "PDF'te sayfa ve sütun yüzünden güvenilir olmayan bazı kurallar uygulanmadığı için (cümle başı büyük harf, "
        "kapanmamış tırnak gibi) PDF sonuçları yapıştırılan metinden biraz farklı olabilir.", "",
        "Yeniden ölçmek için: `py -3.12 olcum.py`",
    ])
    (KLASOR / "testler" / "olcum_sonucu.md").write_text(rapor + "\n", encoding="utf-8")
    print(rapor)


if __name__ == "__main__":
    main()
