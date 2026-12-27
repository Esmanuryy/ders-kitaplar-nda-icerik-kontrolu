"""
Terim olabilecek yazım bulgularını işaretler.

Sayısal ders kitaplarında (biyoloji, kimya...) sözlükte olmayan bilimsel adlar ve terimler çok geçer: Canis
familiaris, pürin, guanin. Türkçe kitaplarda bunlar hata listesinden çıkarılır ve "terim sayılan kelimeler" diye
ayrıca gösterilir; böylece kitabı inceleyen kişi onlara da bakabilir.

İki ipucu kullanılır:
  * Kelime kitapta italik ya da kalın yazılmış (bilimsel adlar italik, tanımı yapılan terimler kalın yazılır).
  * Kelime kitapta ekleriyle birlikte birkaç kez aynı biçimde geçiyor. Gerçek yazım hataları genellikle bir kez
    olur; aynı biçimde tekrar tekrar yazılan kelime büyük olasılıkla bilerek öyle yazılmıştır.
"""

from collections import Counter

from .metin import kelime_govdesi, tr_kucuk
from .sayfa_suzgeci import belirgin_yanlis_mi, isaret_yanlisi_mi, sozlukte_yok_mu

EN_AZ_TEKRAR = 3           # kelime ailesi (kök ve ekli biçimleri) kitapta en az bu kadar geçerse terim olabilir
EN_KISA_KOK = 4            # bundan kısa kelimeler aile kökü sayılmaz (yanlışlıkla çok kelimeyi bir araya toplamasın)
EN_UZUN_EK = 4             # italik yazılmış kelimeye en fazla bu kadar harflik ek gelmişse yine terim sayılır

VURGULU_NEDEN = "Kitapta italik ya da kalın yazılmış; bilimsel ad ya da terim olabilir."
TEKRAR_NEDENI = "Kitapta {} kez aynı biçimde geçiyor; bilimsel terim olabilir."


def vurgulu_ekli_mi(kelime, vurgulu) -> bool:
    """Kelime, kitapta italik ya da kalın yazılmış bir kelimenin ekli hâli mi (tigris -> tigrisin)?"""
    return any(kelime[:i] in vurgulu for i in range(max(EN_KISA_KOK, len(kelime) - EN_UZUN_EK), len(kelime)))


def terimleri_isaretle(bulgular, vurgulu=frozenset()) -> None:
    """Yazım bulgularından terim olabilecekleri işaretler (Bulgu.terim alanına nedeni yazılır).
    vurgulu: kitapta italik ya da kalın yazılmış kelimeler (küçük harfle)."""
    yazim = [(b, tr_kucuk(kelime_govdesi(b.kelime))) for b in bulgular if b.kriter == "YAZIM" and " " not in b.kelime]
    # Aynı kökten gelen bulgular bir aile sayılır: karbohidrat, karbohidratlar, karbohidratların.
    kokler = sorted({k for _, k in yazim if len(k) >= EN_KISA_KOK}, key=len)
    aile = {}
    for b, kelime in yazim:
        kok = next((k for k in kokler if kelime.startswith(k)), kelime)
        aile[kok] = aile.get(kok, 0) + b.adet
    for b, kelime in yazim:
        if len(kelime) < 3:
            continue
        kok = next((k for k in kokler if kelime.startswith(k)), kelime)
        if kelime in vurgulu or kok in vurgulu or vurgulu_ekli_mi(kelime, vurgulu):
            b.terim = VURGULU_NEDEN
        elif aile[kok] >= EN_AZ_TEKRAR:
            b.terim = TEKRAR_NEDENI.format(aile[kok])


def terimleri_ayir(bulgular):
    """Terim olabilecek "sözlükte yok" bulgularını hata listesinden ayırır. Döndürür: (kalan bulgular, {terim: adet}).
    Yalnızca Türkçe harf farkı olan (gecirgen / geçirgen) ya da bir iki kez geçen, tek harfi yanlış uzun kelimeler
    (etkilemişitir / etkilemiştir) terim değil yazım hatasıdır; kalın yazılmış olsalar da listede kalır."""
    kalan, terimler = [], Counter()
    for b in bulgular:
        if (b.terim and sozlukte_yok_mu(b) and not isaret_yanlisi_mi(b)
                and not (b.adet < EN_AZ_TEKRAR and belirgin_yanlis_mi(b))):
            terimler[b.kelime] += b.adet
        else:
            kalan.append(b)
    return kalan, terimler
