#!/usr/bin/env python3
"""Kendi veri modu: API-Football aboneliği bittiği için puan durumu ve haftanın maçları
kendi-veri/sonuclar.csv'den (maç sonu görevi skorları doldurur) hesaplanır.

Yazdıkları (derlemede Hugo bunları sayfaya gömer; data/veri/ git'e girmez):
  data/veri/puan.json    Süper Lig puan durumu (kendi: true)
  data/veri/maclar.json  bugün -3 / +4 gün maçları (+ "ozet": anasayfa kutusu için seçilmiş liste)

Sıralama: puan, averaj, atılan gol, (eşitse) takım adı. Süper Lig'de ikili averaj yalnızca sezon sonunda bakılır.
Canlı skor yok: skor, maç sonu görevi CSV'yi doldurunca görünür.
Yalnızca Python standart kütüphanesi. veri_cek.py'den SONRA çalışmalı (onun yazdığını ezer).
"""
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import veri_cek  # noqa: E402  (yaz, zenginlestir, VERI)

KOK = Path(__file__).resolve().parent.parent
KV = KOK / "kendi-veri"
TR = timezone(timedelta(hours=3))


def oku_sonuclar():
    with open(KV / "sonuclar.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def bitti(r):
    return r.get("durum") == "bitti" and r.get("ev_gol") not in ("", None) and r.get("dep_gol") not in ("", None)


def puan_hesapla(satirlar, idler):
    t = {}
    sirali = sorted((r for r in satirlar if bitti(r)), key=lambda r: r["tarih"])
    for r in sirali:
        eg, dg = int(r["ev_gol"]), int(r["dep_gol"])
        for ad, a, y in ((r["ev"], eg, dg), (r["dep"], dg, eg)):
            s = t.setdefault(ad, {"takim": ad, "id": idler.get(ad), "o": 0, "g": 0, "b": 0, "m": 0, "a": 0, "y": 0, "form": ""})
            s["o"] += 1
            s["a"] += a
            s["y"] += y
            sonuc = "W" if a > y else ("D" if a == y else "L")
            s["g" if sonuc == "W" else "b" if sonuc == "D" else "m"] += 1
            s["form"] = (s["form"] + sonuc)[-5:]
    for ad in idler:  # henüz maçı olmayan takım da tabloda görünsün
        t.setdefault(ad, {"takim": ad, "id": idler[ad], "o": 0, "g": 0, "b": 0, "m": 0, "a": 0, "y": 0, "form": ""})
    for s in t.values():
        s["av"] = s["a"] - s["y"]
        s["p"] = 3 * s["g"] + s["b"]
    tablo = sorted(t.values(), key=lambda s: (-s["p"], -s["av"], -s["a"], s["takim"]))
    for i, s in enumerate(tablo, 1):
        s["sira"] = i
    return tablo


def main():
    fikstur = json.loads((KV / "fikstur.json").read_text(encoding="utf-8"))
    satirlar = oku_sonuclar()
    idler = {}
    for m in fikstur["maclar"]:
        idler[m["ev"]], idler[m["dep"]] = m.get("evId"), m.get("depId")
    skorlar = {str(r["id"]): r for r in satirlar if bitti(r)}

    simdi = datetime.now(TR)
    tablo = puan_hesapla(satirlar, idler)
    simdi_iso = simdi.isoformat(timespec="seconds")
    veri_cek.yaz(veri_cek.VERI / "puan.json", {"guncellendi": simdi_iso, "sezon": fikstur.get("sezon"), "lig": "203", "kendi": True, "tablo": tablo})

    maclar = []
    for m in fikstur["maclar"]:
        m = dict(m)
        r = skorlar.get(str(m["id"]))
        if r:
            m["durum"], m["evGol"], m["depGol"], m["dakika"] = "FT", int(r["ev_gol"]), int(r["dep_gol"]), 90
        else:
            m["durum"], m["evGol"], m["depGol"], m["dakika"] = "NS", None, None, None
        maclar.append(m)

    def tarih(m):
        return datetime.fromisoformat(m["tarih"])

    hafta = [m for m in maclar if simdi - timedelta(days=3) <= tarih(m) <= simdi + timedelta(days=4)]
    hafta.sort(key=tarih)
    yakin = [m for m in hafta if m["durum"] == "NS" and tarih(m) - simdi < timedelta(hours=36)]
    ozet = yakin or [m for m in hafta if m["durum"] == "FT"][-4:]
    ozet = ozet[:6]
    veri_cek.yaz(veri_cek.VERI / "maclar.json", {"guncellendi": simdi_iso, "canli": False, "kendi": True, "maclar": hafta, "ozet": ozet})
    print(f"::notice title=Kendi veri::puan: {len(tablo)} takım, {sum(1 for r in satirlar if bitti(r))} biten maç; hafta: {len(hafta)} maç")


if __name__ == "__main__":
    main()
