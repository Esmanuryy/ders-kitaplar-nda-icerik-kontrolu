"""
Kriter 1 (argo) ve kriter 2 (yazım): metindeki her kelime tek tek incelenir. Anlama bakılmaz; kelimenin
yazılışı, sözlük kaydı ve TDK'deki etiketi kullanılır.
"""

import difflib
import itertools
import re
from functools import lru_cache
from pathlib import Path

import spylls
from spylls.hunspell import Dictionary

from .metin import (BIRIMLER, HARFLER, KAYNAKCA_RE, KELIME_RE, UZATMA_RE, BUYUK_HARF, adresleri_ort, baglam_al,
                    cumle_basi_mi, kelime_govdesi, kelime_parcasi, tr_buyuk, tr_buyuk_ilk, tr_kucuk)
from .pdf import AYRI_YER
from .ozel_isim import ad_soyad_icinde_mi, ozel_ad_baglami_mi, unlu_uyumu_bozuk_mu
from .rapor import Bulgu

BUYUK_DENETIM_UZUNLUK = 6   # tamamı büyük harfli kelimelerde bundan kısası kısaltma sayılır (NATO, TBMM)
ARGO_ONERI = "Yerine resmî ve ders kitabına uygun bir söz kullanın."
# Okunuşu yazılışıyla aynı olan Türkçe yer adları: ek uyumu yalnızca bunlarda ve veri/ozel_isimler.txt'te denetlenir.
ILLER = frozenset("""adana adıyaman afyonkarahisar ağrı aksaray amasya ankara antalya ardahan artvin aydın balıkesir
    bartın batman bayburt bilecik bitlis bolu burdur bursa çanakkale çankırı çorum denizli diyarbakır düzce edirne
    elazığ erzincan erzurum eskişehir gaziantep giresun gümüşhane hatay ığdır ısparta istanbul izmir karabük karaman
    kars kastamonu kayseri kırıkkale kırklareli kırşehir kilis kocaeli konya kütahya malatya manisa mardin mersin muğla
    muş nevşehir niğde ordu osmaniye rize sakarya samsun siirt sinop sivas şanlıurfa şırnak tekirdağ tokat trabzon
    tunceli uşak van yalova yozgat zonguldak türkiye avrupa asya afrika amerika anadolu trakya""".split())
# Kesme işaretiyle yazılan eski ve Arapça kökenli kelimeler (okul'da gibi hata sayılmaz)
KESMELI_KELIMELER = frozenset("""san'at kur'an şe'ir te'lif mes'ul cür'et ma'lum şer'i şer'î sür'at va'd i'tibar
    i'timad i'timâd mes'ele te'sis def'a an'ane ka'be""".split())


def tdk_adaylari(kucuk: str, sozluk) -> tuple[str, ...]:
    """TDK'de aranacak madde başları. Çekimli kelime TDK'de bulunmaz: gidiyoruz -> gitmek, kitapları -> kitap."""
    return sozluk.maddeler(kucuk) or (kucuk,)


def yazim_onerileri(kucuk, sozluk, tdk) -> list[str]:
    """Önce TDK Yazım Kılavuzu'nun önerisi, sonra (TDK ulaşılabiliyorsa onda doğrulanan) sözlük önerileri."""
    oneriler, canli = [], None
    if tdk:
        oneriler += tdk.yazim_onerisi(kucuk)
        canli = getattr(tdk, "sozluk_canli", tdk.sozluk)
    adaylar = [c for c in sozluk.oneriler(kucuk) if not sozluk.ozel_isim_mi(c)]
    # İki noktalı/çengelli harfin yeri karışmışsa (keşistir -> kesiştir) doğrusu en başa konur. Hunspell bu durumda
    # tek harfi değiştirip anlamsız ama sözlükte olan bir kelime önerebilir (keşiştir).
    yer_degisen = [c for c in harf_yeri_karisanlar(kucuk) if sozluk.dogru_yazilmis_mi(c)]
    # Eksik tek harf (birok -> birçok, zamalarında -> zamanlarında). Sözlük bunları her zaman önermiyor.
    # Uzun kelimede yüzlerce aday olur; bunlar hızlı olan Hunspell sözlüğünde aranır (Zemberek'le her birini
    # çözümlemek kitabın denetimini dakikalarca uzatıyordu) ve ilk iki doğru aday bulununca arama bırakılır.
    yer_degisen += list(itertools.islice((c for c in eksik_harfli_adaylar(kucuk) if sozluk.sozlukte_var_mi(c)), 2))
    # Soru eki bitişik yazılmış: gelecekmisin -> gelecek misin, doğrumu -> doğru mu
    soru = re.fullmatch(r"(.{2,}?)(m[ıiuü](?:yım|yim|yum|yüm|sın|sin|sun|sün|yız|yiz|yuz|yüz|sınız|siniz|sunuz|sünüz|dır|dir|dur|dür)?)", kucuk)
    if soru and sozluk.dogru_yazilmis_mi(soru.group(1)):
        yer_degisen.insert(0, soru.group(1) + " " + soru.group(2))
    adaylar = list(dict.fromkeys(yer_degisen + adaylar))
    if canli:
        cevaplar = [canli(tdk_adaylari(c, sozluk)[0]) for c in adaylar]
        if all(c is not None for c in cevaplar):
            adaylar = [c for c, r in zip(adaylar, cevaplar) if r["var"]]
    # En olası düzeltme öne alınır: eksik harfi tamamlayan (öğrencilr -> öğrenciler) ya da harf takası yapan öneri,
    # harf silen öneriden (öğrencilr -> öğrencil) daha olasıdır.
    adaylar.sort(key=lambda c: benzerlik_derecesi(kucuk, c))
    return list(dict.fromkeys(oneriler + adaylar[:3]))


def benzerlik_derecesi(kelime: str, oneri: str) -> int:
    """Küçük sayı, daha olası düzeltme: 0 eksik harf ya da harf takası, 1 karışan harf, 2 fazla harf, 3 diğer."""
    a, b = tr_kucuk(kelime), tr_kucuk(oneri)
    if len(b) == len(a) + 1 and any(b[:i] + b[i + 1:] == a for i in range(len(b))):
        return 0
    if len(a) == len(b):
        farklar = [i for i in range(len(a)) if a[i] != b[i]]
        if len(farklar) == 2 and a[farklar[0]] == b[farklar[1]] and a[farklar[1]] == b[farklar[0]]:
            return 0
        if len(farklar) == 1 and any(a[farklar[0]] in k and b[farklar[0]] in k for k in KARISAN_HARFLER):
            return 1
    if len(a) == len(b) + 1 and any(a[:i] + a[i + 1:] == b for i in range(len(a))):
        return 2
    return 3


TR_HARFLER = "abcçdefgğhıijklmnoöprsştuüvyz"
TERIM_ACIKLAMA_RE = re.compile(r"[’']\s*\(|\s+\(|\s+(?:denilen|denen|denir|denmektedir|adı verilen|adını alan|olarak adlandırılan|adlı)\b")
UNLULER, UNSUZLER = "aeıioöuü", "bcçdfghjklmnprsştvyz"
# Kesme işaretiyle ayrılan yaygın ekler. Bunların dışında kalan kesmeler (sür’atle, şer’iye, beyne’l) eski yazımdır.
YAYGIN_EKLER = frozenset("""a e ya ye ı i u ü yı yi yu yü ın in un ün nın nin nun nün da de ta te dan den tan ten
    la le yla yle lar ler dır dir dur dür tır tir tur tür ki daki deki taki teki dı di du dü ydı ydi ydu ydü""".split())
# Türkçede yazarken sık karıştırılan harfler: noktasız/şapkasız yazım ve sert-yumuşak ünsüzler (kitablar, guzel)
TURKCE_KARAKTER_CIFTLERI = [set(c) for c in ("ıi", "oö", "uü", "sş", "cç", "gğ")]
KARISAN_HARFLER = [set(c) for c in ("ıi", "oö", "uü", "sş", "cç", "gğk", "bp", "dt", "aâ", "iî", "uû")]


TURKCE_KARSILIK = {"o": "ö", "u": "ü", "s": "ş", "c": "ç", "g": "ğ", "i": "ı", "ı": "i"}


def turkce_karakterli(kelime: str) -> list[str]:
    """Tek bir harfi Türkçe karşılığıyla değiştirilmiş biçimler: onemli -> önemli, sehir -> şehir."""
    return [kelime[:i] + TURKCE_KARSILIK[h] + kelime[i + 1:] for i, h in enumerate(kelime) if h in TURKCE_KARSILIK]


def eksik_harfli_adaylar(kelime: str) -> list[str]:
    """Kelimenin içine tek bir harf eklenerek elde edilen biçimler (baş harf hariç)."""
    if not 4 <= len(kelime) <= 20:
        return []
    return list(dict.fromkeys(kelime[:i] + h + kelime[i:] for i in range(1, len(kelime) + 1) for h in TR_HARFLER))


def harf_yeri_karisanlar(kelime: str) -> list[str]:
    """Sık karıştırılan iki harfin yer değiştirdiği hâller: keşistir -> kesiştir, aci -> açı değil (yalnızca takas)."""
    sonuc = []
    for i, x in enumerate(kelime):
        for j in range(i + 1, len(kelime)):
            y = kelime[j]
            if x != y and any(x in k and y in k for k in KARISAN_HARFLER):
                sonuc.append(kelime[:i] + y + kelime[i + 1:j] + x + kelime[j + 1:])
    return sonuc


def yazim_hatasina_benzer(kelime: str, oneri: str) -> bool:
    """Kelime, önerilen kelimenin yazım hatasıyla oluşmuş hâline benziyor mu? Bir harf eksik/fazla
    (Öğrencilr), iki harfin yeri değişmiş ya da sık karıştırılan bir harf yanlış yazılmışsa (Kitablar) evet.
    İlk harfi farklı ya da alakasız bir harf değişmişse (Köçürme / Göçürme, Köpürme) özel isim sayılır."""
    a, b = tr_kucuk(kelime), tr_kucuk(oneri)
    if abs(len(a) - len(b)) == 1:
        kisa, uzun = (a, b) if len(a) < len(b) else (b, a)
        return any(uzun[:i] + uzun[i + 1:] == kisa for i in range(1, len(uzun)))
    if len(a) != len(b):
        return False
    farklar = [i for i in range(len(a)) if a[i] != b[i]]
    if len(farklar) == 2 and a[farklar[0]] == b[farklar[1]] and a[farklar[1]] == b[farklar[0]]:
        if farklar[1] == farklar[0] + 1 and farklar[0] > 0:
            return True                                                    # yan yana iki harfin yeri değişmiş
        return any(a[farklar[0]] in k and a[farklar[1]] in k for k in KARISAN_HARFLER)   # keşistir / kesiştir
    if len(farklar) != 1:
        return False
    i = farklar[0]
    if i == 0:
        # İlk harf: yalnızca küçük harfle başlayan kelimede Türkçe karakter unutulmuşsa (sehirlerin, onemli).
        # Büyük harfle başlayan kelimede ilk harfi farklı olan ad özel isimdir (Köçürme / Göçürme).
        return kelime[:1].islower() and any(a[0] in k and b[0] in k for k in TURKCE_KARAKTER_CIFTLERI)
    return any(a[i] in k and b[i] in k for k in KARISAN_HARFLER)


def degisken_mi(tarama, m, kucuk, sozluk) -> bool:
    """Matematikteki değişkenler ve onlara gelen ekler: x, xa, xn, ab, mx, "a nın" (a'nın)."""
    if sozluk.gecerli_mi(kucuk):
        return False
    if len(kucuk) <= 2 or (len(kucuk) <= 3 and re.search(r"[xqw]", kucuk)):
        return True
    return len(kucuk) <= 4 and bool(re.search(r"(?:^|[\s(])[a-zA-Z]\s+$", tarama[:m.start()]))


def alinti_icinde_mi(metin: str, konum: int) -> bool:
    """Konum tırnak içinde mi? Alıntılar eserin aslındaki yazımla aktarılır ("olub", "tesbit", "münasibdir");
    bu yüzden alıntıdaki kelimelerin yazımı hata sayılmaz."""
    once = metin[:konum]
    if once.count("“") > once.count("”") or once.count('"') % 2:
        return True
    acilis = once.rfind("‘")
    return acilis >= 0 and not re.search(r"’(?![a-zçğıöşüâîû])", once[acilis:])


# Terime gelebilecek ekler: kodon-ların, stoma-dan, karbohidrat-lardır
_EK = re.compile(r"(?:l[ae]r|[ıiuü]m[ıiuü]z|[ıiuü]n[ıiuü]z|l[ıiuü]k?|s[ıiuü]z|[nsy]?[ıiuüae]|[nsy]?[ıiuü]n|n?[dt][ae]n?|[dt][ıiuü]r?"
                 r"|y?l[ae]|n?c[ae]|ki|s[ae]l|l[ae]ş\w*|l[ae]n\w*|m[ae]\w*|[ıiuü]?[lnrş]\w{0,8}|m[ıiuü]ş|n){1,5}")


def terim_mi(kucuk: str, terimler) -> bool:
    """Kelime bilim terimleri listesindeki bir terim ya da onun ekli hâli mi? (kodonların, elektroskopa)"""
    if kucuk in terimler:
        return True
    for i in range(len(kucuk) - 1, 2, -1):
        kok, ek = kucuk[:i], kucuk[i:]
        sert = kok[:-1] + {"b": "p", "c": "ç", "d": "t", "ğ": "k"}.get(kok[-1], kok[-1])      # lipidi / lipiti, mastifi
        if (kok in terimler or sert in terimler) and _EK.fullmatch(ek) and (
                len(kok) > 3 or re.match(r"l[ae]r", ek) or ek in ("i", "ı", "in", "ın")):
            return True
    return False


_EK_BASI = re.compile(r"[ıiuüae](?:n|m|ya|ye|yla|yle|n[ıiuü]n|nd[ae]n?|n[ae]|n[ıiuü]|m[ıiuü]z\w*|n[ıiuü]z\w*)?$")


def yumusama_mi(kucuk: str, sozluk) -> bool:
    """Sonu yumuşayan ya da yumuşamayan yabancı kökler sözlükte yanlış kayıtlı olabilir: mevcudu, nohutun, katakomba.
    Kökü doğru bir isimse ve öbür yazılışı ("nohudun") da sözlükte yoksa hata denemez. Kitapı: kitabı doğrudur, hatadır."""
    if re.match("nohut|cirit|mevcud", kucuk) and _EK_BASI.match(re.sub("^(?:nohut|cirit|mevcud)", "", kucuk)):
        return True                                                       # nohutu da nohudu da yaygın
    for i in range(3, len(kucuk) - 1):
        h, ek = kucuk[i], kucuk[i + 1:]
        if not _EK_BASI.match(ek):
            continue
        kok = kucuk[:i]
        if h in "bcd":
            sert = kok + {"b": "p", "c": "ç", "d": "t"}[h]                 # dersde, sınıfda: kök değil, -de eki
            if len(kok) >= 4 and not sozluk.sozlukte_var_mi(kok) and sozluk.sozlukte_var_mi(sert) and sozluk.dogru_yazilmis_mi(sert):
                return True
        elif h in "pçt" and kucuk[i - 1] not in "aı" and sozluk.dogru_yazilmis_mi(kok + h) and not sozluk.dogru_yazilmis_mi(
                kok + {"p": "b", "ç": "c", "t": "d"}[h] + ek):
            return True
    return False


def bozuk_i_mi(govde: str, sozluk) -> bool:
    """HARITASI, DENIZ: bazı başlık yazı tiplerinde İ harfi I çıkar. I'ların bir kısmı İ okununca doğruysa hata değildir."""
    yerler = [i for i, h in enumerate(govde) if h == "I"][:6]
    for secim in itertools.product((False, True), repeat=len(yerler)):
        harfler = list(govde)
        for i, degis in zip(yerler, secim):
            harfler[i] = "İ" if degis else "I"
        if sozluk.dogru_yazilmis_mi(tr_kucuk("".join(harfler))):
            return True
    return False


def yabanci_mi(kelime: str, sozluk) -> bool:
    """Kelime Türkçe değil mi: sözlükte yok ve bilinen bir kelimenin yazım hatasına da benzemiyor."""
    k = tr_kucuk(kelime)
    return (len(k) >= 2 and not kelime.isupper() and k not in BIRIMLER and not sozluk.dogru_yazilmis_mi(k)
            and not sozluk.gecerli_mi(k) and not any(yazim_hatasina_benzer(kelime, o) for o in sozluk.oneriler(k)))


@lru_cache(maxsize=1)
def _ingilizce_sozluk():
    """Yalnızca yan yana iki yabancı kelime görülünce yüklenir."""
    return Dictionary.from_files(str(Path(spylls.__file__).parent / "hunspell" / "data" / "en" / "en_US"))


def ingilizce_mi(kelime: str, sozluk) -> bool:
    """Türkçede olmayan ama İngilizce sözlükte bulunan kelime: rail, gun, direct, current"""
    k = tr_kucuk(kelime)
    return bool(re.fullmatch(r"[a-z]{3,}", k)) and not sozluk.dogru_yazilmis_mi(k) and _ingilizce_sozluk().lookup(k)


def yabanci_soz_icinde_mi(metin: str, m, sozluk) -> bool:
    """Yabancı bir sözün ya da okunuşunun parçası mı? Kelimenin yazımı Türkçe kurallarına göre denetlenmez.
      * yanındaki kelime de yabancı:         rail gun, head up display, Canis lupus familiaris
      * ayraç içinde okunuş:                  global positioning system (globıl pozişıning sisstem), Allenby [Alenbi]"""
    once, sonra = metin[:m.start()], metin[m.end():]
    sol, sag = re.search(rf"([{HARFLER}]{{2,}}) $", once), re.match(rf" ([{HARFLER}]{{2,}})", sonra)
    if any(k and k.group(1).islower() and yabanci_mi(k.group(1), sozluk) for k in (sol, sag)):
        return True
    if any(k and ingilizce_mi(k.group(1), sozluk) for k in (sol, sag)) and ingilizce_mi(m.group(), sozluk):
        return True                                                        # rail gun, direct current
    if (sol and m.group()[0].islower() and sol.group(1)[0].isupper() and yabanci_mi(sol.group(1), sozluk)
            and re.search(r"[(\[]\s*$", once[:sol.start()])):
        return True                                                        # (Lyciasalamandra antalyana)
    ac = max(once.rfind("("), once.rfind("["))
    if ac < 0 or max(once.rfind(")"), once.rfind("]")) > ac:
        return False
    kapa = re.search(r"[)\]]", sonra)
    if not kapa or len(once) - ac + kapa.start() > 90:
        return False
    icerik = KELIME_RE.findall(metin[ac + 1:m.end() + kapa.start()])
    if any(yabanci_mi(k, sozluk) for k in icerik if k != m.group()):
        return True
    # Ayraç içinde tek başına duran yabancı karşılık: sadakate (fides), çatal kaldıraç (fork-lift), (born dijital)
    if len(icerik) <= 2 and not any(sozluk.dogru_yazilmis_mi(t) for t in turkce_karakterli(tr_kucuk(m.group()))) and (
            len(icerik) == 1 and len(m.group()) <= 6 or ingilizce_mi(m.group(), sozluk)):
        return True
    # Ayraçtan önceki kelime yabancı ya da ayraçtakine okunuşça benziyor: kliring (kıliring), stand-by (sitend-bay)
    onceki = re.search(rf"([{HARFLER}-]{{2,}})\s*$", metin[:ac])
    return bool(onceki) and (yabanci_mi(onceki.group(1), sozluk) or (
        len(icerik) <= 3 and len(m.group()) >= 5 and difflib.SequenceMatcher(
            None, tr_kucuk(onceki.group(1)), tr_kucuk(metin[ac + 1:m.end() + kapa.start()])).ratio() >= 0.75))


def kelimeleri_denetle(sayfa, par_no, metin, veri, sozluk, tdk=None, belge_ozel=frozenset(), matematik=False,
                       pdf=False) -> list[Bulgu]:
    """veri: Denetleyici'nin kelime listeleri (argo, yanlislar, ozel_isimler, izinli_kokler)."""
    bulgular = []
    tarama = adresleri_ort(metin)
    kaynakca = bool(KAYNAKCA_RE.search(metin))      # kaynakçada yabancı ad ve başlıklar olur: yazımına bakılmaz

    def bulgu(kriter, kelime, aciklama, oneri, m):
        bulgular.append(Bulgu(sayfa, par_no, kriter, kelime, aciklama, oneri, baglam_al(metin, m.start(), m.end())))

    # Her kelime kendi başına ele alınır; kelimeler birleştirilip anlam aranmaz.
    for m in KELIME_RE.finditer(tarama):
        if kelime_parcasi(tarama, m):
            continue
        govde = kelime_govdesi(m.group())
        kucuk = tr_kucuk(govde)
        adaylar = tdk_adaylari(kucuk, sozluk)
        # Kelimenin kendisi bir sözlük maddesiyse yalnızca kendisine bakılır: "ama", "am + a" diye de çözümlenir.
        bakilacak = (kucuk,) if kucuk in adaylar else adaylar

        # --- Kriter 1: Argo ---
        # PDF'te bölünen kelimenin parçası argo bir kelimeye denk gelebilir ("kul-lan" -> "lan"): kısa olanlar atlanır.
        if pdf and len(kucuk) <= 3:
            kopmus_parca = True
        else:
            kopmus_parca = False
        if tdk and not kopmus_parca:
            tdk_argo = next((tdk.sozluk(a) for a in bakilacak if (tdk.sozluk(a) or {}).get("argo")), None)
            # "sayı atar" atmak, "bir iple" ip kelimesidir: argo olmayan bir okunuşu varsa argo sayılmaz.
            okunuslar = [b for b in map(tdk.sozluk, adaylar) if b and b["var"]]
            if tdk_argo and all(b["argo"] for b in okunuslar):
                bulgu("ARGO", govde, f"“{govde}” TDK Güncel Türkçe Sözlük'te argo ya da kaba söz olarak geçiyor "
                      f"(anlamı: {tdk_argo['argo_anlam']}). Ders kitabında kullanılmamalı.", ARGO_ONERI, m)
                continue
        if not kopmus_parca and (kucuk in veri.argo or any(a in veri.argo for a in bakilacak)):
            if govde[0].isupper() and not govde.isupper() and (re.search(r"[a-zçğıöşü,] $", tarama[:m.start()])
                                                               or re.match(rf" [{BUYUK_HARF}][{HARFLER}]", tarama[m.end():])):
                continue                                                          # Gürcü ve Abaza kuvvetleri: halk adı
            bulgu("ARGO", govde, f"“{govde}” argo, kaba ya da gündelik konuşma diline ait bir söz. "
                  "Ders kitabında kullanılmamalı.", ARGO_ONERI, m)
            continue

        # --- Kriter 2: Yazım ---
        # Künyedeki büyük harfli soyadlar (Ali HEMDE, Ali BAYANDUR) yazım yanlışı sayılmaz.
        if (govde.isupper() and len(govde) >= 2 and not sozluk.gecerli_mi(kucuk)
                and ad_soyad_icinde_mi(tarama, m, sozluk)):
            continue
        # (a) Sık yapılan yanlışlar; çekimli hâlleri de yakalanır: yanlızca -> yalnızca, herşeyi -> her şeyi
        dogru = veri.yanlislar.get(kucuk)
        if dogru is None:
            dogru = next((veri.yanlislar[a] + kucuk[len(a):] for a in adaylar
                          if a in veri.yanlislar and kucuk.startswith(a)), None)
        if dogru is not None and govde[0].isupper() and not govde.isupper() and (
                ozel_ad_baglami_mi(tarama, m) or re.match(rf"(?: [{BUYUK_HARF}][{HARFLER}]+){{2}}", tarama[m.end():])):
            dogru = None                                                  # Tarım Makinaları Dergisi: kurum adı
        if dogru is not None and kucuk not in veri.yanlislar and yumusama_mi(kucuk, sozluk):
            dogru = None                                                  # mevcudu: mevcut'un doğru ekli hâli
        if dogru is not None:
            dogru = tr_buyuk(dogru) if govde.isupper() else tr_buyuk_ilk(dogru) if govde[0].isupper() else dogru
            bulgu("YAZIM", govde, f"“{govde}” sık yapılan bir yazım yanlışı.", dogru, m)
            continue

        # (b) Denetlenmeyenler
        tamami_buyuk = govde.isupper()
        if (len(govde) < 2 or kaynakca or kucuk in BIRIMLER or kucuk.startswith(veri.izinli_kokler)
                or UZATMA_RE.search(kucuk)                                        # İnanılmaaaaz
                or degisken_mi(tarama, m, kucuk, sozluk)                           # xa, xn, a nın
                or (tamami_buyuk and len(govde) < BUYUK_DENETIM_UZUNLUK)):        # PDF, TDK, NATO
            continue
        if not tamami_buyuk and re.search(rf"[{BUYUK_HARF}]", govde[1:]) and not sozluk.sozlukte_var_mi(kucuk):
            continue                                                              # iOS, bölümNo, KWrite
        kesmeli = govde != m.group()
        if tarama[m.start() - 1:m.start()] == "@":
            continue                                                              # @mehmet: kullanıcı adı
        if not tamami_buyuk and not sozluk.dogru_yazilmis_mi(kucuk) and terim_mi(kucuk, veri.terimler):
            continue                                                              # sin, kodonların, elektroskopa
        if re.fullmatch(rf"[a-zçğıöşü]{{1,2}}[{BUYUK_HARF}]+", govde):
            continue                                                              # pH'ın, mRNA'nın
        # PDF'te satırda bölünüp birleşememiş kelimenin iki yarısı: "mikroplas- tikler", "zaman- larda"
        if (pdf and not sozluk.dogru_yazilmis_mi(kucuk)
                and ((govde[0].islower() and re.search(rf"(?:^|{AYRI_YER})\s*$", tarama[:m.start()]))   # parça yarım kelimeyle başlıyor
                     or re.match(r"[-\xad]\s", tarama[m.end():]) or re.search(rf"[{HARFLER}][-\xad]\s+$", tarama[:m.start()]))):
            continue
        if kucuk.endswith(("mağa", "meğe", "mağı", "meği")) and len(kucuk) >= 6:
            continue                                                              # yaşamağa, etmeği: eski metin
        kesmeli_tam = tr_kucuk(m.group()).replace("’", "'")
        buyuk_baslar = govde[0].isupper() and not tamami_buyuk
        if tamami_buyuk and (kesmeli or sozluk.gecerli_mi(kucuk) or bozuk_i_mi(govde, sozluk)):
            continue                                       # TÜRKİYE'DE, BÖLÜM; STRATEJIK: PDF'te İ harfi I çıkmış

        # (c) Özel isimler
        if buyuk_baslar and kesmeli:
            # Ankara'de: özel isim doğru ama kesmeden sonraki ek ünlü uyumuna aykırı
            ek = re.split(r"['’]", m.group(), maxsplit=1)[-1]
            if (sozluk.ozel_isim_mi(kucuk) and not re.search(r"[qwx]", kucuk) and not sozluk.gecerli_mi(kesmeli_tam)
                    and (kucuk in veri.ozel_isimler or kucuk in ILLER)          # Baumgartner'ın, Zühal'in doğrudur
                    and unlu_uyumu_bozuk_mu(govde, ek) and not ozel_ad_baglami_mi(tarama, m)):
                bulgu("YAZIM", m.group(), "Özel isme gelen ek, ismin son hecesine uymuyor (ünlü uyumu bozuk).",
                      "Eki ünlü uyumuna göre düzeltin (Ankara'da, Ahmet'e gibi).", m)
            continue                                                              # Newton'un
        if buyuk_baslar and sozluk.ozel_isim_mi(kucuk):
            dogrusu = sozluk.kesmesiz_ozel_isim(kucuk)
            listedeki = any(a in veri.ozel_isimler for a in adaylar) or kucuk in veri.ozel_isimler
            if dogrusu and listedeki and not re.match(rf"[ ]+[{BUYUK_HARF}]", tarama[m.end():]):   # Fevziye Lisesi
                bulgu("YAZIM", govde, "Özel isimlere gelen ekler kesme işaretiyle ayrılır.", dogrusu, m)
            continue                                                              # Ankara, Ayşe
        if buyuk_baslar and govde in belge_ozel:
            continue                                                              # metinde özel isim olarak ayrıldı
        if (buyuk_baslar or tamami_buyuk) and not sozluk.sozlukte_var_mi(kucuk) and ozel_ad_baglami_mi(tarama, m):
            continue                                                              # Weser (Viza), Kuşar şehri
        if (buyuk_baslar or tamami_buyuk) and not sozluk.sozlukte_var_mi(kucuk) and ad_soyad_icinde_mi(tarama, m, sozluk):
            continue                                                              # Dr. Gülbike YILDIRIM

        # Alıntıdaki ve şapkalı eski yazımlı kelimeler (nasîb, kirâmım) eserin aslındaki gibi aktarılır.
        if alinti_icinde_mi(tarama, m.start()) or re.search("[âîû\u0302]", kucuk):
            if not sozluk.dogru_yazilmis_mi(kucuk):
                continue
        # İki ünsüzle başlayan (mlay, grid, drone) ya da q, w, x içeren küçük harfli kelime Türkçe değildir ya da
        # PDF'te bölünmüş bir parçadır; yazımına bakılmaz.
        if (not buyuk_baslar and not tamami_buyuk and not sozluk.dogru_yazilmis_mi(kucuk)
                and (re.match(rf"[{UNSUZLER}]{{2}}", kucuk) or re.search(r"[qwx]", kucuk))):
            continue
        # Hemen ardından açıklaması gelen kelime bilerek kullanılmış bir terimdir: "sıçgan (sıçan)", "toygun denilen",
        # "salyane adı verilen". Kitap bu kelimeyi tanıtıyordur; yazım hatası sayılmaz.
        if not sozluk.dogru_yazilmis_mi(kucuk) and TERIM_ACIKLAMA_RE.match(tarama[m.end():]):
            continue

        # (d) Sözlük kararı. TDK asıl kaynaktır; ulaşılamazsa Hunspell ve Zemberek kullanılır.
        tdk_bilgileri = [tdk.sozluk(a) for a in adaylar] if tdk else []
        tdk_ulasilamadi = (not tdk) or any(b is None for b in tdk_bilgileri)
        tdk_biliyor = any(b and b["var"] for b in tdk_bilgileri)
        bilinen = sozluk.gecerli_mi(kucuk) or tdk_biliyor

        if kesmeli and not buyuk_baslar:
            # okul'da: özel isim olmayan kelimeye gelen ek kesmeyle ayrılmaz. Sözlükte olmayan yabancı terim
            # (framework'tür) ve eski yazımlar (şer'i, san'at) atlanır.
            ek = re.split(r"['’]", m.group(), maxsplit=1)[-1]
            if len(re.findall(r"\b[A-ZÇĞİÖŞÜ] ", tarama[:m.start()])) >= 3:
                continue                                                          # harita etiketi: H İ N T su’nun
            if (bilinen and not sozluk.ozel_isim_mi(kucuk) and not sozluk.serbest_mi(kucuk)
                    and kesmeli_tam not in KESMELI_KELIMELER and tr_kucuk(ek) in YAYGIN_EKLER
                    and not alinti_icinde_mi(tarama, m.start()) and not re.search(r"[âîû]", kesmeli_tam)
                    and not re.search(r"-\s*$", tarama[:m.start()])):
                bulgu("YAZIM", m.group(), "Kesme işareti yalnızca özel isimlere gelen ekleri ayırır; bu kelime özel isim değil.",
                      m.group().replace("'", "").replace("’", ""), m)
            continue
        if not buyuk_baslar and not tamami_buyuk and not sozluk.gecerli_mi(kucuk) and tr_buyuk_ilk(kucuk) in belge_ozel:
            continue                                                              # cache: metinde Cache olarak da geçiyor

        # Baş harfi kopmuş kelime parçası: "erçek" (süslü büyük G ayrı yazılmış), "şullarına" (ko-şullarına). Yalnızca
        # PDF'te olur: başına bir iki harf eklenince doğru bir kelime oluyorsa kelime satır ya da sütunda bölünmüştür.
        # Bu kontrol pahalı olduğu için yalnızca bildirilecek kelimelerde, bildirmeden hemen önce yapılır.
        def kopmus_parca_mi():
            return (pdf and not buyuk_baslar and not tamami_buyuk and len(kucuk) >= 3
                    and not sozluk.dogru_yazilmis_mi(kucuk)
                    and not any(sozluk.dogru_yazilmis_mi(t) for t in turkce_karakterli(kucuk))   # onemli -> önemli
                    and (any(sozluk.dogru_yazilmis_mi(h + kucuk) for h in TR_HARFLER)
                         or any(sozluk.dogru_yazilmis_mi(u + s + kucuk) for u in UNSUZLER for s in UNLULER)))
                                                                      # lenek (ge-lenek), şullar (ko-şullar)

        # ahmet, ankarada: özel isim küçük harfle yazılmış (kitablarını gibi yazım hatası da olabilir)
        # Yalnızca veri/ozel_isimler.txt listesindeki adlar için bildirilir; sözlükte özel isim olarak da geçen
        # sıradan kelimeler (grid, drone, mehir, yörük) hata sayılmaz.
        listede = ((kucuk in veri.ozel_isimler or any(a in veri.ozel_isimler for a in adaylar))
                   and not yabanci_soz_icinde_mi(tarama, m, sozluk))
        if not tamami_buyuk and not buyuk_baslar and listede and sozluk.ozel_isim_mi(kucuk):
            if kopmus_parca_mi():
                continue
            oneriler = [sozluk.kesmesiz_ozel_isim(kucuk) or tr_buyuk_ilk(kucuk)]
            oneriler += yazim_onerileri(kucuk, sozluk, None if tdk_ulasilamadi else tdk)
            bulgu("YAZIM", govde, f"“{govde}” bir özel isme benziyor; özel isimler büyük harfle başlar. "
                  "Özel isim değilse kelime yanlış yazılmış olabilir.",
                  ", ".join(dict.fromkeys(oneriler)), m)
            continue
        if sozluk.serbest_mi(kucuk) or tdk_biliyor or sozluk.dogru_yazilmis_mi(kucuk):
            continue                                                              # mı, misin, km; doğru kelime

        # lhlamur: PDF'te büyük I harfi küçük L gibi çıkabilir (Ihlamur). "ı" ile okununca doğruysa hata değildir.
        if kucuk[0] == "l" and sozluk.dogru_yazilmis_mi("ı" + kucuk[1:]):
            continue

        # Türkçede hiçbir kelime ğ ile başlamaz: "ğundan" satırda bölünmüş bir kelimenin parçasıdır.
        if kucuk[0] == "ğ":
            continue

        if yabanci_soz_icinde_mi(tarama, m, sozluk) or yumusama_mi(kucuk, sozluk):
            continue
        # Osmanlıca tamlama: sürc-i lisân, verd-i nâz, çâre-i hasen, Şükri-yi Bitlisî
        if re.match(r"-y?[ıiuü]\b", tarama[m.end():]) or re.search(r"-y?[ıiuü]\s+$", tarama[:m.start()]):
            continue
        # Cümle ortasında büyük harfli kısa kelime addır: "oğulları İlek", "merkezi Semendire". Bilinen bir özel adın
        # yanlışı ("Anadlu") ya da yalnızca harf işareti eksik kelime değilse.
        if (buyuk_baslar and len(govde) <= 9 and re.search(r"[a-zçğıöşü,] $", tarama[:m.start()])
                and not any(sozluk.ozel_isim_mi(o) or yazim_hatasina_benzer(govde, o) for o in sozluk.oneriler(kucuk))
                and not any(sozluk.dogru_yazilmis_mi(t) for t in turkce_karakterli(kucuk))):
            continue
        # PDF'te aralığı açılmış tireyle bölünen kelime: "sınıflandırabil - ceksiniz"
        yarim = re.search(rf"([{HARFLER}]+) ?[-\xad] $", tarama[:m.start()])
        if pdf and yarim and sozluk.dogru_yazilmis_mi(tr_kucuk(yarim.group(1)) + kucuk):
            continue
        # Harita etiketi: "H İ N T su’nun" gibi aralıklı yazılmış adın sonu
        if pdf and re.search(r"(?:^|\s)[A-ZÇĞİÖŞÜ] $", tarama[:m.start()]) and kesmeli:
            continue
        # Bilerek uzatılmış kısa söz: çook, eveet
        if len(kucuk) <= 5 and re.search(r"([aeıioöuü])\1", kucuk) and sozluk.dogru_yazilmis_mi(re.sub(r"([aeıioöuü])\1", r"\1", kucuk)):
            continue
        # Ünsüz yumuşaması tartışmalı uzun yabancı kelimeler: elektrotudur, periskopundan. Yazım yanlışı denemez.
        if any(kucuk[i] in "pçtk" and i >= 7 and sozluk.dogru_yazilmis_mi(kucuk[:i + 1])
               and sozluk.dogru_yazilmis_mi(kucuk[:i] + {"p": "b", "ç": "c", "t": "d", "k": "ğ"}[kucuk[i]] + kucuk[i + 1:])
               for i in range(len(kucuk) - 1)):
            continue
        # PDF'te aynı paragraftaki öbür yarısı başka bir satıra karışmış kelime: "ihtiya" ... "cını"
        if pdf and any(len(k) >= 3 and not sozluk.dogru_yazilmis_mi(tr_kucuk(k))
                       and (sozluk.dogru_yazilmis_mi(tr_kucuk(k) + kucuk) or sozluk.dogru_yazilmis_mi(kucuk + tr_kucuk(k)))
                       for k in set(re.findall(rf"[{HARFLER}]+", tarama)) if tr_kucuk(k) != kucuk):
            continue

        oneriler = yazim_onerileri(kucuk, sozluk, None if tdk_ulasilamadi else tdk)
        aciklama = f"“{govde}” Türkçe sözlükte bulunamadı; yanlış yazılmış olabilir."
        # Emin olunmayan kelime hata sayılmaz: sözlükte olmayan bir kelime ancak bilinen bir kelimenin yazım hatasına
        # benziyorsa (guzel -> güzel, öğrencilr -> öğrenciler) bildirilir. Hiçbir kelimeye benzemeyen kelime terim,
        # eski kelime, yabancı ad ya da PDF'ten bozuk çıkmış bir parçadır; hata uydurulmaz.
        oneriler = [o for o in oneriler if yazim_hatasina_benzer(govde, o)]
        if not oneriler or kopmus_parca_mi():
            continue
        if tamami_buyuk or (buyuk_baslar and not cumle_basi_mi(tarama, m.start())):
            # Cümle ortasında büyük harfli bilinmeyen kelime özel isim ya da kısaltma olabilir: yalnızca bilinen bir
            # kelimeye çok benziyorsa (Öğrencilr -> öğrenciler) bildirilir. Tırnak içindeki adlar atlanır.
            # Ad gibi duran kelime (Köçürme, Gümüştepe) bir yazım hatasına benzemiyorsa özel isim sayılır.
            if tarama[m.start() - 1:m.start()] in ('"', "“"):
                continue
            aciklama = f"“{govde}” sözlükte yok ama bilinen bir kelimeye çok benziyor. Özel isim değilse yanlış yazılmış."
        elif buyuk_baslar:
            # Cümle başında büyük harfle başlayan, sözlükteki hiçbir kelimeye benzemeyen kelime özel isimdir
            # (Fahrünnisa). Bilinen bir kelimeye benziyorsa (Herkez, Guzel) yazım hatası olarak bildirilir.
            aciklama = f"“{govde}” Türkçe sözlükte bulunamadı; yanlış yazılmış ya da bir özel isim olabilir."
        if tamami_buyuk:
            oneriler = [tr_buyuk(o) for o in oneriler]
        elif buyuk_baslar:
            oneriler = [tr_buyuk_ilk(o) for o in oneriler]
        bulgu("YAZIM", govde, aciklama, ", ".join(oneriler), m)
    return bulgular
