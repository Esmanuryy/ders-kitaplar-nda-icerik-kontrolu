"""
Terim olabilecek yazım bulgularını işaretler.

Sayısal ders kitaplarında (biyoloji, kimya...) sözlükte olmayan bilimsel adlar ve terimler çok geçer: Canis
familiaris, pürin, guanin. Bunlar gizlenmez, çünkü gerçek bir yazım hatası da olabilirler; bulgunun yanına
"terim olabilir" notu ve nedeni yazılır. Karar kitabı inceleyen kişide kalır.

İki ipucu kullanılır:
  * Kelime kitapta italik ya da kalın yazılmış (bilimsel adlar italik, tanımı yapılan terimler kalın yazılır).
  * Kelime kitapta ekleriyle birlikte birkaç kez aynı biçimde geçiyor. Gerçek yazım hataları genellikle bir kez
    olur; aynı biçimde tekrar tekrar yazılan kelime büyük olasılıkla bilerek öyle yazılmıştır.
"""

from .metin import kelime_govdesi, tr_kucuk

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
