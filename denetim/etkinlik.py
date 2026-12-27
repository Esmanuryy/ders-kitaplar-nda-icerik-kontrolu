"""
Başlığı olmayan soru ve yönergeleri tanıma (Türkçe kitaplar).

pdf.py etkinlikleri başlığından tanır ("Sıra Sizde", "3. ETKİNLİK", "Hazırlık"). Ama her kitap başka bir başlık kullanır,
bazı sorular da konu anlatımının arasında başlıksız durur. Bu modül başlığa bakmaz; metnin kendisine bakar:
  * yönerge            : "Düşüncelerinizi açıklayınız.", "Görselleri boyayalım."
  * soru               : "3. Aileniz sizin için neden önemlidir?"
  * boşluk doldurma    : "Uzayı merak ettiği için ............. olmak istiyordu."
  * şıklar, doğru/yanlış: "B) Yalnız II", "(   ) Bir yıl 365 gündür."
Konu anlatan paragrafın sonuna yönerge eklenmişse yalnızca yönerge çıkarılır, anlatım denetlenir.
"""

import re

from .metin import tr_kucuk

# Yönergelerde geçen fiiller. Hikâyelerdeki "Buyurunuz.", "Parka gidelim." gibi sözler yönerge sayılmasın diye
# numarasız metinde yalnızca bu fiillere bakılır.
_FIIL = (r"(?:yaz|cevapla|yanıtla|açıkla|işaretle|tartış|incele|belirle|belirt|eşleştir|tamamla|doldur|boya|çiz|yapıştır|karşılaştır"
         r"|değerlendir|yorumla|paylaş|araştır|sırala|listele|sınıflandır|gruplandır|grupla|gözlemle|ölç|hesapla|göster|oluştur"
         r"|hazırla|tasarla|planla|uygula|tekrarla|dinle|izle|oku|okut|söyle|anlat|ifade ed|not ed|kontrol ed|tespit ed|tahmin ed"
         r"|dikkat ed|takip ed|elde ed|ziyaret ed|sorgula|örneklendir|örnek ver|örnekler ver|bul|bulun|seç|kes|say|yap|çöz|kullan"
         r"|canlandır|sun|yararlan|çıkar|çıkarım yap|özetle|ilişkilendir|gerekçelendir|savun|kaydet|düzenle|ayır|topla|özen göster"
         r"|konuş|düşün|ekle|çevir|kur|kanıtla|ispatla|bulmaya çalış|ulaş|erişe?|yerleştir|birleştir|daire içine al|altını çiz"
         r"|düzelt|tanıt|sergile|sor|göz gezdir|göz at|gözden geçir|yansıt|çözümle|analiz ed|keşfed|dene|tamamlamaya çalış|yer ver|unut|destekle|saygı duy|özen göster|tahmin et|çalış|geri bildirim ver)")
_EMIR = r"(?:m[ae])?(?:(?:y?[ıiuü]n[ıiuü]z)|(?:y?[ae]l[ıi]m))"
YONERGE_CUMLESI_RE = re.compile(rf"\b{_FIIL}{_EMIR}\s*(?:\([^)]*\)\s*)?[.:!…)]*\s*$")
KAREKOD_RE = re.compile(r"\bkarekod\w*\b.*\b(?:ulaş|eriş|izle|dinle|incele|oku|çöz|yap)\w*(?:siniz|sınız|sunuz|[ae]l[ıi]m|iriz|ırız|iniz|ınız)?\s*[.!]?\s*$")
# Numaralı ya da maddeli satırda her emir yönergedir: "3. Çubuğu masaya koyunuz."
HER_EMIR_RE = re.compile(r"[a-zçğıöşü](?:ınız|iniz|unuz|ünüz|[ae]lım|[ae]lim)\s*[.:!]*\s*$")
NUMARALI_RE = re.compile(r"^\W*(?:\d{1,2}\s*[.)-]|[A-Za-zÇĞİÖŞÜçğıöşü]\s*[.)])\s+|^[-–•➣➠➤►▶✓*]\s*")
SORU_NO_RE = re.compile(r"^\d{1,2}\s*[.)]\s*")
SIK_RE = re.compile(r"^\(?([A-E])\s*[).]\s")
KUCUK_SIK_RE = re.compile(r"^([a-eçğ])\s*\)")
DOGRU_YANLIS_RE = re.compile(r"^(?:\d+[.)]\s*)?\((?:[\s_]*|\s*(?:[.]{4,}|…{2,})\s*)\)|^\(?[DY]\s*/\s*[DY]\)?\b")
BOSLUK_RE = re.compile(r"\.{6,}|…{3,}|(?:…[.…]*){3,}|_{4,}")
ICINDEKILER_RE = re.compile(r"(?:\.{4,}|…{2,}|\. \. \.)[.…\s]*\d{1,3}\b")
OGRENCIYE_SORU_RE = re.compile(r"\b(?:sizce|sizin|size|(?:düşün|bil|gör|duy|hisset|yap)\w*[sn][ıiuü]n[ıiuü]z|(?:olabilir|söylenebilir) mi)\b"
                               r"|\b(?:aşağıda|yukarıda|görsel|verilen|metin|metne|metnin)\w*\b")
# Bu sözler geçen yönergenin altındaki metin sorunun parçasıdır: "Aşağıdaki metni okuyup soruları cevaplayınız."
METNE_BAGLI_RE = re.compile(r"\b(?:aşağıda|yukarıda|verilen|metin|metne|metni|oku|inceleye|yararlan|soruları|soruyu|problem|uygulama|etkinli)\w*")
KOK_RE = re.compile(r"\b(?:hangisi|hangileri|hangisinde|hangilerinde|kaçtır|nedir|nelerdir|kaç \w+)\w*\b.*\?")
CUMLE_ARASI_RE = re.compile(r"(?<=[\wçğıöşü”\"’)]{3}[.!?:])\s+(?=[A-ZÇĞİÖŞÜ“\"•\d(])")
TIRNAK_RE = re.compile(r"“[^”]*”|\"[^\"]*\"|‘[^’]*’")
UZUN_ANLATIM = 40                # numaralı bir sorunun ardından gelen bu kadar kelimelik düz yazı konu anlatımıdır
EN_AZ_ANLATIM = 12               # yönergeler çıkınca bu kadar kelime kalıyorsa kalan metin konu anlatımıdır


def yonerge_mi(cumle: str, numarali=False) -> bool:
    k = tr_kucuk(TIRNAK_RE.sub("“”", cumle)).strip()
    if re.search(r"[a-zçğıöşü](?:ınız|iniz|unuz|ünüz)\s*[.:]*\s*$", k) and len(k.split()) >= 4 and "“" not in k and not re.match(r"[–—-]", k):
        return True                                                 # "Konu dışına çıkmayınız.", "Son hâlini veriniz."
    return bool(YONERGE_CUMLESI_RE.search(k) or KAREKOD_RE.search(k) or numarali and HER_EMIR_RE.search(k))


def kalan_anlatim(metin: str) -> str:
    """Metinden yönergeleri ve soruları çıkarır; konu anlatımı kalıyorsa onu, kalmıyorsa boş metin döndürür."""
    if ICINDEKILER_RE.search(metin):
        return metin
    uzun_kaynak = len(metin.split()) > 120 and len(BOSLUK_RE.findall(metin)) == 1      # yazıtın okunamayan yeri: Tatar………
    if BOSLUK_RE.search(metin) and not uzun_kaynak or DOGRU_YANLIS_RE.match(metin):
        return ""
    if re.match(r"[–—“\"]", metin):                                 # konuşma çizgisi ya da alıntı: okuma metni
        return metin
    numarali = bool(NUMARALI_RE.match(metin))
    cumleler = CUMLE_ARASI_RE.split(metin)
    emir = [yonerge_mi(c, numarali) for c in cumleler]
    if not any(emir):
        k = tr_kucuk(metin)
        soru = metin.rstrip().endswith("?")
        if soru and (SORU_NO_RE.match(metin) or KUCUK_SIK_RE.match(metin) or KOK_RE.search(k) and OGRENCIYE_SORU_RE.search(k)
                     or len(cumleler) == 1 and OGRENCIYE_SORU_RE.search(k)):
            return ""
        return metin
    if numarali:
        son = max(i for i, e in enumerate(emir) if e)
        devam = " ".join(cumleler[son + 1:])
        if len(devam.split()) >= UZUN_ANLATIM and "?" not in devam and not METNE_BAGLI_RE.search(tr_kucuk(" ".join(cumleler[:son + 1]))):
            return devam                                            # "2. … Açıklayınız." + konu anlatımı
        if any(len(c.split()) > 3 for c, e in zip(cumleler, emir) if e) or "?" in metin:
            return ""                                               # tek sözlük "ARAŞTIRINIZ" kutusu maddeyi soru yapmaz
    # "… olabilir? Açıklayınız.": yönergenin önündeki sorular da onun parçasıdır.
    for i in range(len(cumleler) - 2, -1, -1):
        if emir[i + 1] and cumleler[i].rstrip().endswith("?"):
            emir[i] = True
    kalan = [c for c, e in zip(cumleler, emir) if not e]
    kelime = sum(len(c.split()) for c in kalan)
    if kelime < EN_AZ_ANLATIM or kelime * 2 < len(metin.split()):
        return ""
    return " ".join(kalan)


def sorulari_ayikla(metinler: list) -> tuple[list, list]:
    """Bir sayfanın paragraflarını ayırır: (denetlenecek metinler, atlanan metinler)."""
    siklar = {m.group(1) for t in metinler for m in [SIK_RE.match(t)] if m and len(t.split()) <= 40}
    test = {"A", "B", "C"} <= siklar                                # sayfada çoktan seçmeli soru var
    kalan, atlanan, kok = [], [], None
    for t in metinler:
        if test:
            if SORU_NO_RE.match(t):
                kok = len(kalan)                                     # soru kökü olabilir; şık gelirse buradan sonrası atılır
            elif SIK_RE.match(t) and len(t.split()) <= 40:
                if kok is not None and sum(len(k.split()) for k in kalan[kok:]) <= 150:
                    atlanan += kalan[kok:]
                    del kalan[kok:]
                kok = None
                atlanan.append(t)
                continue
        govde = kalan_anlatim(t)
        if govde == t:
            kalan.append(t)
            continue
        # Yönergenin ikinci yarısı ayrı parça olarak geldiyse ("Aşağıdaki şekilleri" + "boyayalım.") ilk yarısı da atılır.
        if (not govde and re.match(r"[a-zçğıöşü]", t) and kalan and len(kalan[-1].split()) <= 25
                and not re.search(r"[.!?:…][”\"’)]*$", kalan[-1])):
            atlanan.append(kalan.pop())
        if govde:
            kalan.append(govde)
        atlanan.append(t if not govde else " ".join(c for c in CUMLE_ARASI_RE.split(t) if c not in govde))
    return kalan, atlanan
