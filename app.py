"""
Ders Kitabı Denetleyici - web sitesi

Çalıştırma:  Siteyi Ac.bat dosyasına çift tıklayın  ya da  py -3.12 app.py
Adres:       http://127.0.0.1:5000

En büyük PDF boyutu 500 MB'dır. Değiştirmek için (PowerShell):  $env:DENETLEYICI_MAX_MB = "1000"
"""

import atexit
import json
import os
import re
import shutil
import tempfile
import threading
import time
import traceback
import uuid
from collections import OrderedDict
from dataclasses import asdict
from types import SimpleNamespace
from pathlib import Path

import pymupdf
from flask import Flask, abort, jsonify, render_template, request, send_file

from denetim import Denetleyici, csv_yaz, degerlendir, html_yaz
from denetim.rapor import pdf_yaz
from denetim.karsilastirma import karsilastir
from denetim.pdf import KITAP_TURLERI

MAX_PDF_MB = int(os.environ.get("DENETLEYICI_MAX_MB", "500"))
MAX_METIN = 500_000              # yapıştırılabilecek en uzun metin (karakter)
MAX_GOSTERILEN_BULGU = 3000      # ekrana gönderilecek en çok bulgu (tamamı indirilen raporda)
MAX_SAKLANAN = 20                # bellekte tutulacak son iş ve rapor sayısı
ID_BICIMI = re.compile(r"^[0-9a-f]{32}$")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_PDF_MB * 1024 * 1024
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0          # tarayıcı stil ve betik dosyalarının eskisini kullanmasın
# Sayfadaki stil/betik adreslerine eklenir; dosyalar değişince tarayıcı yenisini indirir.
SURUM = str(int(max((Path(__file__).parent / "static" / f).stat().st_mtime for f in ("stil.css", "uygulama.js"))))

print("Sözlükler yükleniyor… (yaklaşık 15 saniye sürer)")
DENETLEYICI = Denetleyici()
KILIT = threading.Lock()                                   # aynı anda tek denetim; diğerleri sırada bekler
GECICI = Path(tempfile.mkdtemp(prefix="denetleyici_"))
atexit.register(shutil.rmtree, GECICI, ignore_errors=True)  # site kapanınca yüklenen PDF'ler ve raporlar silinir
ISLER: "OrderedDict[str, dict]" = OrderedDict()
GECMIS = Path(__file__).resolve().parent / "veri" / "gecmis.json"   # son denetimlerin özeti (bu bilgisayarda)
GECMIS_KILIDI = threading.Lock()
PDFLER: dict = {}                # iş numarası -> denetlenen PDF (sayfa görüntüleyici için saklanır)


class KullaniciHatasi(Exception):
    """Kullanıcıya olduğu gibi gösterilecek hata."""


def hata(mesaj: str, kod: int = 400):
    return jsonify({"hata": mesaj}), kod


def pdf_kontrol(yol: Path):
    try:
        with pymupdf.open(str(yol)) as belge:
            if belge.needs_pass:
                raise KullaniciHatasi("PDF şifreli. Şifresiz bir kopyasını yükleyin.")
            return belge.page_count
    except KullaniciHatasi:
        raise
    except Exception:
        raise KullaniciHatasi("PDF açılamadı. Dosya bozuk olabilir.")


def sonucu_hazirla(is_id: str, sonuc) -> dict:
    """Raporları diske yazar, siteye gönderilecek özeti hazırlar."""
    csv_yaz(sonuc.bulgular, GECICI / f"{is_id}.csv")
    html_yaz(sonuc, GECICI / f"{is_id}.html")
    try:
        pdf_yaz(sonuc, GECICI / f"{is_id}.pdf", time.strftime("%d.%m.%Y"))
        pdf_rapor = True
    except Exception:                                     # yazı tipi yoksa PDF rapor sunulmaz, site çalışmaya devam eder
        traceback.print_exc()
        pdf_rapor = False
    return {
        "dosya": sonuc.dosya_adi,
        "sayfa_sayisi": sonuc.sayfa_sayisi,
        "paragraf_sayisi": sonuc.paragraf_sayisi,
        "sure": sonuc.sure,
        "tdk_durum": sonuc.tdk_durum,
        "sayilar": sonuc.sayilar(),
        "toplam_bulgu": len(sonuc.bulgular),
        "kesildi": len(sonuc.bulgular) > MAX_GOSTERILEN_BULGU,
        "ozel_isimler": sonuc.ozel_adlar.most_common(),
        "terimler": sonuc.terimler.most_common(),
        "okunamayan_sayfalar": sonuc.okunamayan_sayfalar,
        "etkinlik_sayfalari": sonuc.etkinlik_sayfalari,
        "degerlendirme": degerlendir(sonuc),
        "pdf_rapor": pdf_rapor,
        "kitap_turu": KITAP_TURLERI[sonuc.kitap_turu],
        "dil": "en" if sonuc.kitap_turu == "ingilizce" else "tr",
        "aralik": sonuc.aralik,
        "bulgular": [asdict(b) for b in sonuc.bulgular[:MAX_GOSTERILEN_BULGU]],
    }


def calistir(is_id: str, tdk_kullan: bool, pdf_yolu: Path = None, metin: str = None, dosya_adi: str = "",
             etkinlik_atla: bool = True, kitap_turu: str = "sozel", aralik=None):
    """Denetimi arka planda çalıştırır; site ilerlemeyi /durum adresinden izler."""
    def ilerleme(asama, yuzde):
        ISLER[is_id].update(asama=asama, yuzde=yuzde)

    try:
        with KILIT:
            ISLER[is_id].update(durum="calisiyor", asama="Başlıyor…", yuzde=1)
            if pdf_yolu:
                toplam_sayfa = pdf_kontrol(pdf_yolu)
                if aralik and aralik[0] > toplam_sayfa:
                    raise KullaniciHatasi(f"Kitap {toplam_sayfa} sayfa; {aralik[0]}. sayfadan başlanamaz.")
                sonuc = DENETLEYICI.pdf_denetle(pdf_yolu, dosya_adi, tdk_kullan, ilerleme, etkinlik_atla, kitap_turu, aralik)
                if not sonuc.paragraf_sayisi:
                    raise KullaniciHatasi("PDF'te okunabilir metin yok. Taranmış (resim) bir PDF olabilir; "
                                          "bu tür dosyalar için önce OCR yapılması gerekir.")
            else:
                sonuc = DENETLEYICI.metin_denetle(metin, tdk_kullan, ilerleme, kitap_turu)
            ozet = sonucu_hazirla(is_id, sonuc)
            try:
                gecmise_ekle(sonuc, ozet)
            except OSError:
                traceback.print_exc()
            if pdf_yolu:
                PDFLER[is_id] = pdf_yolu                  # bulgunun sayfası sitede gösterilebilsin diye saklanır
                ozet.update(pdf=True, toplam_sayfa=toplam_sayfa)
            ISLER[is_id].update(durum="bitti", asama="Tamamlandı", yuzde=100, sonuc=ozet)
    except KullaniciHatasi as e:
        ISLER[is_id].update(durum="hata", hata=str(e))
    except Exception:
        traceback.print_exc()
        ISLER[is_id].update(durum="hata", hata="Denetim sırasında beklenmeyen bir hata oluştu. Siyah penceredeki mesaja bakın.")
    finally:
        if pdf_yolu and is_id not in PDFLER:
            pdf_yolu.unlink(missing_ok=True)              # hata olduysa PDF hemen silinir


def is_baslat(**kwargs):
    is_id = uuid.uuid4().hex
    ISLER[is_id] = {"durum": "kuyrukta", "asama": "Sırada bekliyor…", "yuzde": 0, "sonuc": None, "hata": None}
    while len(ISLER) > MAX_SAKLANAN:                       # eski işleri ve raporlarını temizle
        eski, _ = ISLER.popitem(last=False)
        for uzanti in ("csv", "html", "pdf"):
            (GECICI / f"{eski}.{uzanti}").unlink(missing_ok=True)
        eski_pdf = PDFLER.pop(eski, None)               # eski işlerin PDF'leri silinir
        if eski_pdf:
            eski_pdf.unlink(missing_ok=True)
    threading.Thread(target=calistir, args=(is_id,), kwargs=kwargs, daemon=True).start()
    return jsonify({"is_id": is_id})


@app.get("/")
def ana_sayfa():
    return render_template("index.html", max_mb=MAX_PDF_MB, surum=SURUM)


@app.post("/denetle/pdf")
def denetle_pdf():
    dosya = request.files.get("pdf")
    tur = request.form.get("tur", "")                    # kitap türü seçilmeden PDF kabul edilmez
    try:
        aralik = sayfa_araligi(request.form.get("ilk", ""), request.form.get("son", ""))
    except ValueError as e:
        return hata(str(e))
    if tur not in KITAP_TURLERI:
        return hata("Lütfen kitap türünü seçin (sözel, sayısal ya da İngilizce).")
    if not dosya or not dosya.filename:
        return hata("Lütfen bir PDF dosyası seçin.")
    if not dosya.filename.lower().endswith(".pdf"):
        return hata("Yalnızca PDF dosyaları yüklenebilir.")
    yol = GECICI / f"{uuid.uuid4().hex}.pdf"               # kullanıcının dosya adı dosya yoluna karışmaz
    dosya.save(yol)
    with open(yol, "rb") as f:
        bas = f.read(5)
    if bas != b"%PDF-":                                    # dosya kapandıktan sonra silinir (Windows açık dosyayı silemez)
        yol.unlink(missing_ok=True)
        return hata("Bu dosya geçerli bir PDF gibi görünmüyor.")
    return is_baslat(tdk_kullan=request.form.get("tdk") == "1", pdf_yolu=yol, dosya_adi=Path(dosya.filename).name,
                     etkinlik_atla=request.form.get("etkinlik") != "0", kitap_turu=tur, aralik=aralik)


@app.post("/izin")
def izin_ekle():
    """Sonuçlardaki "Bu hata değil" düğmesi: kelime izinli kelimelere eklenir."""
    veri = request.get_json(silent=True) or {}
    kelime = str(veri.get("kelime", ""))
    try:
        if veri.get("dil") == "en":                      # İngilizce kelimeler ayrı dosyada tutulur
            return jsonify({"kelime": DENETLEYICI.ingilizce.izinli_degistir(DENETLEYICI.veri_klasoru, kelime, True)})
        return jsonify({"kelime": DENETLEYICI.izinli_ekle(kelime)})
    except ValueError as e:
        return hata(str(e))


@app.post("/izin/sil")
def izin_sil():
    """"Geri al": kelime izinli kelimelerden çıkarılır."""
    veri = request.get_json(silent=True) or {}
    kelime = str(veri.get("kelime", ""))
    if veri.get("dil") == "en":
        try:
            return jsonify({"kelime": DENETLEYICI.ingilizce.izinli_degistir(DENETLEYICI.veri_klasoru, kelime, False)})
        except ValueError as e:
            return hata(str(e))
    return jsonify({"kelime": DENETLEYICI.izinli_sil(kelime)})


@app.post("/denetle/metin")
def denetle_metin():
    veri = request.get_json(silent=True) or {}
    metin = str(veri.get("metin", "")).strip()
    if len(metin) < 3:
        return hata("Lütfen denetlenecek bir metin yazın.")
    if len(metin) > MAX_METIN:
        return hata(f"Metin çok uzun (en fazla {MAX_METIN:,} karakter).".replace(",", "."))
    tur = str(veri.get("tur", ""))
    if tur not in KITAP_TURLERI:
        return hata("Lütfen kitap türünü seçin (sözel, sayısal ya da İngilizce).")
    return is_baslat(tdk_kullan=bool(veri.get("tdk")), metin=metin, kitap_turu=tur)


@app.get("/durum/<is_id>")
def durum(is_id):
    if not ID_BICIMI.match(is_id) or is_id not in ISLER:
        return hata("Bu işlem bulunamadı. Site yeniden başlatılmış olabilir; dosyayı tekrar yükleyin.", 404)
    return jsonify(ISLER[is_id])


@app.get("/indir/<is_id>/<tur>")
def indir(is_id, tur):
    yol = GECICI / f"{is_id}.{tur}"
    if not ID_BICIMI.match(is_id) or tur not in ("csv", "html", "pdf") or not yol.exists():
        abort(404)
    return send_file(yol, as_attachment=True, download_name=f"denetim_raporu.{tur}")


def sayfa_araligi(ilk: str, son: str):
    """Formdaki sayfa aralığı. İkisi de boşsa kitabın tamamı denetlenir."""
    ilk, son = ilk.strip(), son.strip()
    if not ilk and not son:
        return None
    if not (ilk or "1").isdigit() or not (son or "99999").isdigit():
        raise ValueError("Sayfa aralığına yalnızca sayı yazın.")
    a, b = int(ilk or 1), int(son or 99999)
    if a < 1 or b < a:
        raise ValueError("Sayfa aralığı geçersiz: başlangıç sayfası bitiş sayfasından büyük olamaz.")
    return a, b


def gecmis_oku() -> list:
    try:
        return json.loads(GECMIS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def gecmise_ekle(sonuc, ozet: dict):
    """Biten denetimin özeti geçmişe yazılır (en yeni başta, en çok 30 kayıt)."""
    d = ozet["degerlendirme"]
    kayit = {"tarih": time.strftime("%d.%m.%Y %H:%M"), "dosya": sonuc.dosya_adi, "tur": ozet["kitap_turu"],
             "sayfa": sonuc.sayfa_sayisi, "bulgu": len(sonuc.bulgular), "puan": d["puan"], "seviye": d["seviye"],
             "seviye_adi": d["seviye_adi"], "binde": d["binde"], "aralik": sonuc.aralik}
    with GECMIS_KILIDI:
        GECMIS.write_text(json.dumps([kayit] + gecmis_oku()[:29], ensure_ascii=False, indent=1), encoding="utf-8")


@app.get("/gecmis")
def gecmis():
    return jsonify(gecmis_oku())


@app.post("/gecmis/temizle")
def gecmis_temizle():
    with GECMIS_KILIDI:
        GECMIS.unlink(missing_ok=True)
    return jsonify([])


def isin_pdfi(is_id) -> Path:
    yol = PDFLER.get(is_id) if ID_BICIMI.match(is_id) else None
    if not yol or not yol.exists():
        abort(404)
    return yol


@app.get("/sayfa/<is_id>/<int:no>")
def sayfa_resmi(is_id, no):
    """Kitabın bir sayfasını resim olarak verir. ?k=kelime verilirse kelime sayfada sarıyla işaretlenir."""
    kelime = request.args.get("k", "").strip()[:80]
    with pymupdf.open(str(isin_pdfi(is_id))) as belge:
        if not 1 <= no <= belge.page_count:
            abort(404)
        sayfa = belge[no - 1]
        bulunan = []
        if kelime:
            # Önce kelimenin tamamı, bulunamazsa içindeki en uzun kelime aranır (noktalama bulgularında "gitti.Sonra").
            adaylar = [kelime] + sorted(re.findall(r"[^\W\d_]{3,}", kelime), key=len, reverse=True)
            for aday in adaylar:
                bulunan = sayfa.search_for(aday, quads=True)
                if bulunan:
                    break
            for dortgen in bulunan:
                isaret = sayfa.add_highlight_annot(dortgen)
                isaret.set_colors(stroke=(1, 0.82, 0.1))
                isaret.update()
        sayfa_yuksekligi = sayfa.rect.height
        resim = sayfa.get_pixmap(matrix=pymupdf.Matrix(1.7, 1.7), annots=True).tobytes("png")
    cevap = app.response_class(resim, mimetype="image/png")
    cevap.headers["X-Isaretlenen"] = str(len(bulunan))
    if bulunan:                                          # ilk işaretin sayfadaki yüksekliği (0-1): site oraya kaydırır
        cevap.headers["X-Konum"] = f"{bulunan[0].rect.y0 / sayfa_yuksekligi:.4f}"
    cevap.headers["Cache-Control"] = "private, max-age=600"
    return cevap


@app.get("/pdf/<is_id>")
def pdf_dosyasi(is_id):
    """Denetlenen PDF'i tarayıcıda açar (#page=N ile istenen sayfaya gidilir)."""
    return send_file(isin_pdfi(is_id), mimetype="application/pdf", download_name="kitap.pdf")


@app.post("/degerlendir")
def yeniden_degerlendir():
    """"Bu hata değil" ile bulgu çıkarılınca puan ve hata oranı yeniden hesaplanır."""
    veri = request.get_json(silent=True) or {}
    try:
        bulgular = [SimpleNamespace(kriter=str(b["kriter"]), adet=int(b["adet"])) for b in veri.get("bulgular", [])]
        if any(b.kriter not in ("ARGO", "YAZIM", "NOKTALAMA") or b.adet < 1 for b in bulgular):
            raise ValueError
        sonuc = SimpleNamespace(bulgular=bulgular, kelime_sayisi=max(0, int(veri.get("kelime", 0))),
                                atlanan_kelime=max(0, int(veri.get("toplam_kelime", 0)) - int(veri.get("kelime", 0))),
                                sayfa_sayisi=max(0, int(veri.get("sayfa", 0))))
    except (KeyError, TypeError, ValueError):
        return hata("Geçersiz istek.")
    return jsonify(degerlendir(sonuc))


@app.post("/karsilastir")
def baskilari_karsilastir():
    """İki denetimin (eski ve yeni baskı) bulgularını karşılaştırır."""
    veri = request.get_json(silent=True) or {}
    isler = []
    for ad in ("eski", "yeni"):
        is_id = str(veri.get(ad, ""))
        if not ID_BICIMI.match(is_id) or is_id not in ISLER:
            return hata("Denetim bulunamadı. Site yeniden başlatıldıysa iki baskıyı da tekrar denetleyin.", 404)
        if ISLER[is_id]["durum"] != "bitti":
            return hata("Denetim henüz bitmedi.")
        isler.append(ISLER[is_id]["sonuc"])
    if veri["eski"] == veri["yeni"]:
        return hata("Aynı denetim kendisiyle karşılaştırılamaz.")
    eski, yeni = isler
    sonuc = karsilastir(eski["bulgular"], yeni["bulgular"])
    sonuc.update(
        eski={"dosya": eski["dosya"], "puan": eski["degerlendirme"]["puan"], "sayfa": eski.get("toplam_sayfa")},
        yeni={"dosya": yeni["dosya"], "puan": yeni["degerlendirme"]["puan"], "sayfa": yeni.get("toplam_sayfa")},
        kesildi=eski["kesildi"] or yeni["kesildi"])
    return jsonify(sonuc)


@app.errorhandler(413)
def cok_buyuk(_):
    return hata(f"Dosya çok büyük (en fazla {MAX_PDF_MB} MB).", 413)


@app.errorhandler(404)
def bulunamadi(e):
    api = ("/durum/", "/indir/", "/sayfa/", "/pdf/", "/izin", "/gecmis", "/degerlendir", "/denetle/", "/karsilastir")
    if not request.path.startswith(api):                 # site sayfaları ve dosyaları: normal 404
        return e
    return hata("Aranan sayfa ya da dosya bulunamadı. Site yeniden başlatıldıysa kitabı tekrar denetleyin.", 404)


@app.errorhandler(500)
def sunucu_hatasi(_):
    return hata("Beklenmeyen bir hata oluştu. Siyah penceredeki mesaja bakın ya da sayfayı yenileyip tekrar deneyin.", 500)


if __name__ == "__main__":
    # 127.0.0.1: site yalnızca bu bilgisayardan açılır, ağdaki başkaları erişemez.
    # Bir sunucuda yayınlarken DENETLEYICI_HOST=0.0.0.0 ve PORT verilir (README: İnternette yayınlama).
    host, port = os.environ.get("DENETLEYICI_HOST", "127.0.0.1"), int(os.environ.get("PORT", "5000"))
    print(f"\nSite hazır → http://{host}:{port}   (kapatmak için bu pencereyi kapatın)\n")
    app.run(host=host, port=port, debug=False, threaded=True)
