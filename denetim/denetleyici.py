"""
Denetimin tamamını yöneten sınıf. Web sitesi (app.py) ve komut satırı (denetle.py) yalnızca bunu kullanır.

    d = Denetleyici()                       # sözlükleri bir kez yükler (birkaç saniye)
    sonuc = d.pdf_denetle("kitap.pdf")      # ya da d.metin_denetle("...")
    sonuc.bulgular, sonuc.ozel_adlar, sonuc.okunamayan_sayfalar
"""

import re
import threading
import time
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

from .buyuk_kucuk import harf_hatalari_bul
from .ingilizce import IngilizceDenetim, etkinlikleri_ayikla
from .kelime import BUYUK_DENETIM_UZUNLUK, kelimeleri_denetle, tdk_adaylari
from .metin import HARFLER, KELIME_RE, KOD_RE, adresleri_ort, kelime_govdesi, tr_kucuk
from .noktalama import noktalama_bul
from .ozel_isim import ozel_isimleri_ayir
from .pdf import AYRI_YER, BOLUNME, KITAP_TURLERI, harfi_eksik_kelimeler, MATEMATIK, SUSLU, isareti_sil, kelime_say, metin_paragraflari, paragraflari_birlestir, pdf_paragraflari, pdf_parcalari
from .rapor import Bulgu, bulgulari_birlestir
from .sozluk import Sozluk, liste_oku, yanlis_sozlugu_oku
from .terim import terimleri_ayir, terimleri_isaretle
from .sayfa_suzgeci import sayfaya_gore_ayir
from .tdk import TDK, OnbellektenTDK, tdk_guvenilir_mi, toplu_sorgula

PROJE = Path(__file__).resolve().parent.parent
VERI = PROJE / "veri"

IZINLI_BOLUM = "# --- Sitede \"Bu hata değil\" ile eklenenler ---"
# Kelimelerinin bu kadarı hiçbir sözlükte yoksa paragrafın metni PDF'ten bozuk çıkmış (ya da Türkçe değil) sayılır.
OKUNAMAZ_ORANI = 0.25
# Sayısal kitaplarda formül sayılan yazılar: işlem işaretleri, 2x, f(x), x = 3, a² gibi ifadeler.
FORMUL_RE = re.compile(r"[=<>≤≥≠±×÷√∑∫π²³^]|\d\s*[+\-*/]\s*\d|\d[a-zA-Z]\b|\b[a-zA-Z]\s*\(\s*[a-zA-Z0-9]\s*\)")


@dataclass
class KelimeListeleri:
    argo: set
    yanlislar: dict
    ozel_isimler: frozenset
    izinli_kokler: tuple
    terimler: frozenset = frozenset()


@dataclass
class Sonuc:
    dosya_adi: str
    bulgular: list = field(default_factory=list)
    ozel_adlar: Counter = field(default_factory=Counter)
    okunamayan_sayfalar: list = field(default_factory=list)
    etkinlik_sayfalari: list = field(default_factory=list)   # etkinlik bölümü atlanan sayfalar
    sayfa_sayisi: int = 0
    paragraf_sayisi: int = 0
    tdk_durum: str = "kapali"    # kullanildi / kismen / ulasilamadi / beklenmeyen / kapali / ingilizce...
    sure: float = 0.0
    kitap_turu: str = "sozel"    # sozel / sayisal / ingilizce
    kelime_sayisi: int = 0       # denetlenen kelime sayısı (hata oranı için)
    aralik: tuple = None         # yalnızca bir sayfa aralığı denetlendiyse (ilk, son)
    terimler: Counter = field(default_factory=Counter)       # terim olduğu anlaşılıp hata sayılmayan kelimeler
    atlanan_kelime: int = 0      # denetlenmeyen yerlerdeki kelimeler (etkinlikler, okunamayan paragraflar…)

    def sayilar(self) -> dict:
        s = {"ARGO": 0, "YAZIM": 0, "NOKTALAMA": 0}
        for b in self.bulgular:
            s[b.kriter] += 1
        return s


class Denetleyici:
    def __init__(self, veri_klasoru: Path = VERI):
        self.veri_klasoru = veri_klasoru
        self.sozluk = Sozluk(PROJE / "sozluk" / "tr_TR")
        self.listeler = KelimeListeleri(
            argo=liste_oku(veri_klasoru / "argo_listesi.txt"),
            yanlislar=yanlis_sozlugu_oku(veri_klasoru / "yaygin_yanlislar.txt"),
            ozel_isimler=frozenset(liste_oku(veri_klasoru / "ozel_isimler.txt")),
            izinli_kokler=tuple(liste_oku(veri_klasoru / "izinli_kelimeler.txt")),
            terimler=frozenset(k for s in liste_oku(veri_klasoru / "bilim_terimleri.txt") for k in s.split()),
        )
        self._izin_kilidi = threading.Lock()
        self._ingilizce = None        # İngilizce sözlük yalnızca İngilizce kitap denetlenince yüklenir

    @property
    def ingilizce(self) -> IngilizceDenetim:
        if self._ingilizce is None:
            self._ingilizce = IngilizceDenetim(self.veri_klasoru, self.sozluk)
        return self._ingilizce

    # ------------------------------------------------------------------
    @staticmethod
    def izin_kelimesi(kelime: str) -> str:
        """Listeye yazılacak biçim: küçük harf, kesmeden sonraki ek atılmış (Kesiştir'de -> kesiştir)."""
        k = tr_kucuk(kelime_govdesi(kelime.strip()))
        return k if re.fullmatch(rf"[{HARFLER}]{{2,40}}", k) else ""

    def izinli_ekle(self, kelime: str) -> str:
        """Kelimeyi veri/izinli_kelimeler.txt dosyasına ekler; bir daha yazım hatası sayılmaz."""
        k = self.izin_kelimesi(kelime)
        if not k:
            raise ValueError("Bu kelime izinli listeye eklenemez.")
        with self._izin_kilidi:
            yol = self.veri_klasoru / "izinli_kelimeler.txt"
            satirlar = yol.read_text(encoding="utf-8").splitlines() if yol.exists() else []
            if k not in (s.strip() for s in satirlar):
                if IZINLI_BOLUM not in satirlar:
                    satirlar += ["", IZINLI_BOLUM]
                satirlar.append(k)
                yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
            self.listeler = replace(self.listeler, izinli_kokler=tuple(liste_oku(yol)))
        return k

    def izinli_sil(self, kelime: str) -> str:
        """İzinli listeden siler (yalnızca sitede eklenenler bölümünden; elle yazılanlara dokunulmaz)."""
        k = self.izin_kelimesi(kelime)
        with self._izin_kilidi:
            yol = self.veri_klasoru / "izinli_kelimeler.txt"
            satirlar = yol.read_text(encoding="utf-8").splitlines()
            if IZINLI_BOLUM in satirlar:
                bas = satirlar.index(IZINLI_BOLUM)
                kalan = [s for s in satirlar[bas + 1:] if s.strip() != k]
                if any(s.strip() for s in kalan):
                    satirlar = satirlar[:bas + 1] + kalan
                else:   # bölümde kelime kalmadı: başlığı ve önündeki boş satırı da kaldır
                    satirlar = satirlar[:bas]
                    while satirlar and not satirlar[-1].strip():
                        satirlar.pop()
                yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
            self.listeler = replace(self.listeler, izinli_kokler=tuple(liste_oku(yol)))
        return k

    # ------------------------------------------------------------------
    def bolunmus_kelimeleri_birlestir(self, metin: str) -> str:
        """Satır sonunda tireyle bölünmüş kelimeyi birleştirir: kita- / plarını -> kitaplarını.
        İki parça da kendi başına kelimeyse ve birleşince anlamsız oluyorsa (yan yana sütunlardan gelen
        "konul" + "kurallar", "okuma" + "yazma") birleştirilmez; her kelime kendi başına denetlenir."""
        def karar(m):
            sol, sag = m.group(1), m.group(2)
            if self.sozluk.dogru_yazilmis_mi(tr_kucuk(sol + sag)):
                return sol + sag
            if self.sozluk.dogru_yazilmis_mi(tr_kucuk(sol)) and self.sozluk.dogru_yazilmis_mi(tr_kucuk(sag)):
                return f"{sol}-{sag}"
            if len(sag) >= 3 and self.sozluk.dogru_yazilmis_mi(tr_kucuk(sag)):
                # "mü-" + "hesaplarken": alt satır başka bir sütundan gelmiş; kelimenin devamı değil.
                return f"{sol}- {sag}"
            if len(sag) >= 3 and self.sozluk.dogru_yazilmis_mi(tr_kucuk(sol)) and len(sol) >= 5:
                # "atıldı-" + "larda": iki parça ayrı sütunlardan gelmiş; birleşince olmayan bir kelime çıkıyor.
                return f"{sol}- {sag}"
            return sol + sag
        metin = re.sub(rf"([{HARFLER}]+){BOLUNME}([{HARFLER}]+)", karar, metin).replace(BOLUNME, "")

        # Satır başında numara olan metinlerde (şiir, okuma metni) bölünen kelime: "pen- 2 cereden" -> "pencereden".
        # Yalnızca birleşince doğru bir kelime oluyorsa birleştirilir; "okuma- yazma" olduğu gibi kalır.
        def satir_numarali(m):
            birlesik = m.group(1) + m.group(3)
            return birlesik if self.sozluk.dogru_yazilmis_mi(tr_kucuk(birlesik)) else m.group(0)
        metin = re.sub(rf"([{HARFLER}]+)- (\d{{1,3}} )?([a-zçğıöşü]+)", satir_numarali, metin)
        return self.ayrik_kelimeleri_birlestir(metin)

    def ayrik_kelimeleri_birlestir(self, metin: str) -> str:
        """PDF'te iki yazı parçası arasına fazladan boşluk girebilir: "oldu ğundan", "G erçek", "yü rütebilmeniz".
        Parçalardan biri sözlükte yoksa ve birleşince doğru bir kelime oluyorsa birleştirilir. İki parça da doğru
        kelimeyse ("bir kaç", "her şey") dokunulmaz; kelimeler anlamına göre birleştirilmez."""
        parcalar = re.split(rf"([{HARFLER}]+)", metin)
        dogru = lambda k: self.sozluk.dogru_yazilmis_mi(tr_kucuk(k))
        i = 1
        while i + 2 < len(parcalar):
            sol, ara, sag = parcalar[i], parcalar[i + 1], parcalar[i + 2]
            if (ara in (" ", AYRI_YER + " ") and sag[0].islower() and not (sol.isupper() and len(sol) > 1)
                    and not (dogru(sol) and dogru(sag)) and dogru(sol + sag)):
                parcalar[i:i + 3] = [sol + sag]
                continue
            i += 2
        return "".join(parcalar)

    def suslu_basliklari_ayikla(self, paragraflar) -> list:
        """Harf harf yazılmış süslü başlıklar (OYUN DÜNYASI) bütün kelimeleri sözlükte bulunursa denetlenir.
        Harfleri eksik ya da karışık okunduysa ("REN EÇRME") yanlış hata üretmemesi için atlanır."""
        sonuc = []
        for s, n, m in paragraflar:
            if SUSLU in m:
                kelimeler = [tr_kucuk(k) for k in KELIME_RE.findall(m.replace(SUSLU, ""))]
                if not all(len(k) < 2 or self.sozluk.dogru_yazilmis_mi(kelime_govdesi(k)) for k in kelimeler):
                    continue
                m = m.replace(SUSLU, "")
            sonuc.append((s, n, m))
        return sonuc

    def paragraf_denetle(self, sayfa, par_no, metin, tdk=None, belge_ozel=frozenset(), onceki_matematik=False,
                         sayisal=False, pdf=False) -> list[Bulgu]:
        """Bir paragrafı üç kritere göre denetler: argo, yazım (büyük/küçük harf dahil), noktalama.
        sayisal: sayısal ders kitabı; işlem ve formül içeren paragraflar matematik ifadesi sayılır."""
        if KOD_RE.search(metin):                     # kod ve formül satırları denetlenmez
            return []
        # Matematik ifadesi olan paragrafta işaretler PDF'ten harf ya da virgül gibi çıkar: kelimeler denetlenir,
        # noktalama denetlenmez.
        matematik = MATEMATIK in metin or (sayisal and bool(FORMUL_RE.search(metin)))
        metin = metin.replace(MATEMATIK, " ")
        if not pdf:                                  # yapıştırılan metinde sayfa düzeni yoktur, her tekrar aranır
            metin = metin.replace(AYRI_YER, "")
        bulgular = kelimeleri_denetle(sayfa, par_no, metin, self.listeler, self.sozluk, tdk, belge_ozel,
                                      matematik or onceki_matematik, pdf)
        gorulen = {(b.kelime, b.baglam) for b in bulgular}
        bulgular += [b for b in harf_hatalari_bul(sayfa, par_no, metin, self.listeler.ozel_isimler, self.sozluk,
                                                  matematik or onceki_matematik, pdf)
                     if (b.kelime, b.baglam) not in gorulen]
        if not matematik:
            bulgular += noktalama_bul(sayfa, par_no, metin, self.sozluk, pdf)
        isareti_sil(bulgular)
        # "Bu hata değil" ile izin verilen kelimeler hangi kural yakalamış olursa olsun yazım hatası sayılmaz
        # (sık yapılan yanlışlar listesindeki "herkez", küçük harfli özel isim "mehmet" gibi).
        izinli = self.listeler.izinli_kokler
        return [b for b in bulgular
                if not (b.kriter == "YAZIM" and "iki kez yazılmış" not in b.aciklama and tr_kucuk(kelime_govdesi(b.kelime)).startswith(izinli))]

    def okunamaz_mi(self, metin: str) -> bool:
        """PDF'ten bozuk çıkan metin (yldzdr gibi harfleri kaybolmuş) ya da Türkçe olmayan paragraf."""
        kelimeler = [tr_kucuk(k) for k in KELIME_RE.findall(adresleri_ort(metin)) if len(k) >= 3 and not k.isupper()]
        if len(kelimeler) < 8:
            return False
        bilinmeyen = sum(1 for k in kelimeler if not self.sozluk.dogru_yazilmis_mi(kelime_govdesi(k)))
        return bilinmeyen / len(kelimeler) >= OKUNAMAZ_ORANI

    # ------------------------------------------------------------------
    def ingilizce_denetle(self, paragraflar, dosya_adi, ilerleme=None, pdf_metni=True, vurgulu=frozenset()) -> Sonuc:
        """İngilizce ders kitabı: Türkçe kurallar ve TDK yerine ingilizce.py kullanılır."""
        basla = time.time()
        paragraflar = list(paragraflar)
        sonuc = Sonuc(dosya_adi, sayfa_sayisi=len({p[0] for p in paragraflar}), paragraf_sayisi=len(paragraflar),
                      kitap_turu="ingilizce")
        ham = self.ingilizce.denetle(paragraflar, sonuc, self.veri_klasoru, ilerleme or (lambda asama, yuzde: None),
                                     pdf_metni)
        sonuc.bulgular = bulgulari_birlestir(ham)
        terimleri_isaretle(sonuc.bulgular, vurgulu)
        sonuc.bulgular, sonuc.terimler = terimleri_ayir(sonuc.bulgular)       # natto, elote: italik yabancı sözler
        sonuc.sure = round(time.time() - basla, 1)
        return sonuc

    def tdk_hazirla(self, paragraflar, ilerleme=None):
        """Kitaptaki kelimeleri TDK'ye toplu sorar. Döndürür: (denetimde kullanılacak TDK nesnesi ya da None, durum)."""
        gercek = TDK(self.veri_klasoru / "tdk_onbellek.json")
        kelimeler = set()
        for _, _, metin in paragraflar:
            for m in KELIME_RE.finditer(adresleri_ort(metin)):
                govde = kelime_govdesi(m.group())
                if len(govde) >= 2 and (not govde.isupper() or len(govde) >= BUYUK_DENETIM_UZUNLUK):
                    kelimeler.update(tdk_adaylari(tr_kucuk(govde), self.sozluk))
        cevapsiz = toplu_sorgula(gercek, kelimeler, ilerleme)
        if cevapsiz >= 1.0:
            return None, "ulasilamadi"
        if not tdk_guvenilir_mi(gercek, kelimeler):
            return None, "beklenmeyen"
        return OnbellektenTDK(gercek), ("kismen" if cevapsiz > 0.05 else "kullanildi")

    def denetle(self, paragraflar, dosya_adi, tdk_kullan=True, ilerleme=None, kitap_turu="sozel",
                pdf_metni=True, vurgulu=frozenset(), eksik_harfli=frozenset()) -> Sonuc:
        """Paragrafların tamamını denetler. ilerleme(aşama, yüzde) ile durum bildirilir.
        kitap_turu: "sozel" (Türkçe, tarih...) ya da "sayisal" (matematik, fizik...).
        vurgulu: kitapta italik ya da kalın yazılmış kelimeler (terim olabilecekleri işaretlemek için).
        eksik_harfli: ş ve ğ harflerini PDF'e yanlış yazan süslü yazı tipindeki kelimeler."""
        if kitap_turu not in KITAP_TURLERI:
            raise ValueError(f"Bilinmeyen kitap türü: {kitap_turu}")
        if kitap_turu == "ingilizce":
            return self.ingilizce_denetle(paragraflar, dosya_adi, ilerleme, pdf_metni, vurgulu)
        sayisal = kitap_turu == "sayisal"
        basla = time.time()
        ilerleme = ilerleme or (lambda asama, yuzde: None)
        hepsi = [(s, n, self.bolunmus_kelimeleri_birlestir(m)) for s, n, m in paragraflar]
        paragraflar = self.suslu_basliklari_ayikla(hepsi)
        sonuc = Sonuc(dosya_adi, sayfa_sayisi=len({p[0] for p in paragraflar}), paragraf_sayisi=len(paragraflar),
                      kitap_turu=kitap_turu)
        if len(paragraflar) < len(hepsi):
            kalan = {(s, n) for s, n, _ in paragraflar}
            sonuc.atlanan_kelime += sum(kelime_say(m) for s, n, m in hepsi if (s, n) not in kalan)

        tdk = None
        if tdk_kullan:
            ilerleme("TDK sözlüğü hazırlanıyor…", 20)
            tdk, sonuc.tdk_durum = self.tdk_hazirla(
                paragraflar, lambda bitti, toplam: ilerleme(f"TDK sözlüğü sorgulanıyor ({bitti}/{toplam} kelime)",
                                                           20 + int(40 * bitti / toplam)))
        ilerleme("Özel isimler ayrılıyor…", 60)
        sonuc.ozel_adlar = ozel_isimleri_ayir(paragraflar, self.sozluk, self.listeler.izinli_kokler)
        belge_ozel = frozenset(sonuc.ozel_adlar)

        ham, okunamayan = [], []
        onceki = (None, "")
        for i, (sayfa, par_no, metin) in enumerate(paragraflar, start=1):
            # Aynı sayfada hemen önceki paragraf formülle bitiyorsa bu paragraf formülün devamı olabilir.
            onceki_matematik = onceki[0] == sayfa and (MATEMATIK in onceki[1] or (sayisal and bool(FORMUL_RE.search(onceki[1]))))
            onceki = (sayfa, metin)
            # Bozuk okunan paragraf yalnızca PDF'te olur; yapıştırılan metin olduğu gibi denetlenir.
            if pdf_metni and self.okunamaz_mi(metin.replace(MATEMATIK, " ")):
                okunamayan.append(sayfa)
                sonuc.atlanan_kelime += kelime_say(metin)
            else:
                sonuc.kelime_sayisi += len(KELIME_RE.findall(adresleri_ort(metin.replace(MATEMATIK, " "))))
                ham += self.paragraf_denetle(sayfa, par_no, metin, tdk, belge_ozel, onceki_matematik, sayisal,
                                             pdf_metni)
            if i % 50 == 0 or i == len(paragraflar):
                ilerleme(f"Metin denetleniyor (paragraf {i}/{len(paragraflar)})", 62 + int(36 * i / len(paragraflar)))
        eski = Counter()
        if pdf_metni:
            ham, eski, adlar = sayfaya_gore_ayir(ham, paragraflar, eksik_harfli, not sayisal)
            sonuc.ozel_adlar.update(adlar)
        sonuc.bulgular = bulgulari_birlestir(ham)
        terimleri_isaretle(sonuc.bulgular, vurgulu)
        sonuc.bulgular, sonuc.terimler = terimleri_ayir(sonuc.bulgular)
        sonuc.terimler.update(eski)
        sonuc.okunamayan_sayfalar = sorted(set(okunamayan))
        sonuc.sure = round(time.time() - basla, 1)
        return sonuc

    def pdf_denetle(self, yol, dosya_adi=None, tdk_kullan=True, ilerleme=None, etkinlik_atla=True,
                    kitap_turu="sozel", aralik=None) -> Sonuc:
        """etkinlik_atla: kitaptaki etkinlik bölümleri (bilerek yanlış yazılmış alıştırmalar) denetlenmez.
        Sayısal kitaplarda örnek çözümler, uygulamalar ve alıştırmalar da atlanır."""
        ilerleme = ilerleme or (lambda asama, yuzde: None)
        atlanan, vurgulu, sayac = [], set(), Counter()
        sayac.yazi_tipleri = {}
        if kitap_turu == "ingilizce":                    # etkinlik başlıkları Türkçe değildir; ingilizce.py kendisi atlar
            parcalar = pdf_parcalari(str(yol), lambda s, t: ilerleme(
                f"PDF'ten metin çıkarılıyor (sayfa {s}/{t})", int(55 * s / t)), aralik=aralik, vurgulu=vurgulu)
            if etkinlik_atla:
                parcalar = etkinlikleri_ayikla(parcalar, atlanan, sayac)
            paragraflar = list(paragraflari_birlestir(parcalar, yakin=True))
            sonuc = self.ingilizce_denetle(paragraflar, dosya_adi or Path(yol).name, ilerleme, True, frozenset(vurgulu))
            sonuc.etkinlik_sayfalari = atlanan
            sonuc.atlanan_kelime += sayac["atlanan"]
            sonuc.aralik = aralik
            return sonuc
        paragraflar = list(pdf_paragraflari(str(yol), lambda s, t: ilerleme(
            f"PDF'ten metin çıkarılıyor (sayfa {s}/{t})", int(18 * s / t)), etkinlik_atla, atlanan,
            kitap_turu == "sayisal", aralik, vurgulu, sayac))
        sonuc = self.denetle(paragraflar, dosya_adi or Path(yol).name, tdk_kullan, ilerleme, kitap_turu,
                             vurgulu=frozenset(vurgulu), eksik_harfli=harfi_eksik_kelimeler(sayac.yazi_tipleri))
        sonuc.etkinlik_sayfalari = atlanan
        sonuc.atlanan_kelime += sayac["atlanan"]
        sonuc.aralik = aralik
        return sonuc

    def metin_denetle(self, metin, tdk_kullan=True, ilerleme=None, kitap_turu="sozel") -> Sonuc:
        return self.denetle(metin_paragraflari(metin), "Yapıştırılan metin", tdk_kullan, ilerleme, kitap_turu,
                            pdf_metni=False)
