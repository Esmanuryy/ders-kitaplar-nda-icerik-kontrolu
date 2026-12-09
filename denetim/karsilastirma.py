"""
Aynı kitabın iki baskısını karşılaştırır: eski baskıdaki hataların hangileri yeni baskıda düzeltilmiş,
hangileri hâlâ duruyor, yeni baskıda hangi hatalar ortaya çıkmış.

Baskılar arasında sayfa numaraları kayabildiği için bulgular sayfaya göre değil, hata türü ve hatalı
kelimeye göre eşleştirilir (eski baskıda 12. sayfadaki "herkez" yeni baskıda 14. sayfada olabilir).
"""

from .metin import tr_kucuk


def _anahtar(b: dict) -> tuple:
    return b["kriter"], tr_kucuk(b["kelime"].strip())


def _ozet(b: dict) -> dict:
    return {"kriter": b["kriter"], "kelime": b["kelime"], "oneri": b["oneri"], "aciklama": b["aciklama"],
            "baglam": b["baglam"], "sayfa": b["sayfa"], "sayfalar": b.get("sayfalar") or str(b["sayfa"]),
            "adet": b.get("adet", 1)}


def karsilastir(eski: list[dict], yeni: list[dict]) -> dict:
    """eski, yeni: sitenin bulgu listeleri (her bulgu bir sözlük). Sonuç siteye olduğu gibi gönderilir."""
    eski_k, yeni_k = {}, {}
    for liste, hedef in ((eski, eski_k), (yeni, yeni_k)):
        for b in liste:
            a = _anahtar(b)
            if a in hedef:                                  # aynı kelime iki kez geldiyse adetler toplanır
                hedef[a]["adet"] += b.get("adet", 1)
                hedef[a]["sayfalar"] += ", " + (b.get("sayfalar") or str(b["sayfa"]))
            else:
                hedef[a] = _ozet(b)

    duzeltilen = [b for a, b in eski_k.items() if a not in yeni_k]
    yeni_cikan = [b for a, b in yeni_k.items() if a not in eski_k]
    devam = []
    for a, e in eski_k.items():
        if a in yeni_k:
            y = yeni_k[a]
            devam.append({**y, "eski_sayfalar": e["sayfalar"], "eski_adet": e["adet"]})

    sira = {"ARGO": 0, "YAZIM": 1, "NOKTALAMA": 2}
    for liste in (duzeltilen, yeni_cikan, devam):
        liste.sort(key=lambda b: (sira.get(b["kriter"], 9), b["sayfa"]))

    toplam_eski = len(eski_k)
    return {
        "duzeltilen": duzeltilen,
        "devam": devam,
        "yeni_cikan": yeni_cikan,
        "sayilar": {"duzeltilen": len(duzeltilen), "devam": len(devam), "yeni_cikan": len(yeni_cikan),
                    "eski": toplam_eski, "yeni": len(yeni_k)},
        # Eski baskıdaki hataların yüzde kaçı düzeltilmiş
        "duzeltme_orani": round(100 * len(duzeltilen) / toplam_eski) if toplam_eski else None,
    }
