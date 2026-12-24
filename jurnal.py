"""Catatan beli dan jual milik pengguna. Hanya hitungan, tanpa tampilan."""
import json

import pandas as pd

KOLOM = ["id", "jenis", "kode", "harga", "jumlah", "tanggal", "biaya"]   # jumlah: lembar saham atau gram emas
EMAS = "EMAS_GRAM"


def urut(catatan):
    # pada tanggal yang sama, urutan pencatatan yang dipakai
    return sorted(catatan, key=lambda c: (c["tanggal"], c["id"]))


def periksa(catatan):
    """Pesan kesalahan kalau ada penjualan yang melebihi kepemilikan, atau None."""
    punya = {}
    for c in urut(catatan):
        n = punya.get(c["kode"], 0) + (c["jumlah"] if c["jenis"] == "beli" else -c["jumlah"])
        if n < -1e-6:
            return "Jumlah yang dijual melebihi yang Anda punya pada tanggal itu."
        punya[c["kode"]] = n
    return None


def hitung(catatan):
    """Posisi berjalan dan hasil penjualan, dengan harga modal rata-rata termasuk biaya."""
    pos, jual = {}, []
    for c in urut(catatan):
        p = pos.setdefault(c["kode"], dict(jumlah=0.0, modal=0.0, sejak=c["tanggal"], harga_rata=0.0))
        if c["jenis"] == "beli":
            if p["jumlah"] < 1e-9:
                p.update(jumlah=0.0, modal=0.0, sejak=c["tanggal"], harga_rata=0.0)
            p["harga_rata"] = (p["harga_rata"] * p["jumlah"] + c["harga"] * c["jumlah"]) / (p["jumlah"] + c["jumlah"])
            p["jumlah"] += c["jumlah"]
            p["modal"] += c["harga"] * c["jumlah"] + c["biaya"]
        else:
            modal = p["modal"] * min(1.0, c["jumlah"] / p["jumlah"]) if p["jumlah"] else 0.0
            untung = c["harga"] * c["jumlah"] - c["biaya"] - modal
            jual.append(dict(kode=c["kode"], tanggal=c["tanggal"], jumlah=c["jumlah"], harga=c["harga"],
                             untung=untung, hasil=untung / modal if modal else 0.0))
            p["jumlah"] -= c["jumlah"]
            p["modal"] -= modal
    return {k: p for k, p in pos.items() if p["jumlah"] > 1e-6}, jual


def riwayat(catatan, harga):
    """Modal tertanam, nilai, dan untung/rugi per hari. harga: {kode: Series harga jual}."""
    if not catatan:
        return pd.DataFrame(columns=["modal", "nilai", "untung"])
    awal = pd.Timestamp(min(c["tanggal"] for c in catatan))
    hari = pd.DatetimeIndex([])
    for k in {c["kode"] for c in catatan}:
        if k in harga:
            hari = hari.union(harga[k].index[harga[k].index >= awal])
    hari = hari.union(pd.DatetimeIndex([c["tanggal"] for c in catatan])).unique().sort_values()
    pas = {k: s.reindex(hari.union(s.index)).ffill().reindex(hari) for k, s in harga.items()}
    baris, daftar, i = [], urut(catatan), 0
    terakhir, terealisasi = {}, 0.0
    for h in hari:
        while i < len(daftar) and pd.Timestamp(daftar[i]["tanggal"]) <= h:
            terakhir[daftar[i]["kode"]] = daftar[i]["harga"]
            i += 1
            pos, jual = hitung(daftar[:i])
            terealisasi = sum(j["untung"] for j in jual)
        nilai = modal = 0.0
        for k, p in pos.items():
            x = pas[k].get(h) if k in pas else None
            nilai += p["jumlah"] * (x if x is not None and x == x else terakhir[k])
            modal += p["modal"]
        baris.append((modal, nilai, nilai - modal + terealisasi))
    return pd.DataFrame(baris, index=hari, columns=["modal", "nilai", "untung"])


def ke_teks(catatan):
    return json.dumps(catatan, separators=(",", ":"))


def dari_teks(teks):
    """Baca catatan dari penyimpanan browser atau file cadangan. Isi yang rusak ditolak."""
    hasil = []
    for i, c in enumerate(json.loads(teks or "[]")):
        c = dict(id=int(c.get("id", i)), jenis=str(c["jenis"]), kode=str(c["kode"])[:12].upper(), harga=float(c["harga"]),
                 jumlah=float(c["jumlah"]), tanggal=str(pd.Timestamp(c["tanggal"]).date()), biaya=float(c.get("biaya", 0)))
        if c["jenis"] not in ("beli", "jual") or not c["harga"] > 0 or not c["jumlah"] > 0:
            raise ValueError("isi catatan tidak dikenal")
        hasil.append(c)
    if periksa(hasil):
        raise ValueError("urutan jual beli tidak cocok")
    return hasil
