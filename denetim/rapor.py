"""Bulgu kaydı, tekrar eden bulguların birleştirilmesi ve CSV / HTML rapor."""

import csv
import html
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from .degerlendirme import degerlendir, sayi_yaz
from .metin import sayfa_listesi, tr_kucuk
from .pdf import KITAP_TURLERI as TUR_ADLARI

KRITER_ADLARI = {"ARGO": "Argo / uygunsuz", "YAZIM": "Yazım", "NOKTALAMA": "Noktalama"}
TERIM_NOTU = "<br><small>(terim olabilir)</small>"


@dataclass
class Bulgu:
    sayfa: int
    paragraf: int
    kriter: str          # ARGO / YAZIM / NOKTALAMA
    kelime: str          # sorunlu kelime ya da ifade
    aciklama: str
    oneri: str
    baglam: str          # sorunlu yerin çevresindeki metin
    adet: int = 1        # aynı bulgu kaç kez geçti
    sayfalar: str = ""   # geçtiği sayfalar
    terim: str = ""      # boş değilse: bu kelime bilimsel ad ya da terim olabilir (nedeni yazılır)


def bulgulari_birlestir(bulgular) -> list[Bulgu]:
    """Aynı kelime bir kez listelenir; kaç kez ve hangi sayfalarda geçtiği yazılır.
    Noktalama hataları her yerde ayrı düzeltildiği için yalnızca birebir aynı olanlar birleştirilir."""
    gruplar = {}
    for b in bulgular:
        anahtar = (b.kriter, tr_kucuk(b.kelime)) if b.kriter != "NOKTALAMA" else (b.kriter, b.aciklama, b.kelime, b.baglam)
        gruplar.setdefault(anahtar, []).append(b)
    sonuc = []
    for grup in gruplar.values():
        ilk = grup[0]
        sayfalar = dict.fromkeys(b.sayfa for b in grup)
        sonuc.append(Bulgu(ilk.sayfa, ilk.paragraf, ilk.kriter, ilk.kelime, ilk.aciklama, ilk.oneri, ilk.baglam,
                           len(grup), ", ".join(map(str, sayfalar))))
    return sonuc


def csv_yaz(bulgular, yol):
    with open(yol, "w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: Excel Türkçe karakterleri doğru açar
        yazici = csv.DictWriter(f, fieldnames=[a.name for a in fields(Bulgu)])
        yazici.writeheader()
        yazici.writerows(asdict(b) for b in bulgular)


def html_yaz(sonuc, yol):
    """Yazdırılabilir, tek dosyalık HTML rapor."""
    e = html.escape
    satirlar = "".join(
        f"<tr class='{b.kriter.lower()}'><td>{b.sayfa}</td><td>{KRITER_ADLARI[b.kriter]}</td><td><b>{e(b.kelime)}</b>{TERIM_NOTU if b.terim else ""}</td>"
        f"<td>{e(b.aciklama)}</td><td>{e(b.oneri)}</td><td>{b.adet}</td><td>{e(b.sayfalar)}</td><td>{e(b.baglam)}</td></tr>"
        for b in sonuc.bulgular)
    sayilar = " · ".join(f"{KRITER_ADLARI[k]}: {v}" for k, v in sonuc.sayilar().items())
    ozel = ", ".join(f"{e(a)} ({n})" for a, n in sonuc.ozel_adlar.most_common()) or "yok"
    terimler = ", ".join(f"{e(a)} ({n})" for a, n in sonuc.terimler.most_common()) or "yok"
    okunamayan = ", ".join(map(str, sonuc.okunamayan_sayfalar)) or "yok"
    etkinlik = sayfa_listesi(sonuc.etkinlik_sayfalari) or "yok"
    d = degerlendir(sonuc)
    turler = " · ".join(f"{KRITER_ADLARI[k]}: {sayi_yaz(v['binde'])}" for k, v in d["turler"].items())
    degerlendirme = (
        f"<div class='deg'><p class='deg-ust'><span class='rozet {d['seviye']}'>{e(d['seviye_adi'])}</span> "
        f"Kalite puanı: <b>{d['puan']} / 100</b></p>"
        f"<p>{e(d['yorum'])}</p>"
        f"<p><b>Hata oranı:</b> 1000 kelimede {sayi_yaz(d['binde'])} hata (taranan {sayi_yaz(d['kelime'])} kelimede "
        f"{sayi_yaz(d['hata'])} yer) · hatasız kelime oranı %{sayi_yaz(d['dogru_yuzde'])} · "
        f"sayfa başına {sayi_yaz(d['sayfa_basina'])} hata</p>"
        f"<p><b>Taranan / tüm kelimeler:</b> {sayi_yaz(d['kelime'])} / {sayi_yaz(d['toplam_kelime'])}</p>"
        f"<p><b>Türlere göre (1000 kelimede):</b> {turler}</p>"
        + "".join(f"<p>{e(u)}</p>" for u in d["uyarilar"])
        + f"<p class='not'>{e(d['not'])}</p></div>")
    Path(yol).write_text(f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Denetim Raporu</title>
<style>
body{{font-family:Arial,sans-serif;margin:28px;color:#1c1c1c}}h1{{font-size:22px;margin:0 0 4px;border-top:6px solid #dc0d15;padding-top:14px}}
p{{margin:4px 0;font-size:14px}}table{{border-collapse:collapse;width:100%;margin-top:16px}}
td,th{{border:1px solid #d9d9d9;padding:6px 8px;font-size:13px;vertical-align:top;text-align:left}}th{{background:#dc0d15;color:#fff}}
tr.argo td:nth-child(2){{color:#b30a11;font-weight:bold}}h2{{font-size:17px;margin:18px 0 6px}}
.deg{{border:1px solid #d9d9d9;border-radius:6px;padding:10px 14px}}.deg p{{margin:5px 0}}.deg .not{{color:#666;font-size:12px}}
.rozet{{display:inline-block;padding:2px 10px;border-radius:12px;color:#fff;font-weight:bold;background:#555;margin-right:8px}}
.rozet.temiz,.rozet.cok_iyi{{background:#1b6a3b}}.rozet.iyi{{background:#2d6a8a}}.rozet.orta{{background:#8a5300}}.rozet.zayif{{background:#b40a11}}tr.yazim td:nth-child(2){{color:#8a5300;font-weight:bold}}
@media print{{body{{margin:0}}th{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style></head><body>
<h1>Ders Kitabı Denetim Raporu</h1>
<p><b>Dosya:</b> {e(sonuc.dosya_adi)} — {sonuc.sayfa_sayisi} sayfa, {sonuc.paragraf_sayisi} paragraf</p>
<p><b>Kitap türü:</b> {TUR_ADLARI[getattr(sonuc, "kitap_turu", "sozel")]}</p>
<p><b>Bulgu:</b> {len(sonuc.bulgular)} ({sayilar})</p>
<h2>Değerlendirme</h2>
{degerlendirme}
<p><b>Ayrılan özel isimler (hata sayılmadı):</b> {ozel}</p>
<p><b>Terim sayılan kelimeler (hata sayılmadı):</b> {terimler}</p>
<p><b>Etkinlik ve çalışma bölümü atlanan sayfalar:</b> {etkinlik}</p>
<p><b>Metni okunamayan sayfalar (denetlenmedi):</b> {okunamayan}</p>
<table><tr><th>Sayfa</th><th>Tür</th><th>Kelime</th><th>Açıklama</th><th>Öneri</th><th>Tekrar</th><th>Geçtiği sayfalar</th><th>Bağlam</th></tr>
{satirlar}</table></body></html>""", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------
# PDF rapor
YAZI_TIPI_YERLERI = [Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts")]
YAZI_TIPLERI = [("arial.ttf", "arialbd.ttf"), ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"), ("Arial.ttf", "Arial Bold.ttf")]


def _yazi_tipi():
    """Türkçe harfleri olan bir yazı tipi bulur: (klasör, normal, kalın)."""
    for klasor in YAZI_TIPI_YERLERI:
        for normal, kalin in YAZI_TIPLERI:
            if (klasor / normal).exists() and (klasor / kalin).exists():
                return klasor, normal, kalin
    raise FileNotFoundError("PDF rapor için Türkçe harfli bir yazı tipi bulunamadı.")


def pdf_yaz(sonuc, yol, tarih=""):
    """Kapak bilgileri, değerlendirme ve hata tablosu olan, sayfa numaralı PDF rapor."""
    import pymupdf

    e = html.escape
    klasor, normal, kalin = _yazi_tipi()
    d = degerlendir(sonuc)
    renk = {"temiz": "#1a6a3a", "cok_iyi": "#1a6a3a", "iyi": "#2d6a8a", "orta": "#8a5300", "zayif": "#b30910"}[d["seviye"]]
    tur = TUR_ADLARI[getattr(sonuc, "kitap_turu", "sozel")]
    turler = "".join(
        f"<tr><td>{KRITER_ADLARI[k]}</td><td class='sag'>{v['hata']}</td><td class='sag'>{sayi_yaz(v['binde'])}</td></tr>"
        for k, v in d["turler"].items())
    satirlar = "".join(
        f"<tr><td class='sag'>{b.sayfa}</td><td>{KRITER_ADLARI[b.kriter]}</td><td><b>{e(b.kelime)}</b>{TERIM_NOTU if b.terim else ""}</td>"
        f"<td>{e(b.aciklama)}</td><td>{e(b.oneri)}</td><td class='sag'>{b.adet}</td></tr>"
        for b in sorted(sonuc.bulgular, key=lambda b: (b.sayfa, b.paragraf)))
    uyarilar = "".join(f"<li>{e(u)}</li>" for u in d["uyarilar"])
    govde = f"""
<p class="etiket">DERS KİTABI DENETİM RAPORU</p>
<h1>{e(sonuc.dosya_adi)}</h1>
<p class="bilgi">{tur} · {sonuc.sayfa_sayisi} sayfa · {sonuc.paragraf_sayisi} paragraf · taranan / tüm kelimeler: {sayi_yaz(d['kelime'])} / {sayi_yaz(d['toplam_kelime'])}{(' · ' + e(tarih)) if tarih else ''}</p>

<table class="kutu"><tr>
<td class="puan"><p class="puan-sayi" style="color:{renk}">{d['puan']}</p><p class="puan-alt">/ 100</p>
<p class="seviye" style="background-color:{renk}">{e(d['seviye_adi'])}</p></td>
<td class="deg"><p><b>Değerlendirme:</b> {e(d['yorum'])}</p>
<p>1000 kelimede <b>{sayi_yaz(d['binde'])}</b> hata · hatasız kelime oranı <b>%{sayi_yaz(d['dogru_yuzde'])}</b> ·
sayfa başına <b>{sayi_yaz(d['sayfa_basina'])}</b> hata</p>
<table class="kucuk"><tr><th>Hata türü</th><th class="sag">Yer</th><th class="sag">1000 kelimede</th></tr>{turler}</table>
{('<ul>' + uyarilar + '</ul>') if uyarilar else ''}
</td></tr></table>
<p class="not">{e(d['not'])}</p>

<h2>Bulgular ({len(sonuc.bulgular)})</h2>
{('<table class="liste"><tr><th class="sag">Sayfa</th><th>Tür</th><th>Kelime</th><th>Neden hata?</th><th>Doğrusu / öneri</th><th class="sag">Kez</th></tr>' + satirlar + '</table>') if satirlar else '<p>Hata bulunamadı.</p>'}
{('<p class="not">Terim sayılan kelimeler (hata sayılmadı): ' + e(", ".join(sonuc.terimler)) + '</p>') if sonuc.terimler else ''}
"""
    css = f"""
@font-face {{ font-family: rapor; src: url({normal}); }}
@font-face {{ font-family: rapor; font-weight: bold; src: url({kalin}); }}
* {{ font-family: rapor; }}
body {{ font-size: 9.5pt; color: #17191d; }}
.etiket {{ color: #dc0d15; font-size: 8pt; font-weight: bold; margin: 0; }}
h1 {{ font-size: 17pt; margin: 2pt 0 2pt 0; }}
h2 {{ font-size: 12.5pt; margin: 16pt 0 6pt 0; }}
.bilgi {{ color: #5b616b; margin: 0 0 10pt 0; }}
table {{ border-collapse: collapse; width: 100%; }}
.kutu td {{ border: 1px solid #e4e6ea; padding: 8pt; vertical-align: top; }}
.puan {{ width: 95pt; text-align: center; }}
.puan-sayi {{ font-size: 30pt; font-weight: bold; margin: 0; }}
.puan-alt {{ color: #8b919a; margin: 0 0 4pt 0; }}
.seviye {{ color: #ffffff; font-weight: bold; padding: 2pt 6pt; margin: 0; }}
.deg p {{ margin: 0 0 5pt 0; }}
.kucuk th, .kucuk td {{ border: 1px solid #e4e6ea; padding: 2pt 5pt; font-size: 8.5pt; }}
.kucuk th {{ background-color: #f5f6f8; text-align: left; }}
.liste th {{ background-color: #dc0d15; color: #ffffff; text-align: left; padding: 4pt; font-size: 8.5pt; }}
.liste td {{ border-bottom: 1px solid #e4e6ea; padding: 4pt; font-size: 8.5pt; vertical-align: top; }}
.sag {{ text-align: right; }}
.not {{ color: #8b919a; font-size: 7.5pt; margin-top: 6pt; }}
ul {{ margin: 0; padding-left: 12pt; }}
"""
    hikaye = pymupdf.Story(html=govde, user_css=css, archive=pymupdf.Archive(str(klasor)))
    import io
    bellek = io.BytesIO()
    yazici = pymupdf.DocumentWriter(bellek)
    alan = pymupdf.paper_rect("a4")
    icerik = alan + (42, 48, -42, -48)
    devam = True
    while devam:
        cihaz = yazici.begin_page(alan)
        devam, _ = hikaye.place(icerik)
        hikaye.draw(cihaz)
        yazici.end_page()
    yazici.close()
    # Her sayfaya üst çizgi, altbilgi ve sayfa numarası
    belge = pymupdf.open("pdf", bellek.getvalue())
    yazi = str(klasor / normal)
    for i, sayfa in enumerate(belge, start=1):
        sayfa.draw_rect(pymupdf.Rect(0, 0, alan.width, 5), color=None, fill=(220 / 255, 13 / 255, 21 / 255))
        sayfa.insert_font(fontname="rapor", fontfile=yazi)
        sayfa.insert_text((42, alan.height - 24), "Ders Kitabı Denetleyici · " + sonuc.dosya_adi[:70], fontname="rapor",
                          fontsize=7.5, color=(.55, .57, .6))
        sayfa.insert_text((alan.width - 90, alan.height - 24), f"Sayfa {i} / {belge.page_count}", fontname="rapor",
                          fontsize=7.5, color=(.55, .57, .6))
    belge.subset_fonts()                                  # yalnızca kullanılan harfler gömülür: dosya küçük olur
    belge.save(str(yol), garbage=3, deflate=True)
    belge.close()
