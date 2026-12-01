# Doğruluk ölçümü

Hatasız 30 cümlelik metne (310 kelime) türü ve yeri bilinen 206 hata tek tek yerleştirildi. TDK kullanılmadı. Hatasız metinde yanlış alarm: **0**.

- **Yakalama oranı:** yerleştirilen hataların yüzde kaçı bulundu.
- **İsabet oranı:** programın gösterdiği bulguların yüzde kaçı gerçekten hataydı.

### Yapıştırılan metin

| Hata türü | Yerleştirilen | Bulunan | Yakalama | Yanlış alarm |
|---|---|---|---|---|
| Harf eksik (öğrencilr) | 30 | 24 | %80 | 0 |
| İki harfin yeri değişmiş (öğrenicler) | 30 | 30 | %100 | 0 |
| Türkçe karakter yok (ogrenciler) | 30 | 28 | %93 | 0 |
| Özel isim küçük harfle (ankara) | 2 | 2 | %100 | 0 |
| Virgülden sonra boşluk yok (kalem,silgi) | 12 | 12 | %100 | 0 |
| Virgülden önce boşluk (kalem ,silgi) | 12 | 12 | %100 | 0 |
| Noktadan sonra boşluk yok (gitti.Sonra) | 30 | 30 | %100 | 0 |
| Kelime tekrarı (okula okula) | 30 | 26 | %87 | 0 |
| Çift nokta (bitti..) | 30 | 30 | %100 | 0 |
| **Toplam** | **206** | **194** | **%94** | **0** |

Yakalama oranı **%94**, isabet oranı **%100** (gösterilen 194 bulgunun 194 tanesi gerçek hata).

### PDF

| Hata türü | Yerleştirilen | Bulunan | Yakalama | Yanlış alarm |
|---|---|---|---|---|
| Harf eksik (öğrencilr) | 30 | 22 | %73 | 0 |
| İki harfin yeri değişmiş (öğrenicler) | 30 | 30 | %100 | 0 |
| Türkçe karakter yok (ogrenciler) | 30 | 28 | %93 | 0 |
| Özel isim küçük harfle (ankara) | 2 | 2 | %100 | 0 |
| Virgülden sonra boşluk yok (kalem,silgi) | 12 | 12 | %100 | 0 |
| Virgülden önce boşluk (kalem ,silgi) | 12 | 12 | %100 | 0 |
| Noktadan sonra boşluk yok (gitti.Sonra) | 30 | 30 | %100 | 0 |
| Kelime tekrarı (okula okula) | 30 | 26 | %87 | 0 |
| Çift nokta (bitti..) | 30 | 30 | %100 | 0 |
| **Toplam** | **206** | **192** | **%93** | **0** |

Yakalama oranı **%93**, isabet oranı **%100** (gösterilen 192 bulgunun 192 tanesi gerçek hata).

PDF'te sayfa ve sütun yüzünden güvenilir olmayan bazı kurallar uygulanmadığı için (cümle başı büyük harf, kapanmamış tırnak gibi) PDF sonuçları yapıştırılan metinden biraz farklı olabilir.

Yeniden ölçmek için: `py -3.12 olcum.py`
