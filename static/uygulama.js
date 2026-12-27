// Ders Kitabı Denetleyici - sayfa davranışı
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const KRITER = {
    ARGO: { ad: "Argo / uygunsuz", sinif: "argo" },
    YAZIM: { ad: "Yazım", sinif: "yazim" },
    NOKTALAMA: { ad: "Noktalama", sinif: "nokta" },
  };
  const TDK_MESAJ = {
    kullanildi: ["bilgi", "TDK sözlüğü kullanıldı."],
    kismen: ["dikkat", "TDK bazı kelimelere cevap vermedi. Bu kelimeler bilgisayardaki sözlükle denetlendi."],
    ulasilamadi: ["dikkat", "TDK'ye ulaşılamadı. Denetim bilgisayardaki sözlük ve listelerle yapıldı."],
    beklenmeyen: ["dikkat", "TDK'den beklenmeyen cevaplar geldi. Denetim bilgisayardaki sözlük ve listelerle yapıldı."],
    kapali: ["bilgi", "TDK kapalıydı. Denetim bilgisayardaki sözlük ve listelerle yapıldı."],
    ingilizce: ["bilgi", "İngilizce sözlük kullanıldı. Amerikan ve İngiliz yazımlarının ikisi de doğru sayılır. Dil bilgisi denetlenmez."],
    ingilizce_kismen: ["bilgi", "İngilizce sözlük kullanıldı. Amerikan ve İngiliz yazımlarının ikisi de doğru sayılır. Türkçe paragraflar atlandı, dil bilgisi denetlenmez."],
    ingilizce_degil: ["dikkat", "Bu kitabın çoğu İngilizce değil. Türkçe paragraflar denetlenmedi. Kitap Türkçeyse “Sözel” ya da “Sayısal” seçip yeniden deneyin."],
  };
  const ORNEK_METIN =
    "Bu konu çok guzel anlatılmış. Herkez sınava hazırlandı ve yanlız kalmadı.\n\n" +
    "Biz Ankarada yaşıyoruz.Sonra okula gittik. Kalem,silgi, ve defter aldık..\n\n" +
    "Bu konuyu anladın mı. Öğrenciler kütüphanede uzun süre ders çalıştılar\n\n" +
    "Bu salak şaka herkesi güldürdü!! Newton'un yasaları ve Pisagor bağıntısı çok önemlidir. Pisagor bir matematikçidir.";
  const ORNEK_METIN_EN =
    "My freind Ayşe lives in ankara and she dont like tea. He is a engineer, and i think it is an useful job.\n\n" +
    "Yesterday we went to the the park.We played football ,and it was fun!! Where is your book.\n\n" +
    "We have an English lesson every monday. This is a stupid idea. My favourite colour is grey.";
  const SAYFA_BOYUTU = 50;

  let pdfDosya = null, sonuc = null, filtre = "HEPSI", arama = "", siralama = "sayfa", gosterilen = SAYFA_BOYUTU;
  let sayfaAraligi = null;                                  // grafikten seçilen sayfalar: [ilk, son]
  let karsilastirma = null, kSekme = "duzeltilen";          // baskı karşılaştırması
  let sureSayaci = null;

  const azHareket = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const bekleMs = (ms) => new Promise((r) => setTimeout(r, azHareket() ? 0 : ms));

  // Sayı 0'dan hedefe doğru yumuşakça sayarak artar
  function say(hedef, deger, bicim = (x) => String(Math.round(x))) {
    if (azHareket() || !deger) { hedef.textContent = bicim(deger); return; }
    const bas = performance.now(), sure = 900;
    const adim = (t) => {
      const k = Math.min(1, (t - bas) / sure), e = 1 - Math.pow(1 - k, 3);
      hedef.textContent = bicim(deger * e);
      if (k < 1) requestAnimationFrame(adim);
    };
    requestAnimationFrame(adim);
  }

  function el(etiket, sinif, metin) {
    const e = document.createElement(etiket);
    if (sinif) e.className = sinif;
    if (metin !== undefined) e.textContent = metin;
    return e;
  }

  // ---------------- Giriş ----------------
  function pdfSekmesi() { return $("#sekme-pdf").getAttribute("aria-selected") === "true"; }

  function sekmeSec(pdf) {
    $("#sekme-pdf").setAttribute("aria-selected", pdf);
    $("#sekme-metin").setAttribute("aria-selected", !pdf);
    $("#sekme-pdf").tabIndex = pdf ? 0 : -1;
    $("#sekme-metin").tabIndex = pdf ? -1 : 0;
    $("#panel-pdf").classList.toggle("gizli", !pdf);
    $("#panel-metin").classList.toggle("gizli", pdf);
    $("#etkinlik-secenek").classList.toggle("gizli", !pdf);
    $("#aralik-secenek").classList.toggle("gizli", !pdf);
    dugmeDurumu();
  }

  function sekmeIpucu() {
    $("#sekme-ipucu").textContent = pdfSekmesi()
      ? "Kitabın tamamını ya da bir bölümünü denetlemek için PDF dosyasını seçin."
      : "Kısa bir yazıyı PDF olmadan denetlemek için yazıyı kopyalayıp buraya yapıştırın.";
  }

  // Başlat düğmesinin yanında ne eksik olduğu, her şey hazırsa basınca ne olacağı yazar.
  function baslatIpucu(tur, kitapHazir) {
    const eksik = [];
    if (!tur) eksik.push("kitap türünü seçin");
    if (!kitapHazir) eksik.push(pdfSekmesi() ? "PDF dosyasını yükleyin" : "denetlenecek metni yapıştırın");
    $("#baslat-ipucu").textContent = eksik.length ? "Başlamak için " + eksik.join(" ve ") + "."
      : "Hazır. Site kitabı okuyup hataları listeler, kitabınızda hiçbir şeyi değiştirmez.";
  }

  function kitapTuru() {
    const secili = document.querySelector('input[name="tur"]:checked');
    return secili ? secili.value : null;
  }

  function dugmeDurumu() {
    const tur = kitapTuru();
    // Kitap türü seçilmeden PDF yüklenemez ve denetim başlatılamaz.
    $("#pdf-girdi").disabled = !tur;
    $("#yukle").classList.toggle("kapali", !tur);
    $("#yukle").setAttribute("aria-disabled", String(!tur));
    $("#tur-uyari").classList.toggle("gizli", !!tur);
    $("#tdk-secenek").classList.toggle("gizli", tur === "ingilizce");       // TDK yalnızca Türkçe kelimeleri bilir
    const kitapHazir = pdfSekmesi() ? !!pdfDosya : $("#metin-girdi").value.trim().length >= 3;
    $("#denetle-btn").disabled = !tur || !kitapHazir;
    sekmeIpucu();
    baslatIpucu(tur, kitapHazir);
    $("#adim-tur").classList.toggle("tamam", !!tur);           // tamamlanan adımda numara yerine onay işareti
    $("#adim-kitap").classList.toggle("tamam", !!tur && kitapHazir);
  }

  function dosyaSec(dosya) {
    hataGizle();
    if (dosya && !kitapTuru()) {
      hataGoster("PDF yüklemeden önce kitap türünü seçin (sözel, sayısal ya da İngilizce).");
      $(".tur-sec").scrollIntoView({ behavior: "smooth", block: "center" });
      dosya = null;
    }
    if (dosya && !dosya.name.toLowerCase().endsWith(".pdf")) {
      hataGoster("Yalnızca PDF dosyaları yüklenebilir.");
      dosya = null;
    }
    pdfDosya = dosya || null;
    $("#secili").classList.toggle("gizli", !pdfDosya);
    if (pdfDosya) $("#secili-ad").textContent = pdfDosya.name + " · " + (pdfDosya.size / 1048576).toFixed(1).replace(".", ",") + " MB";
    dugmeDurumu();
  }

  function hataGoster(m) { const h = $("#hata"); h.textContent = m; h.classList.remove("gizli"); }
  function hataGizle() { $("#hata").classList.add("gizli"); }

  // ---------------- Bekleme ekranı ----------------
  function bekle(acik) {
    $("#bekle").classList.toggle("acik", acik);
    clearInterval(sureSayaci);
    if (acik) {
      document.querySelectorAll("#asamalar li").forEach((li) => li.classList.remove("bitti", "simdi"));
      $("#asamalar").classList.toggle("gizli", !pdfSekmesi());   // yapıştırılan metin çok hızlı biter
      $('#asamalar [data-asama="tdk"]').classList.toggle("gizli", kitapTuru() === "ingilizce");
      const bas = Date.now();
      ilerleme("Hazırlanıyor…", 0);
      $("#bekle-sure").textContent = "0 sn";
      sureSayaci = setInterval(() => { $("#bekle-sure").textContent = Math.round((Date.now() - bas) / 1000) + " sn"; }, 1000);
    }
  }

  const ASAMALAR = [["pdf", /PDF|Dosya yükleniyor|Hazırlanıyor|Başlıyor|Sırada/], ["tdk", /TDK/], ["ozel", /Özel isim/],
    ["metin", /Metin denetleniyor/]];

  function asamaGoster(asama) {
    let simdi = ASAMALAR.findIndex(([, d]) => d.test(asama));
    if (/Tamamlandı/.test(asama)) simdi = ASAMALAR.length;
    if (simdi < 0) return;
    document.querySelectorAll("#asamalar li").forEach((li) => {
      const i = ASAMALAR.findIndex(([k]) => k === li.dataset.asama);
      li.classList.toggle("bitti", i < simdi);
      li.classList.toggle("simdi", i === simdi);
    });
  }

  function ilerleme(asama, yuzde) {
    asamaGoster(asama);
    $("#bekle-asama").textContent = asama;
    $("#bekle-yuzde").textContent = "%" + yuzde;
    $("#bekle-cubuk").style.width = yuzde + "%";
  }

  // ---------------- Sunucuyla konuşma ----------------
  function gonder(url, govde, json) {
    // XMLHttpRequest: büyük PDF yüklenirken yükleme yüzdesi gösterilebilsin diye
    return new Promise((coz, reddet) => {
      const x = new XMLHttpRequest();
      x.open("POST", url);
      if (json) x.setRequestHeader("Content-Type", "application/json");
      x.upload.onprogress = (e) => { if (e.lengthComputable) ilerleme("Dosya yükleniyor…", Math.round(e.loaded / e.total * 100)); };
      x.onload = () => {
        let veri = {};
        try { veri = JSON.parse(x.responseText); } catch (_) { /* boş cevap */ }
        if (x.status >= 200 && x.status < 300) coz(veri); else reddet(new Error(veri.hata || "İstek başarısız oldu."));
      };
      x.onerror = () => reddet(new TypeError("ağ"));
      x.send(json ? JSON.stringify(govde) : govde);
    });
  }

  async function isiIzle(isId) {
    for (;;) {
      await new Promise((r) => setTimeout(r, 700));
      const r = await fetch("/durum/" + isId);
      const d = await r.json();
      if (!r.ok) throw new Error(d.hata || "Durum alınamadı.");
      ilerleme(d.asama, d.yuzde);
      if (d.durum === "bitti") return d.sonuc;
      if (d.durum === "hata") throw new Error(d.hata);
    }
  }

  async function denetle() {
    hataGizle();
    bekle(true);
    try {
      const tdk = $("#tdk-sec").checked;
      let is;
      if (pdfSekmesi()) {
        const f = new FormData();
        f.append("pdf", pdfDosya);
        f.append("tdk", tdk ? "1" : "0");
        f.append("etkinlik", $("#etkinlik-sec").checked ? "1" : "0");
        f.append("tur", kitapTuru());
        f.append("ilk", $("#ilk-sayfa").value);
        f.append("son", $("#son-sayfa").value);
        is = await gonder("/denetle/pdf", f, false);
      } else {
        is = await gonder("/denetle/metin", { metin: $("#metin-girdi").value, tdk, tur: kitapTuru() }, true);
      }
      sonuc = await isiIzle(is.is_id);
      sonuc.id = is.is_id;
      // Başka baskıyla karşılaştırırken ikinci kitap aynı ayarlarla denetlenir
      sonuc.ayarlar = { tdk, etkinlik: $("#etkinlik-sec").checked, tur: kitapTuru(), ilk: $("#ilk-sayfa").value, son: $("#son-sayfa").value };
      karsilastirma = null;
      ilerleme("Tamamlandı", 100);
      await bekleMs(450);                                     // son aşamanın onayı görünsün
      filtre = "HEPSI"; arama = ""; $("#ara").value = ""; gosterilen = SAYFA_BOYUTU;
      sonuclariGoster();
    } catch (e) {
      hataGoster(e instanceof TypeError
        ? "Site şu anda kapalı. Masaüstündeki Ders Kitabı Denetleyici kısayoluna çift tıklayın, sonra yeniden deneyin."
        : e.message);
    } finally {
      bekle(false);
      dugmeDurumu();
    }
  }

  // ---------------- Sonuçlar ----------------
  function vurgula(hedef, metin, kelime) {
    const i = kelime ? metin.toLocaleLowerCase("tr").indexOf(kelime.toLocaleLowerCase("tr")) : -1;
    if (i < 0) { hedef.textContent = metin; return; }
    hedef.append(metin.slice(0, i), el("mark", null, metin.slice(i, i + kelime.length)), metin.slice(i + kelime.length));
  }

  // Sayfa numarası: PDF denetlendiyse tıklanınca kitabın o sayfası açılır.
  function sayfaDugmesi(no, b, metin) {
    if (!sonuc.pdf) return el("span", null, metin);
    const d = el("button", "sayfa-btn", metin);
    d.type = "button";
    d.title = "Kitabın " + no + ". sayfasını aç";
    d.addEventListener("click", () => sayfaAc(Number(no), b));
    return d;
  }

  // Hatalı yer düzeltilince cümlenin nasıl görüneceği: [öncesi, düzeltilmiş kısım, sonrası].
  // Yalnızca tek ve kesin bir düzeltme varsa gösterilir (birkaç aday varsa hangisi olduğu bilinemez).
  function duzeltilmisHali(b) {
    let yeni = null;
    const dil = sonuc.dil || "tr";                          // İngilizcede i büyüyünce I olur, Türkçede İ
    if (b.oneri.startsWith("Doğrusu: «")) yeni = b.oneri.slice(10).replace(/»$/, "");
    else if (b.kriter === "YAZIM" && b.oneri.trim() && !/[.;,:]/.test(b.oneri)) {
      yeni = b.oneri.trim();
      if (b.kelime === b.kelime.toLocaleUpperCase(dil) && b.kelime.length > 1) yeni = yeni.toLocaleUpperCase(dil);
      else if (b.kelime[0] !== b.kelime[0].toLocaleLowerCase(dil)) yeni = yeni[0].toLocaleUpperCase(dil) + yeni.slice(1);
    }
    if (!yeni || !b.baglam) return null;
    const i = b.baglam.toLocaleLowerCase("tr").indexOf(b.kelime.toLocaleLowerCase("tr"));
    if (i < 0) return null;
    return [b.baglam.slice(0, i), yeni, b.baglam.slice(i + b.kelime.length)];
  }

  // ---------------- Düzeltme takibi ----------------
  // "Düzelttim" işaretleri tarayıcıda kitap adına göre saklanır; aynı kitap yeniden denetlenince de hatırlanır.
  const duzeltmeAnahtari = (b) => b.kriter + "|" + b.kelime + "|" + b.sayfa;
  function duzeltilenler() {
    try { return new Set(JSON.parse(localStorage.getItem("duzeltilen:" + sonuc.dosya)) || []); } catch { return new Set(); }
  }
  function duzeltilenleriKaydet(kume) {
    try { localStorage.setItem("duzeltilen:" + sonuc.dosya, JSON.stringify([...kume])); } catch { /* gizli sekme */ }
  }
  function duzeltmeIlerlemesiCiz() {
    const kume = duzeltilenler();
    const toplam = sonuc.bulgular.length;
    const biten = sonuc.bulgular.filter((b) => kume.has(duzeltmeAnahtari(b))).length;
    $("#duzeltme").classList.toggle("gizli", !toplam);
    $("#duzeltme-yazi").textContent = biten === toplam && toplam
      ? "Bütün hatalar düzeltildi."
      : biten + " / " + toplam + " bulgu düzeltildi";
    $("#duzeltme-yuzde").textContent = toplam ? "%" + Math.round((biten * 100) / toplam) : "";
    $("#duzeltme-dolu").style.width = toplam ? (biten * 100) / toplam + "%" : "0";
    $("#duzeltme").classList.toggle("bitti", biten === toplam && toplam > 0);
  }
  function duzeltildiDegistir(b, kart, dugme) {
    const kume = duzeltilenler(), a = duzeltmeAnahtari(b);
    const simdi = !kume.has(a);
    if (simdi) kume.add(a); else kume.delete(a);
    duzeltilenleriKaydet(kume);
    kart.classList.toggle("duzeltildi", simdi);
    dugme.setAttribute("aria-pressed", simdi);
    dugme.textContent = simdi ? "✓ Düzeltildi" : "Düzelttim";
    duzeltmeIlerlemesiCiz();
    if (simdi && $("#duzeltilenleri-gizle").checked) {
      kart.classList.add("siliniyor");
      setTimeout(() => listeyiCiz(), 280);
    }
  }

  function kartYap(b) {
    const k = KRITER[b.kriter];
    const duzeldi = duzeltilenler().has(duzeltmeAnahtari(b));
    const kart = el("article", "bulgu " + k.sinif + (duzeldi ? " duzeltildi" : ""));
    const ust = el("div", "bulgu-ust");
    ust.append(el("span", "rozet " + k.sinif, k.ad));
    if (b.terim) {
      const terim = el("span", "rozet terim", "Terim olabilir");
      terim.title = b.terim;
      ust.append(terim);
    }
    ust.append(sayfaDugmesi(b.sayfa, b, "Sayfa " + b.sayfa));
    if (b.adet > 1) {
      const tekrar = el("span", "tekrar", b.adet + " kez geçiyor: ");
      String(b.sayfalar).split(",").map((s) => s.trim()).filter(Boolean).forEach((s, i) => {
        if (i) tekrar.append(", ");
        tekrar.append(sayfaDugmesi(s, b, s));
      });
      ust.append(tekrar);
    }
    const islem = el("div", "bulgu-islem");
    if (b.kriter === "YAZIM" && b.kelime.length >= 2 && !b.aciklama.includes("iki kez yazılmış")) {
      const izin = el("button", "izin-btn", "Bu hata değil");
      izin.type = "button";
      izin.title = "Kelimeyi izinli kelimelere ekle; bir daha hata sayılmaz";
      izin.addEventListener("click", () => hataDegil(b, kart, izin));
      islem.append(izin);
    }
    const duz = el("button", "duzelt-btn", duzeldi ? "✓ Düzeltildi" : "Düzelttim");
    duz.type = "button";
    duz.title = "Kitapta bu hatayı düzelttiyseniz işaretleyin";
    duz.setAttribute("aria-pressed", duzeldi);
    duz.addEventListener("click", () => duzeltildiDegistir(b, kart, duz));
    islem.append(duz);
    ust.append(islem);
    const govde = el("div", "bulgu-govde");
    const sol = el("div");
    sol.append(el("div", "kelime", b.kelime));
    const sag = el("div");
    const neden = el("p", "neden");
    neden.append(el("b", null, "Neden hata?"), b.aciklama);
    const oneri = el("p", "oneri");
    let etiket = "Öneri:", deger = b.oneri;
    if (deger.startsWith("Doğrusu: ")) { etiket = "Doğrusu:"; deger = deger.slice(9); }
    else if (b.kriter === "YAZIM" && !/[.;]$/.test(deger)) etiket = deger.includes(",") ? "Doğru yazılışı şunlardan biri olabilir:" : "Doğru yazılışı:";
    oneri.append(el("b", null, etiket), deger);
    sag.append(neden, oneri);
    if (b.terim) {
      const not = el("p", "terim-not");
      not.append(el("b", null, "Not:"), b.terim + " Terimse \u201cBu hata değil\u201d ile işaretleyebilirsiniz.");
      sag.append(not);
    }
    const baglam = el("p", "baglam");
    vurgula(baglam, b.baglam, b.kelime);
    govde.append(sol, sag, baglam);
    const hali = duzeltilmisHali(b);
    if (hali) {
      baglam.prepend(el("span", "satir-etiket", "Kitapta"));
      const duzeltilmis = el("p", "duzeltilmis");
      duzeltilmis.append(el("span", "satir-etiket", "Düzeltilmiş hâli"), hali[0], el("ins", null, hali[1]), hali[2]);
      govde.append(duzeltilmis);
    }
    kart.append(ust, govde);
    return kart;
  }

  // Bilimsel ad ya da terim olabilecek bulgular: sayısı yazılır, istenirse listeden gizlenir.
  function terimSuzgeciCiz() {
    const n = sonuc.bulgular.filter((b) => b.terim).length;
    $("#terim-suzgec").classList.toggle("gizli", !n);
    $("#terim-yazi").textContent = n + " bulgu bilimsel ad ya da terim olabilir. Bunları gizle";
    if (!n) $("#terimleri-gizle").checked = false;
  }

  function suzulmus() {
    const a = arama.toLocaleLowerCase("tr");
    const sira = { ARGO: 0, YAZIM: 1, NOKTALAMA: 2 };
    const aralikta = (b) => !sayfaAraligi || bulguSayfalari(b).some((s) => s >= sayfaAraligi[0] && s <= sayfaAraligi[1]);
    const gizle = $("#duzeltilenleri-gizle").checked ? duzeltilenler() : null;
    const terimGizle = $("#terimleri-gizle").checked;
    const l = sonuc.bulgular.filter((b) => (filtre === "HEPSI" || b.kriter === filtre) && aralikta(b)
      && !(gizle && gizle.has(duzeltmeAnahtari(b))) && !(terimGizle && b.terim)
      && (!a || (b.kelime + " " + b.baglam + " " + b.aciklama).toLocaleLowerCase("tr").includes(a)));
    if (siralama === "tekrar") l.sort((x, y) => y.adet - x.adet || x.sayfa - y.sayfa);
    else if (siralama === "tur") l.sort((x, y) => sira[x.kriter] - sira[y.kriter] || x.sayfa - y.sayfa);
    else l.sort((x, y) => x.sayfa - y.sayfa || x.paragraf - y.paragraf);
    return l;
  }

  // "14.398 kelime tarandı. 10 farklı hata bulundu…": taranan kelime, bulunan hata ve o an listede görünen hata sayısı
  function taramaOzetiCiz(gorunen) {
    const sayi = (x) => x.toLocaleString("tr-TR");
    const d = sonuc.degerlendirme, toplam = sonuc.toplam_bulgu;
    const yer = sonuc.kesildi ? d.hata : sonuc.bulgular.reduce((t, b) => t + b.adet, 0);
    const p = $("#tarama-ozeti");
    if (d.toplam_kelime > d.kelime) {
      p.replaceChildren(el("b", null, sayi(d.toplam_kelime) + " kelimenin"), " ", el("b", null, sayi(d.kelime) + " tanesi"), " tarandı. ");
    } else {
      p.replaceChildren(el("b", null, sayi(d.kelime) + " kelime"), " tarandı. ");
    }
    if (!toplam) {
      p.append("Hata bulunmadı.");
    } else {
      p.append(el("b", null, sayi(toplam) + " farklı hata"), " bulundu" + (yer > toplam ? ", bunlar toplam " + sayi(yer) + " yerde geçiyor. " : ". "),
        "Şu anda ", el("b", null, gorunen === toplam ? "hepsi" : sayi(gorunen) + " tanesi"), " gösteriliyor.");
    }
  }

  function listeyiCiz(ekle = false) {
    const l = suzulmus(), liste = $("#liste");
    const once = ekle ? liste.children.length : 0;
    if (!ekle) {                                             // yeni liste: kartlar sırayla belirir
      liste.replaceChildren();
      liste.classList.remove("yeni");
      void liste.offsetWidth;
      liste.classList.add("yeni");
    }
    if (!l.length) {
      liste.append(el("p", "bos", !sonuc.bulgular.length ? "Hiç hata bulunamadı."
        : $("#duzeltilenleri-gizle").checked ? "Gösterilecek bulgu kalmadı; düzeltilenler gizleniyor."
          : $("#terimleri-gizle").checked ? "Gösterilecek bulgu kalmadı; terim olabilecekler gizleniyor." : "Bu süzgece uyan bulgu yok."));
    } else {
      l.slice(once, gosterilen).forEach((b, i) => {
        const kart = kartYap(b);
        kart.style.animationDelay = Math.min(i, 12) * 0.035 + "s";
        liste.append(kart);
      });
    }
    taramaOzetiCiz(Math.min(l.length, gosterilen));
    $("#daha").classList.toggle("gizli", l.length <= gosterilen);
    $("#daha-btn").textContent = "Daha fazla göster (" + (l.length - gosterilen) + " bulgu daha)";
  }

  function filtreleriCiz() {
    const kutu = $("#filtreler");
    kutu.replaceChildren();
    const s = sonuc.sayilar;
    [["HEPSI", "Tümü", sonuc.bulgular.length, "Bütün hataları gösterir"],
      ["ARGO", "Argo", s.ARGO, "Yalnızca argo ve uygunsuz sözleri gösterir"],
      ["YAZIM", "Yazım", s.YAZIM, "Yalnızca yanlış yazılmış ya da yanlışlıkla iki kez yazılmış kelimeleri gösterir"],
      ["NOKTALAMA", "Noktalama", s.NOKTALAMA, "Yalnızca nokta, virgül ve boşluk hatalarını gösterir"]]
      .forEach(([kod, ad, sayi, ipucu]) => {
        const d = el("button", "filtre", ad + " (" + sayi + ")");
        d.type = "button";
        d.title = ipucu;
        d.setAttribute("aria-pressed", filtre === kod);
        d.addEventListener("click", () => { filtre = kod; gosterilen = SAYFA_BOYUTU; filtreleriCiz(); listeyiCiz(); });
        kutu.append(d);
      });
  }

  function bildirim(tur, metin) {
    const d = el("div", "uyari " + tur, metin);
    $("#bildirimler").append(d);
  }

  function sonuclariGoster() {
    const s = sonuc;
    $("#sonuc-baslik").textContent = s.dosya;
    const meta = $("#sonuc-meta");
    meta.replaceChildren();
    [s.kitap_turu, s.aralik ? "Sayfa " + s.aralik[0] + "–" + Math.min(s.aralik[1], s.toplam_sayfa || s.aralik[1]) : null,
      s.sayfa_sayisi + " sayfa", s.paragraf_sayisi + " paragraf",
      String(s.sure).replace(".", ",") + " saniye"].filter(Boolean).forEach((m) => meta.append(el("li", null, m)));

    const ozet = $("#ozet");
    ozet.replaceChildren();
    [["taranan", s.degerlendirme.kelime, "taranan kelime"], ["toplam", s.toplam_bulgu, "farklı hata"], ["argo", s.sayilar.ARGO, "argo / uygunsuz"],
      ["yazim", s.sayilar.YAZIM, "yazım"], ["nokta", s.sayilar.NOKTALAMA, "noktalama"],
      ["ozel", s.ozel_isimler.length, "ayrılan özel isim"]].forEach(([sinif, sayi, ad]) => {
      const k = el("div", sinif), b = el("b", null, "0");
      k.append(b, el("span", null, ad));
      ozet.append(k);
      say(b, sayi, (x) => Math.round(x).toLocaleString("tr-TR"));
    });

    degerlendirmeyiCiz(s.degerlendirme);
    sayfaAraligi = null;
    $("#sayfa-suzgec").classList.add("gizli");
    yogunlukCiz();

    $("#bildirimler").replaceChildren();
    const [tur, mesaj] = TDK_MESAJ[s.tdk_durum] || TDK_MESAJ.kapali;
    bildirim(tur, mesaj);
    if (s.etkinlik_sayfalari && s.etkinlik_sayfalari.length) {
      bildirim("bilgi", "Etkinlik ve çalışma bölümleri denetlenmedi (" + s.etkinlik_sayfalari.length + " sayfada). "
        + (s.dil === "en" ? "Yönergeler, sorular, boşluk doldurmalar ve kelime kutuları atlandı; aynı sayfalardaki okuma parçaları denetlendi."
          : "Bu bölümlerdeki yanlışlar öğrenci bulsun diye bilerek yazılır.")
        + " Sayfalar: " + sayfaListesi(s.etkinlik_sayfalari) + ".");
    }
    if (s.okunamayan_sayfalar.length) {
      bildirim("dikkat", "Şu sayfalarda bazı paragrafların metni PDF'ten bozuk çıktı ya da " + (s.dil === "en" ? "İngilizce" : "Türkçe") + " değil; bu paragraflar denetlenmedi: sayfa "
        + s.okunamayan_sayfalar.join(", ") + ".");
    }
    if (s.kesildi) bildirim("dikkat", "Ekranda ilk " + s.bulgular.length + " bulgu gösteriliyor; hepsi indirilen raporda var.");

    const adlar = s.ozel_isimler;
    $("#ozel-kutu").classList.toggle("gizli", !adlar.length);
    $("#ozel-baslik").textContent = "Ayrılan özel isimler (" + adlar.length + ") · yazım hatası sayılmadı";
    $("#ozel-liste").textContent = adlar.map(([ad, adet]) => ad + " (" + adet + ")").join(", ");

    const terimler = s.terimler || [];
    $("#terim-kutu").classList.toggle("gizli", !terimler.length);
    $("#terim-baslik").textContent = "Terim sayılan kelimeler (" + terimler.length + ") · yazım hatası sayılmadı";
    $("#terim-liste").textContent = terimler.map(([ad, adet]) => ad + " (" + adet + ")").join(", ");

    $("#indir-csv").href = "/indir/" + s.id + "/csv";
    $("#indir-html").href = "/indir/" + s.id + "/html";
    $("#indir-pdf").href = "/indir/" + s.id + "/pdf";
    $("#indir-pdf").classList.toggle("gizli", !s.pdf_rapor);
    $("#karsilastir-btn").classList.toggle("gizli", !s.pdf);
    document.querySelectorAll(".yalniz-pdf").forEach((x) => x.classList.toggle("gizli", !s.pdf));
    $("#kart-rehberi").classList.toggle("gizli", !s.bulgular.length);
    karsilastirmaCiz();
    filtreleriCiz();
    duzeltmeIlerlemesiCiz();
    terimSuzgeciCiz();
    listeyiCiz();
    const bolum = $("#sonuclar");
    bolum.classList.remove("gizli", "kapaniyor", "goster");
    void bolum.offsetWidth;
    bolum.classList.add("goster");
    $("#yeni-btn").classList.remove("gizli");
    gecmisCiz();
    bolum.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---------------- "Bu hata değil" ----------------
  function postJson(url, govde) {
    return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) })
      .then((r) => r.json().then((d) => { if (!r.ok) throw new Error(d.hata || "İşlem yapılamadı."); return d; }));
  }

  function sayilariYenile() {
    const s = { ARGO: 0, YAZIM: 0, NOKTALAMA: 0 };
    sonuc.bulgular.forEach((b) => { s[b.kriter] += 1; });
    sonuc.sayilar = s;
    sonuc.toplam_bulgu = sonuc.bulgular.length;
    [["toplam", sonuc.toplam_bulgu], ["argo", s.ARGO], ["yazim", s.YAZIM], ["nokta", s.NOKTALAMA]]
      .forEach(([sinif, x]) => { const b = $("#ozet ." + sinif + " b"); if (b) b.textContent = x.toLocaleString("tr-TR"); });
    filtreleriCiz();
    duzeltmeIlerlemesiCiz();
    terimSuzgeciCiz();
    if (typeof yogunlukCiz === "function") yogunlukCiz();
    // Puan ve hata oranı kalan bulgulara göre yeniden hesaplanır (ekranda tüm bulgular varsa)
    const d = sonuc.degerlendirme;
    if (!sonuc.kesildi && d) {
      postJson("/degerlendir", { kelime: d.kelime, toplam_kelime: d.toplam_kelime, sayfa: d.sayfa, bulgular: sonuc.bulgular.map((b) => ({ kriter: b.kriter, adet: b.adet })) })
        .then((yeni) => { sonuc.degerlendirme = yeni; degerlendirmeyiCiz(yeni); })
        .catch(() => { /* puan eski hâliyle kalır */ });
    }
  }

  async function hataDegil(b, kart, dugme) {
    dugme.disabled = true;
    try {
      const { kelime } = await postJson("/izin", { kelime: b.kelime, dil: sonuc.dil });
      const ayni = (x) => x.kriter === "YAZIM" && x.kelime.toLocaleLowerCase("tr") === b.kelime.toLocaleLowerCase("tr");
      const kaldirilan = sonuc.bulgular.filter(ayni);
      sonuc.bulgular = sonuc.bulgular.filter((x) => !ayni(x));
      kart.classList.add("siliniyor");
      await bekleMs(280);
      sayilariYenile();
      listeyiCiz();
      toast("“" + kelime + "” izinli kelimelere eklendi. Bir daha hata sayılmayacak.", "Geri al", async () => {
        await postJson("/izin/sil", { kelime, dil: sonuc.dil });
        sonuc.bulgular = sonuc.bulgular.concat(kaldirilan);
        sayilariYenile();
        listeyiCiz();
        toast("“" + kelime + "” yeniden hata olarak sayılacak.");
      });
    } catch (e) {
      dugme.disabled = false;
      toast(e.message);
    }
  }

  let toastSayaci = null;
  function toast(metin, dugmeYazisi, islem) {
    const kutu = $("#bildirim-kutu");
    kutu.replaceChildren();
    const t = el("div", "toast");
    t.append(el("span", null, metin));
    if (dugmeYazisi) {
      const d = el("button", "toast-btn", dugmeYazisi);
      d.type = "button";
      d.addEventListener("click", () => { t.remove(); islem(); });
      t.append(d);
    }
    kutu.append(t);
    clearTimeout(toastSayaci);
    toastSayaci = setTimeout(() => { t.classList.add("gidiyor"); setTimeout(() => t.remove(), 300); }, 6000);
  }

  // ---------------- Sayfalara göre hata dağılımı ----------------
  function yogunlukCiz() {
    const kutu = $("#yogunluk"), cizim = $("#yog-cizim");
    const toplam = sonuc.toplam_sayfa || Math.max(0, ...sonuc.bulgular.map((b) => Math.max(...bulguSayfalari(b))));
    const ilkSayfa = sonuc.aralik ? sonuc.aralik[0] : 1;
    const sonSayfa = sonuc.aralik ? Math.min(sonuc.aralik[1], toplam) : toplam;
    kutu.classList.toggle("gizli", !sonuc.bulgular.length || sonSayfa - ilkSayfa < 1);
    if (kutu.classList.contains("gizli")) return;
    const sayac = new Array(sonSayfa + 1).fill(0);
    sonuc.bulgular.forEach((b) => [...new Set(bulguSayfalari(b))].forEach((s) => { if (s >= 1 && s <= sonSayfa) sayac[s] += 1; }));
    const adet = sonSayfa - ilkSayfa + 1;
    const sutun = Math.min(adet, 80), genislik = Math.ceil(adet / sutun);   // çok sayfalı kitapta sayfalar gruplanır
    const gruplar = [];
    for (let ilk = ilkSayfa; ilk <= sonSayfa; ilk += genislik) {
      const son = Math.min(sonSayfa, ilk + genislik - 1);
      gruplar.push({ ilk, son, hata: sayac.slice(ilk, son + 1).reduce((a, x) => a + x, 0) });
    }
    const enCok = Math.max(1, ...gruplar.map((g) => g.hata));
    const zirve = gruplar.reduce((a, g) => (g.hata > a.hata ? g : a), gruplar[0]);
    cizim.replaceChildren();
    gruplar.forEach((g, i) => {
      const ad = g.ilk === g.son ? "Sayfa " + g.ilk : "Sayfa " + g.ilk + "–" + g.son;
      const d = el("button", "yog-cubuk" + (g.hata ? "" : " bos"));
      d.type = "button";
      d.setAttribute("role", "listitem");
      d.setAttribute("aria-label", ad + ": " + g.hata + " hata");
      d.dataset.ipucu = ad + " · " + g.hata + " hata";
      const dolu = el("span");
      dolu.style.height = "0%";
      dolu.style.transitionDelay = Math.min(i, 60) * 8 + "ms";
      d.append(dolu);
      if (g.hata) d.addEventListener("click", () => sayfaSuz(g.ilk, g.son, ad));
      else d.disabled = true;
      cizim.append(d);
      requestAnimationFrame(() => requestAnimationFrame(() => { dolu.style.height = Math.max(4, g.hata / enCok * 100) + "%"; }));
    });
    $("#yog-ilk").textContent = "Sayfa " + ilkSayfa;
    $("#yog-son").textContent = "Sayfa " + sonSayfa;
    $("#yog-aciklama").textContent = (genislik > 1 ? "Her çubuk " + genislik + " sayfayı gösterir. " : "")
      + "Çubuk ne kadar uzunsa o kadar çok hata vardır. Bir çubuğa basınca aşağıdaki liste yalnızca o sayfaları gösterir.";
    $("#yog-en").textContent = zirve.hata ? "En yoğun: " + (zirve.ilk === zirve.son ? "sayfa " + zirve.ilk : "sayfa " + zirve.ilk + "–" + zirve.son)
      + " (" + zirve.hata + " hata)" : "";
  }

  function sayfaSuz(ilk, son, ad) {
    sayfaAraligi = [ilk, son];
    gosterilen = SAYFA_BOYUTU;
    $("#sayfa-suzgec-yazi").textContent = ad + " gösteriliyor";
    $("#sayfa-suzgec").classList.remove("gizli");
    listeyiCiz();
    $(".liste-kart").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---------------- Denetim geçmişi ----------------
  async function gecmisCiz() {
    let liste = [];
    try { liste = await fetch("/gecmis").then((r) => r.json()); } catch (_) { /* site kapalı */ }
    const kutu = $("#gecmis-liste");
    kutu.replaceChildren();
    $("#gecmis").classList.toggle("gizli", !liste.length);
    liste.slice(0, 8).forEach((k) => {
      const li = el("li", "gecmis-oge");
      const sol = el("div", "gecmis-sol");
      sol.append(el("strong", null, k.dosya), el("small", null, k.tarih + " · " + k.tur + " · " + k.sayfa + " sayfa · " + k.bulgu + " bulgu"
        + (k.aralik ? " · sayfa " + k.aralik[0] + "–" + k.aralik[1] : "")));
      const puan = el("span", "gecmis-puan " + k.seviye);
      puan.append(el("b", null, String(k.puan)), el("span", null, k.seviye_adi));
      li.append(sol, puan);
      kutu.append(li);
    });
  }

  // ---------------- Değerlendirme ----------------
  const sayi = (x, b = 2) => Number(x).toLocaleString("tr-TR", { maximumFractionDigits: b });

  // Taranan ve tüm kelimelerin ne demek olduğu; taranmayan kelime varsa nedeni
  function taranmaAciklamasi(d) {
    const nereden = !sonuc.pdf ? "Metindeki" : sonuc.aralik ? "Seçtiğiniz sayfalardaki" : "Kitaptaki";
    const bas = nereden + " " + sayi(d.toplam_kelime, 0) + " kelimenin ";
    if (d.toplam_kelime <= d.kelime) return bas + "tamamı tarandı. Hata oranı bu sayıya göre hesaplanır.";
    // Yuvarlama yüzünden taranmayan kelime varken "%100" yazmasın
    const yuzde = Math.min(99.9, Math.round(1000 * d.kelime / d.toplam_kelime) / 10);
    return bas + "%" + sayi(yuzde) + " kadarı tarandı. Kalan " + sayi(d.toplam_kelime - d.kelime, 0) + " kelime, atlanan "
      + "etkinlik ve alıştırmalarda ya da düzgün okunamayan yerlerdedir. Hata oranı yalnızca taranan kelimelere göre hesaplanır.";
  }

  function degerlendirmeyiCiz(d) {
    const kutu = $("#degerlendirme");
    kutu.className = "kart degerlendirme " + d.seviye;
    say($("#deg-puan"), d.puan);
    const cevre = 2 * Math.PI * 52, halka = $("#deg-halka");  // puan halkası boştan başlayıp puan kadar dolar
    halka.style.transition = "none";
    halka.style.strokeDasharray = cevre;
    halka.style.strokeDashoffset = cevre;
    void halka.getBoundingClientRect();
    halka.style.transition = "";
    requestAnimationFrame(() => { halka.style.strokeDashoffset = cevre * (1 - d.puan / 100); });
    $("#deg-seviye").textContent = d.seviye_adi;
    $("#deg-yorum").textContent = d.yorum;
    $("#deg-binde").textContent = sayi(d.binde);
    $("#deg-dogru").textContent = "%" + sayi(d.dogru_yuzde);
    $("#deg-sayfa").textContent = sayi(d.sayfa_basina);
    $("#deg-kelime").textContent = sayi(d.kelime, 0) + " / " + sayi(d.toplam_kelime, 0);
    $("#deg-kelime-ipucu").textContent = taranmaAciklamasi(d);
    const turler = $("#deg-turler");
    turler.replaceChildren();
    const enBuyuk = Math.max(1, ...Object.values(d.turler).map((t) => t.hata));
    [["ARGO", "argo"], ["YAZIM", "yazim"], ["NOKTALAMA", "nokta"]].forEach(([kod, sinif]) => {
      const t = d.turler[kod], satir = el("div", "tur-satir " + sinif);
      const cubuk = el("span", "tur-cubuk");
      const dolu = el("span");
      requestAnimationFrame(() => requestAnimationFrame(() => { dolu.style.width = (t.hata / enBuyuk * 100) + "%"; }));
      cubuk.append(dolu);
      satir.append(el("span", "tur-ad", KRITER[kod].ad), cubuk,
        el("span", "tur-deger", t.hata + " yer · 1000 kelimede " + sayi(t.binde)));
      turler.append(satir);
    });
    const uyari = $("#deg-uyarilar");
    uyari.replaceChildren();
    d.uyarilar.forEach((u) => uyari.append(el("li", null, u)));
    $("#deg-not").textContent = d.not;
  }

  // ---------------- Başka baskıyla karşılaştırma ----------------
  // Ekrandaki sonuç eski baskı sayılır; seçilen PDF (yeni baskı) aynı ayarlarla denetlenir ve bulgular eşleştirilir.
  async function baskiKarsilastir(dosya) {
    if (!dosya) return;
    if (!dosya.name.toLowerCase().endsWith(".pdf")) { toast("Yalnızca PDF dosyaları yüklenebilir."); return; }
    const eski = sonuc, a = eski.ayarlar;
    bekle(true);
    try {
      const f = new FormData();
      f.append("pdf", dosya);
      f.append("tdk", a.tdk ? "1" : "0");
      f.append("etkinlik", a.etkinlik ? "1" : "0");
      f.append("tur", a.tur);
      f.append("ilk", a.ilk);
      f.append("son", a.son);
      const is = await gonder("/denetle/pdf", f, false);
      const yeni = await isiIzle(is.is_id);
      ilerleme("Baskılar karşılaştırılıyor…", 100);
      const veri = await postJson("/karsilastir", { eski: eski.id, yeni: is.is_id });
      karsilastirma = { veri, yeniId: is.is_id, yeniToplam: yeni.toplam_sayfa };
      kSekme = veri.sayilar.duzeltilen ? "duzeltilen" : veri.sayilar.yeni_cikan ? "yeni_cikan" : "devam";
      await bekleMs(300);
      karsilastirmaCiz();
      $("#karsilastirma").scrollIntoView({ behavior: azHareket() ? "auto" : "smooth", block: "start" });
    } catch (e) {
      toast(e instanceof TypeError ? "Site şu anda kapalı. Siteyi yeniden başlatıp tekrar deneyin." : e.message);
    } finally {
      bekle(false);
      $("#baski-girdi").value = "";
    }
  }

  function karsilastirmaCiz() {
    const kutu = $("#karsilastirma");
    kutu.classList.toggle("gizli", !karsilastirma);
    if (!karsilastirma) return;
    const v = karsilastirma.veri, s = v.sayilar;
    $("#k-dosyalar").replaceChildren(el("span", "k-eski", v.eski.dosya), el("span", "k-ok", "→"), el("span", "k-yeni", v.yeni.dosya));
    $("#k-oran").textContent = v.duzeltme_orani === null ? "Eski baskıda hata yoktu."
      : "Eski baskıdaki " + (s.duzeltilen + s.devam) + " hatadan " + s.duzeltilen + " tanesi yeni baskıda düzeltilmiş (%" + v.duzeltme_orani + ").";
    const fark = v.yeni.puan - v.eski.puan;
    const kartlar = $("#k-kartlar");
    kartlar.replaceChildren();
    [["duzeltilen", s.duzeltilen, "düzeltilen hata"], ["devam", s.devam, "hâlâ duran hata"],
      ["yeni_cikan", s.yeni_cikan, "yeni çıkan hata"]].forEach(([sinif, sayi, ad]) => {
      const k = el("div", "k-kart " + sinif), b = el("b", null, "0");
      k.append(b, el("span", null, ad));
      kartlar.append(k);
      say(b, sayi);
    });
    const puan = el("div", "k-kart puan-fark " + (fark > 0 ? "artti" : fark < 0 ? "azaldi" : ""));
    puan.append(el("b", null, v.eski.puan + " → " + v.yeni.puan),
      el("span", null, "puan " + (fark > 0 ? "(+" + fark + ")" : fark < 0 ? "(" + fark + ")" : "(değişmedi)")));
    kartlar.append(puan);

    const sekmeler = $("#k-sekmeler");
    sekmeler.replaceChildren();
    [["duzeltilen", "Düzeltilenler"], ["devam", "Hâlâ duranlar"], ["yeni_cikan", "Yeni çıkanlar"]].forEach(([kod, ad]) => {
      const d = el("button", "filtre", ad + " (" + s[kod] + ")");
      d.type = "button";
      d.setAttribute("aria-pressed", kSekme === kod);
      d.addEventListener("click", () => { kSekme = kod; karsilastirmaCiz(); });
      sekmeler.append(d);
    });

    const liste = $("#k-liste");
    liste.replaceChildren();
    const eskiKaynak = { id: sonuc.id, toplam: sonuc.toplam_sayfa, ad: "Eski baskı" };
    const yeniKaynak = { id: karsilastirma.yeniId, toplam: karsilastirma.yeniToplam, ad: "Yeni baskı" };
    const sayfalar = (b, metin, kaynak, sayfaListesi, asil = true) => {   // asil: bulgunun cümlesi bu baskıdan
      const p = el("span", "k-sayfa");
      p.append(metin + ": ");
      String(sayfaListesi).split(",").map((x) => x.trim()).filter(Boolean).slice(0, 6).forEach((no, i) => {
        if (i) p.append(", ");
        const d = el("button", "sayfa-btn", "s. " + no);
        d.type = "button";
        d.title = kaynak.ad + ", " + no + ". sayfayı aç";
        d.addEventListener("click", () => sayfaAc(Number(no), { ...b, sayfa: Number(no), sayfalar: sayfaListesi,
          baglam: asil && Number(no) === Number(b.sayfa) ? b.baglam : "" }, kaynak));
        p.append(d);
      });
      return p;
    };
    const bos = { duzeltilen: "Eski baskıdaki hataların hiçbiri düzeltilmemiş.", devam: "Eski baskıdaki hataların hepsi düzeltilmiş.",
      yeni_cikan: "Yeni baskıda yeni bir hata çıkmamış." };
    if (!v[kSekme].length) liste.append(el("p", "bos", bos[kSekme]));
    v[kSekme].forEach((b, i) => {
      const k = KRITER[b.kriter];
      const satir = el("div", "k-satir " + kSekme);
      satir.style.animationDelay = Math.min(i, 12) * 0.03 + "s";
      const sol = el("div", "k-sol");
      sol.append(el("span", "rozet " + k.sinif, k.ad), el("b", "k-kelime", b.kelime));
      const sag = el("div", "k-sag");
      let oneri = b.oneri.startsWith("Doğrusu: ") ? b.oneri.slice(9) : b.oneri;
      if (b.kriter !== "ARGO") sag.append(el("span", "k-oneri", "Doğrusu: " + oneri));
      if (kSekme === "duzeltilen") sag.append(sayfalar(b, "Eski baskı", eskiKaynak, b.sayfalar));
      else if (kSekme === "yeni_cikan") sag.append(sayfalar(b, "Yeni baskı", yeniKaynak, b.sayfalar));
      else sag.append(sayfalar(b, "Eski baskı", eskiKaynak, b.eski_sayfalar, false), sayfalar(b, "Yeni baskı", yeniKaynak, b.sayfalar));
      satir.append(sol, sag);
      liste.append(satir);
    });
    $("#k-not").textContent = "Baskılar arasında sayfa numaraları kayabildiği için hatalar sayfaya göre değil, hatalı kelimeye göre eşleştirildi."
      + (v.kesildi ? " Bulgu sayısı çok fazla olduğu için yalnızca ekranda gösterilen bulgular karşılaştırıldı." : "");
  }

  // ---------------- Sayfa görüntüleyici ----------------
  let gAcik = null, gSonOdak = null;

  function bulguSayfalari(b) {
    return String(b.sayfalar || b.sayfa).split(",").map((s) => Number(s.trim())).concat(Number(b.sayfa));
  }

  // kaynak: hangi denetimin PDF'i açılacak (baskı karşılaştırmasında yeni baskı da açılabilir)
  function sayfaAc(no, b, kaynak) {
    gSonOdak = document.activeElement;
    gAcik = { no, b, kaynak: kaynak || { id: sonuc.id, toplam: sonuc.toplam_sayfa, ad: "" } };
    $("#gosterici").hidden = false;
    requestAnimationFrame(() => $("#gosterici").classList.add("acik"));
    document.body.classList.add("kilitli");
    sayfaCiz();
    $("#g-kapat").focus();
  }

  function sayfaCiz() {
    const { no, b, kaynak } = gAcik, son = kaynak.toplam || no;
    const asilSayfa = bulguSayfalari(b).includes(no);
    $("#g-baslik").textContent = (kaynak.ad ? kaynak.ad + " · " : "") + "Sayfa " + no + " / " + son;
    $("#g-baglam").replaceChildren();
    if (no === Number(b.sayfa)) vurgula($("#g-baglam"), b.baglam, b.kelime);
    $("#g-durum").textContent = "Yükleniyor…";
    $("#g-onceki").disabled = no <= 1;
    $("#g-sonraki").disabled = no >= son;
    $("#g-pdf").href = "/pdf/" + kaynak.id + "#page=" + no;
    const resim = $("#g-resim");
    $("#g-yukleniyor").classList.remove("gizli");
    resim.classList.add("yukleniyor");
    const adres = "/sayfa/" + kaynak.id + "/" + no + (asilSayfa ? "?k=" + encodeURIComponent(b.kelime) : "");
    fetch(adres).then((r) => {
      if (!r.ok) throw new Error();
      const sayi = Number(r.headers.get("X-Isaretlenen") || 0);
      if (gAcik) gAcik.konum = r.headers.get("X-Konum");
      if (gAcik && gAcik.no === no) {
        $("#g-durum").textContent = !asilSayfa ? "“" + b.kelime + "” bu sayfada geçmiyor."
          : sayi ? "“" + b.kelime + "” sayfada sarıyla işaretlendi."
          : "“" + b.kelime + "” sayfada otomatik işaretlenemedi; üstteki cümleye bakın.";
      }
      return r.blob();
    }).then((blob) => {
      if (!gAcik || gAcik.no !== no) return;           // bu arada başka sayfaya geçildi
      if (resim.src.startsWith("blob:")) URL.revokeObjectURL(resim.src);
      resim.onload = () => {                          // işaretli kelime görünsün diye o yere kaydırılır
        const govde = $("#g-govde"), konum = gAcik && gAcik.konum;
        govde.scrollTop = konum ? Math.max(0, resim.offsetTop + resim.offsetHeight * Number(konum) - govde.clientHeight / 3) : 0;
      };
      resim.src = URL.createObjectURL(blob);
      resim.alt = "Kitabın " + no + ". sayfası";
    }).catch(() => {
      $("#g-durum").textContent = "Sayfa açılamadı. Site yeniden başlatıldıysa kitabı tekrar denetleyin.";
    }).finally(() => {
      $("#g-yukleniyor").classList.add("gizli");
      resim.classList.remove("yukleniyor");
    });
  }

  function sayfaKapat() {
    if (!gAcik) return;
    gAcik = null;
    $("#gosterici").classList.remove("acik");
    bekleMs(260).then(() => { if (!gAcik) $("#gosterici").hidden = true; });
    document.body.classList.remove("kilitli");
    if (gSonOdak) gSonOdak.focus();
  }

  $("#g-kapat").addEventListener("click", sayfaKapat);
  $("#g-onceki").addEventListener("click", () => { if (gAcik.no > 1) { gAcik.no--; sayfaCiz(); } });
  $("#g-sonraki").addEventListener("click", () => { gAcik.no++; sayfaCiz(); });
  $("#gosterici").addEventListener("click", (e) => { if (e.target.id === "gosterici") sayfaKapat(); });
  document.addEventListener("keydown", (e) => {
    if (!gAcik) return;
    if (e.key === "Escape") sayfaKapat();
    else if (e.key === "ArrowLeft" && !$("#g-onceki").disabled) $("#g-onceki").click();
    else if (e.key === "ArrowRight" && !$("#g-sonraki").disabled) $("#g-sonraki").click();
    else if (e.key === "Tab") {                       // odak pencerenin içinde kalsın
      const odak = [...$("#gosterici").querySelectorAll("button:not(:disabled), a[href]")];
      const ilk = odak[0], son = odak[odak.length - 1];
      if (e.shiftKey && document.activeElement === ilk) { e.preventDefault(); son.focus(); }
      else if (!e.shiftKey && document.activeElement === son) { e.preventDefault(); ilk.focus(); }
    }
  });

  // ---------------- Yardım ----------------
  const yardim = $("#yardim");
  $("#yardim-btn").addEventListener("click", () => { yardim.showModal(); document.body.classList.add("kilitli"); $(".yardim-govde").scrollTop = 0; });
  $("#yardim-kapat").addEventListener("click", () => yardim.close());
  yardim.addEventListener("click", (e) => { if (e.target === yardim) yardim.close(); });          // pencerenin dışına basınca
  yardim.addEventListener("close", () => document.body.classList.remove("kilitli"));

  // Kart rehberi ilk kullanımda açık gelir; kapatılırsa bu tarayıcıda kapalı kalır
  const rehber = $("#kart-rehberi");
  try { if (localStorage.getItem("rehber") === "kapali") rehber.open = false; } catch (_) { /* tarayıcı izin vermiyor */ }
  rehber.addEventListener("toggle", () => { try { localStorage.setItem("rehber", rehber.open ? "acik" : "kapali"); } catch (_) { /* kaydedilemedi */ } });

  // ---------------- Olaylar ----------------
  // [11, 12, 13, 20] -> "11–13, 20"
  function sayfaListesi(sayfalar) {
    const gruplar = [];
    sayfalar.forEach((s) => {
      const son = gruplar[gruplar.length - 1];
      if (son && s === son[1] + 1) son[1] = s; else gruplar.push([s, s]);
    });
    return gruplar.map(([a, b]) => (a === b ? a : b === a + 1 ? a + ", " + b : a + "–" + b)).join(", ");
  }
  const ornekMetin = () => (kitapTuru() === "ingilizce" ? ORNEK_METIN_EN : ORNEK_METIN);
  $("#sekme-pdf").addEventListener("click", () => sekmeSec(true));
  $("#sekme-metin").addEventListener("click", () => sekmeSec(false));
  document.querySelector(".sekmeler").addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      sekmeSec(!pdfSekmesi());
      (pdfSekmesi() ? $("#sekme-pdf") : $("#sekme-metin")).focus();
    }
  });
  $("#pdf-girdi").addEventListener("change", (e) => dosyaSec(e.target.files[0]));
  $("#secili-kaldir").addEventListener("click", () => { $("#pdf-girdi").value = ""; dosyaSec(null); });
  const yukle = $("#yukle");
  yukle.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (kitapTuru()) $("#pdf-girdi").click(); else dosyaSec({ name: ".pdf" }); } });
  yukle.addEventListener("click", (e) => { if (!kitapTuru()) { e.preventDefault(); dosyaSec({ name: ".pdf" }); } });
  document.querySelectorAll('input[name="tur"]').forEach((r) => r.addEventListener("change", () => { 
    hataGizle();
    // Kutuda hâlâ hazır örnek duruyorsa seçilen dilin örneğiyle değişir
    const kutu = $("#metin-girdi");
    if (kutu.value === ORNEK_METIN || kutu.value === ORNEK_METIN_EN) kutu.value = ornekMetin();
    dugmeDurumu();
  }));
  ["dragenter", "dragover"].forEach((t) => yukle.addEventListener(t, (e) => { e.preventDefault(); yukle.classList.add("surukle"); }));
  ["dragleave", "drop"].forEach((t) => yukle.addEventListener(t, (e) => { e.preventDefault(); yukle.classList.remove("surukle"); }));
  yukle.addEventListener("drop", (e) => dosyaSec(e.dataTransfer.files[0]));
  $("#metin-girdi").addEventListener("input", dugmeDurumu);
  $("#ornek-btn").addEventListener("click", () => { $("#metin-girdi").value = ornekMetin(); dugmeDurumu(); });
  $("#denetle-btn").addEventListener("click", denetle);
  $("#sayfa-suzgec-kaldir").addEventListener("click", () => {
    sayfaAraligi = null;
    $("#sayfa-suzgec").classList.add("gizli");
    listeyiCiz();
  });
  $("#ara").addEventListener("input", (e) => { arama = e.target.value; gosterilen = SAYFA_BOYUTU; listeyiCiz(); });
  $("#sirala").addEventListener("change", (e) => { siralama = e.target.value; listeyiCiz(); });
  $("#karsilastir-btn").addEventListener("click", () => $("#baski-girdi").click());
  $("#baski-girdi").addEventListener("change", (e) => baskiKarsilastir(e.target.files[0]));
  $("#k-kapat").addEventListener("click", () => { karsilastirma = null; karsilastirmaCiz(); });
  $("#duzeltilenleri-gizle").addEventListener("change", () => { gosterilen = SAYFA_BOYUTU; listeyiCiz(); });
  $("#terimleri-gizle").addEventListener("change", () => { gosterilen = SAYFA_BOYUTU; listeyiCiz(); });
  $("#daha-btn").addEventListener("click", () => { gosterilen += SAYFA_BOYUTU; listeyiCiz(true); });
  $("#yazdir-btn").addEventListener("click", () => { gosterilen = Infinity; listeyiCiz(); window.print(); });
  // Yeni denetim: sonuçlar kapanır, form temizlenir. Seçilen kitap türü ve seçenekler korunur.
  $("#yeni-btn").addEventListener("click", async () => {
    $("#sonuclar").classList.add("kapaniyor");
    $("#yeni-btn").classList.add("gizli");
    await bekleMs(250);
    $("#sonuclar").classList.add("gizli");
    $("#pdf-girdi").value = "";
    $("#metin-girdi").value = "";
    dosyaSec(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  // Geri alınamadığı için iki kez basmak gerekir; ikinci kez basılmazsa düğme eski hâline döner
  let temizleSayaci = null;
  $("#gecmis-temizle").addEventListener("click", async (e) => {
    const d = e.currentTarget;
    clearTimeout(temizleSayaci);
    const eskiHali = () => { d.dataset.onay = ""; d.textContent = "Geçmişi temizle"; };
    if (d.dataset.onay !== "1") {
      d.dataset.onay = "1";
      d.textContent = "Emin misiniz? Silmek için tekrar basın";
      temizleSayaci = setTimeout(eskiHali, 5000);
      return;
    }
    eskiHali();
    try { await postJson("/gecmis/temizle", {}); } catch (_) { toast("Geçmiş temizlenemedi. Site kapalı olabilir."); }
    gecmisCiz();
  });
  gecmisCiz();

  // /?ornek=1 : örnek hatalı metin hazır seçeneklerle denetlenir (tanıtım için)
  if (new URLSearchParams(location.search).get("ornek") === "1") {
    document.querySelector('input[name="tur"][value="sozel"]').checked = true;
    sekmeSec(false);
    $("#metin-girdi").value = ORNEK_METIN;
    $("#tdk-sec").checked = false;
    dugmeDurumu();
    history.replaceState(null, "", "/");
    setTimeout(denetle, 400);
  }

  // Karanlık / aydınlık tema: seçim bu tarayıcıda hatırlanır
  const temaDugme = $("#tema-btn");
  function temaUygula(tema) {
    if (tema) document.documentElement.dataset.tema = tema; else delete document.documentElement.dataset.tema;
    const koyu = tema ? tema === "koyu" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    temaDugme.setAttribute("aria-pressed", String(koyu));
    temaDugme.title = koyu ? "Aydınlık temaya geç" : "Karanlık temaya geç";
  }
  let kayitliTema = null;
  try { kayitliTema = localStorage.getItem("tema"); } catch (_) { /* tarayıcı izin vermiyor */ }
  temaUygula(kayitliTema);
  temaDugme.addEventListener("click", () => {
    const yeni = temaDugme.getAttribute("aria-pressed") === "true" ? "acik" : "koyu";
    document.documentElement.classList.add("tema-gecis");
    temaUygula(yeni);
    try { localStorage.setItem("tema", yeni); } catch (_) { /* kaydedilemedi */ }
    setTimeout(() => document.documentElement.classList.remove("tema-gecis"), 400);
  });

  const ust = $("#ust");
  window.addEventListener("scroll", () => ust.classList.toggle("kaydi", window.scrollY > 8), { passive: true });
  dugmeDurumu();
})();
