"""Mesin data dan sinyal Radar Saham BEI. Tidak ada tampilan di file ini."""
import datetime as dt
import math
import pickle
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

WIB = ZoneInfo("Asia/Jakarta")
JAM_FINAL = dt.time(16, 30)          # data harian dianggap final setelah jam ini
BERKAS_CACHE = Path(tempfile.gettempdir()) / "radar_saham_bei.pkl"

# Aturan sinyal
N_PUNCAK, N_DASAR, KALI_VOLUME, KALI_ATR = 20, 10, 1.5, 3.0
JARAK_HAMPIR = 0.03                  # "hampir beli": maksimal 3% di bawah puncak
SLIP = 0.002                         # selisih harga eksekusi yang diasumsikan saat uji


# ------------------------------------------------------------------ data
def batas_final(sekarang=None):
    """Tanggal bursa terakhir yang datanya sudah final."""
    s = sekarang or dt.datetime.now(WIB)
    h = s.date() if s.time() >= JAM_FINAL else s.date() - dt.timedelta(days=1)
    while h.weekday() > 4:
        h -= dt.timedelta(days=1)
    return h


def daftar_saham():
    d = pd.read_csv(Path(__file__).with_name("saham.csv"))
    return dict(zip(d.kode, d.nama))


def saham_baru():
    """Emiten BEI yang dikenal Yahoo, supaya saham IPO baru ikut masuk."""
    import yfinance as yf

    hasil, mulai = {}, 0
    while mulai < 2000:
        r = yf.screen(yf.EquityQuery("eq", ["region", "id"]), offset=mulai, size=250,
                      sortField="ticker", sortAsc=True)
        isi = r.get("quotes", [])
        for q in isi:
            kode = q.get("symbol", "").removesuffix(".JK")
            if len(kode) == 4 and kode.isalpha():
                hasil[kode] = q.get("longName") or q.get("shortName") or kode
        mulai += 250
        if len(isi) < 250:
            break
    return hasil


def rapikan(d, akhir=None):
    """Seragamkan kolom, buang hari tanpa transaksi dan hari yang belum final."""
    d = d.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
    d = d.dropna(subset=["close"])
    d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    if akhir is not None:
        d = d[d.index <= pd.Timestamp(akhir)]
    d = d[(d.close > 0) & (d.volume.fillna(0) > 0)]
    for k in ("open", "high", "low"):
        d[k] = d[k].where(d[k] > 0, d.close)
    return d.astype(float)


def unduh(simbol, periode="3y"):
    """Unduh beberapa simbol Yahoo. Hasil: {simbol: DataFrame mentah}."""
    import yfinance as yf

    t = yf.download(simbol, period=periode, interval="1d", group_by="ticker", auto_adjust=False,
                    actions=False, progress=False, threads=True, timeout=20)
    if t is None or t.empty:
        return {}
    if not isinstance(t.columns, pd.MultiIndex):
        return {simbol[0]: t}
    ada = set(t.columns.get_level_values(0))
    return {s: t[s] for s in simbol if s in ada and t[s]["Close"].notna().any()}


def ambil(kode, lama=None, lapor=None, ukuran=40, jeda=1.0):
    """Ambil data semua kode secara bertahap. Berhenti bila sumber data menolak.

    lama : hasil sebelumnya, supaya yang gagal saja yang diulang
    lapor: fungsi(selesai, total) untuk bilah kemajuan
    """
    akhir = batas_final()
    hasil = dict((lama or {}).get("saham", {}))
    ihsg = (lama or {}).get("ihsg")
    if ihsg is None:
        try:
            mentah = unduh(["^JKSE"]).get("^JKSE")
            if mentah is not None:
                c = mentah["Close"].dropna()
                c.index = pd.DatetimeIndex(c.index).tz_localize(None).normalize()
                ihsg = c[c.index <= pd.Timestamp(akhir)]
        except Exception:
            ihsg = None
    sisa = [k for k in kode if k not in hasil]
    kosong, gagal, pesan = 0, set(), None
    for i in range(0, len(sisa), ukuran):
        grup = sisa[i:i + ukuran]
        try:
            dapat = unduh([k + ".JK" for k in grup])
        except Exception as e:
            dapat, pesan = {}, f"{type(e).__name__}: {e}"[:300]
        for k in grup:
            if k + ".JK" in dapat:
                hasil[k] = rapikan(dapat[k + ".JK"], akhir)
            else:
                gagal.add(k)
        kosong = 0 if dapat else kosong + 1
        if lapor:
            lapor(min(i + ukuran, len(sisa)), len(sisa))
        if kosong >= 3:                       # tiga kelompok berturut-turut ditolak
            gagal.update(sisa[i + ukuran:])
            break
        time.sleep(jeda if dapat else jeda * 5)
    return {"saham": hasil, "ihsg": ihsg, "akhir": akhir, "gagal": sorted(gagal),
            "terhenti": kosong >= 3, "pesan": pesan}


def simpan_cache(data):
    try:
        BERKAS_CACHE.write_bytes(pickle.dumps(data))
    except OSError:
        pass


def baca_cache():
    try:
        d = pickle.loads(BERKAS_CACHE.read_bytes())
        return d if d["akhir"] == batas_final() and d["saham"] else None
    except Exception:
        return None


# ------------------------------------------------------------------ sinyal
def indikator(d):
    c, h, l, v = d.close, d.high, d.low, d.volume
    tr = np.maximum(h - l, np.maximum((h - c.shift()).abs(), (l - c.shift()).abs()))
    return d.assign(
        ma50=c.rolling(50).mean(), ma200=c.rolling(200).mean(),
        atr=tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean(),
        puncak=h.rolling(N_PUNCAK).max().shift(), dasar=l.rolling(N_DASAR).min().shift(),
        puncak_besok=h.rolling(N_PUNCAK).max(), dasar_besok=l.rolling(N_DASAR).min(),
        vol_rata=v.rolling(20).mean().shift(), nilai=(c * v).rolling(60).median(),
    )


def jalankan(d, min_nilai, min_harga):
    """Jalankan aturan hari demi hari.

    status 0 = tidak pegang, 1 = baru sinyal beli, 2 = pegang
    sinyal 1 = beli, -1 = jual
    """
    c, o = d.close.to_numpy(), d.open.to_numpy()
    dasar, atr = d.dasar.to_numpy(), d.atr.to_numpy()
    syarat = ((d.close > d.ma200) & (d.ma50 > d.ma200) & (d.close > d.puncak)
              & (d.volume > KALI_VOLUME * d.vol_rata) & (d.nilai > min_nilai)
              & (d.close >= min_harga)).to_numpy()
    n = len(d)
    status, sinyal = np.zeros(n, int), np.zeros(n, int)
    stop, masuk = np.full(n, np.nan), np.full(n, np.nan)
    st, sl, en = 0, math.nan, math.nan
    for i in range(n):
        if st == 1:
            en = o[i]
            st = 0 if o[i] <= sl else 2
        if st == 2 and (c[i] < sl or c[i] < dasar[i]):
            sinyal[i], st = -1, 0
            stop[i], masuk[i] = sl, en
        elif st == 0 and syarat[i]:
            sinyal[i], st = 1, 1
            sl, en = c[i] - KALI_ATR * atr[i], c[i]
        if st:
            stop[i], masuk[i] = sl, en
        status[i] = st
    r = d.assign(status=status, sinyal=sinyal, stop=stop, masuk=masuk)
    r["batas"] = np.where(status > 0, np.fmax(stop, d.dasar_besok), np.nan)
    return r


def fraksi(p, naik=False):
    """Bulatkan ke fraksi harga BEI."""
    f = 1 if p < 200 else 2 if p < 500 else 5 if p < 2000 else 10 if p < 5000 else 25
    return int((math.ceil if naik else math.floor)(p / f) * f)


def hitung_lot(harga, stop, modal, risiko, maks):
    if not harga > stop:
        return 0
    lembar = min(modal * risiko / (harga - stop), modal * maks / harga)
    return max(0, int(lembar // 100))


def cek_syarat(b, min_nilai, min_harga):
    """Daftar syarat beli: (nama, terpenuhi, keterangan)."""
    m = 1e9
    if math.isnan(b.ma200):
        return [("Riwayat harga cukup", False, "Butuh minimal 200 hari bursa")]
    return [
        ("Tren panjang naik", b.close > b.ma200, f"Harga {rb(b.close)}, rata-rata 200 hari {rb(b.ma200)}"),
        ("Tren menengah naik", b.ma50 > b.ma200, f"Rata-rata 50 hari {rb(b.ma50)}, 200 hari {rb(b.ma200)}"),
        ("Menembus puncak 20 hari", b.close > b.puncak, f"Tutup {rb(b.close)}, puncak sebelumnya {rb(b.puncak)}"),
        ("Volume ramai", b.volume > KALI_VOLUME * b.vol_rata,
         f"{b.volume / b.vol_rata:.1f}x rata-rata, minimal 1,5x".replace(".", ",", 1)),
        ("Cukup likuid", b.nilai > min_nilai and b.close >= min_harga,
         f"Transaksi harian sekitar Rp {b.nilai / m:,.1f} miliar".replace(",", "_").replace(".", ",").replace("_", ".")),
    ]


def rb(x):
    """Angka bulat dengan titik ribuan."""
    return "-" if x is None or x != x else f"{x:,.0f}".replace(",", ".")


def pindai(ind, nama, min_nilai, min_harga):
    """Ringkas kondisi terakhir semua saham."""
    tanggal = pd.Series([d.index[-1] for d in ind.values() if len(d)])
    pasar = tanggal.mode().max()
    baris = []
    for k, d in ind.items():
        if not len(d):
            continue
        r = jalankan(d, min_nilai, min_harga)
        b = r.iloc[-1]
        aktif = r.index[-1] == pasar
        naik = b.close > b.ma200 and b.ma50 > b.ma200
        likuid = b.nilai > min_nilai and b.close >= min_harga
        if not aktif:
            ket = "Tidak aktif"
        elif b.sinyal == 1:
            ket = "Beli"
        elif b.sinyal == -1:
            ket = "Jual"
        elif b.status == 2:
            ket = "Tahan"
        elif naik and likuid and b.close >= b.puncak_besok * (1 - JARAK_HAMPIR):
            ket = "Hampir"
        else:
            ket = "Tunggu"
        beli = np.flatnonzero(r.sinyal.to_numpy() == 1)
        baris.append(dict(
            kode=k, nama=nama.get(k, k), ket=ket, tutup=b.close,
            ubah=b.close / r.close.iloc[-2] - 1 if len(r) > 1 else 0.0,
            stop=b.stop, batas=b.batas, masuk=b.masuk, puncak=b.puncak_besok, puncak_lama=b.puncak,
            kali_vol=b.volume / b.vol_rata if b.vol_rata else np.nan,
            vol_butuh=KALI_VOLUME * d.volume.iloc[-20:].mean(), nilai=b.nilai, nilai_hari=b.close * b.volume,
            hari=len(r) - 1 - beli[-1] if len(beli) else np.nan, tgl=r.index[-1], likuid=likuid,
        ))
    return pd.DataFrame(baris), pasar


def ringkas_pasar(ind, hari=250):
    """Per hari: persen saham di atas rata-rata 200 hari dan total nilai transaksi."""
    ada = {k: d for k, d in ind.items() if len(d)}
    acuan = pd.Series(1, pd.concat([pd.Series(d.index) for d in ada.values()]).value_counts().loc[lambda x: x > len(ada) * .3].index)
    t = acuan.sort_index().index[-hari:]
    atas = pd.DataFrame({k: (d.close > d.ma200).where(d.ma200.notna()).astype(float) for k, d in ada.items()}).reindex(t).ffill(limit=5)
    nilai = pd.DataFrame({k: d.close * d.volume for k, d in ada.items()}).reindex(t).sum(axis=1)
    return pd.DataFrame({"lebar": atas.mean(axis=1) * 100, "nilai": nilai})


def nilai_posisi(d, harga, tanggal):
    """Aturan jual untuk posisi milik pengguna, dihitung dari harga belinya sendiri."""
    lalu = d[d.index <= pd.Timestamp(tanggal)]
    atr = pd.concat([lalu.atr.dropna().iloc[-1:], d.atr.dropna().iloc[:1]])
    stop = harga - KALI_ATR * atr.iloc[0] if len(atr) else harga * 0.9   # saham baru: stop 10%
    sejak = d[d.index > pd.Timestamp(tanggal)]
    kena = sejak[(sejak.close < stop) | (sejak.close < sejak.dasar)]
    return dict(stop=stop, batas=float(np.fmax(stop, d.dasar_besok.iloc[-1])),
                jual_sejak=kena.index[0] if len(kena) else None, tutup=d.close.iloc[-1])


# ------------------------------------------------------------------ emas
GRAM_PER_OZ = 31.1034768
PITA_EMAS = 0.03                     # harus lewat 3% dari rata-rata 200 hari supaya sinyal tidak bolak-balik
PREMI_BELI, PREMI_JUAL = 1.042, 1.009  # harga Pegadaian dibanding harga dunia, rata-rata 11-23 Des 2026


def ambil_emas(sekarang=None):
    """Harga penutupan emas dunia dalam rupiah per gram."""
    data = unduh(["GC=F", "IDR=X"], "5y")
    if "GC=F" not in data or "IDR=X" not in data:
        raise RuntimeError("harga emas atau kurs tidak tersedia")
    seri = []
    for s in ("GC=F", "IDR=X"):
        c = data[s]["Close"].dropna()
        c.index = pd.DatetimeIndex(c.index).tz_localize(None).normalize()
        c = c[~c.index.duplicated(keep="last")].sort_index()
        wajar = c.rolling(11, center=True, min_periods=1).median()
        seri.append(c[(c / wajar - 1).abs() < 0.15])       # buang angka yang jelas salah
    emas, kurs = seri
    ny = sekarang or dt.datetime.now(ZoneInfo("America/New_York"))
    akhir = ny.date() if ny.hour >= 17 else ny.date() - dt.timedelta(days=1)
    emas = emas[emas.index <= pd.Timestamp(akhir)]
    return (emas * kurs.reindex(emas.index, method="ffill") / GRAM_PER_OZ).dropna()


def sinyal_emas(harga):
    """Beli saat harga lewat 3% di atas rata-rata 200 hari, jual saat lewat 3% di bawahnya."""
    d = pd.DataFrame({"harga": harga, "rata": harga.rolling(200).mean()})
    pegang, status, sinyal = 0, [], []
    for h, r in zip(d.harga, d.rata):
        s = 0
        if r == r:
            if not pegang and h > r * (1 + PITA_EMAS):
                pegang, s = 1, 1
            elif pegang and h < r * (1 - PITA_EMAS):
                pegang, s = 0, -1
        status.append(pegang)
        sinyal.append(s)
    return d.assign(status=status, sinyal=sinyal)


# ------------------------------------------------------------------ uji aturan
def transaksi(r, kode, biaya_beli, biaya_jual):
    o, c, t = r.open.to_numpy(), r.close.to_numpy(), r.index
    sinyal, status = r.sinyal.to_numpy(), r.status.to_numpy()
    hasil, n = [], len(r)
    for i in np.flatnonzero(sinyal == 1):
        if i + 1 >= n or (status[i + 1] == 0 and sinyal[i + 1] != -1):
            continue                          # belum dieksekusi atau dibatalkan
        k = i + 1
        while k < n and sinyal[k] != -1:
            k += 1
        selesai = k < n - 1
        keluar = o[k + 1] if selesai else c[-1]
        akhir = k + 1 if selesai else n - 1
        beli, stop = o[i + 1], r.stop.iloc[i]
        hasil.append(dict(kode=kode, masuk=t[i + 1], keluar=t[akhir], beli=beli, jual=keluar, stop=stop,
                          vol=r.volume.iloc[i] / r.vol_rata.iloc[i], selesai=selesai,
                          hasil=keluar * (1 - biaya_jual - SLIP) / (beli * (1 + biaya_beli + SLIP)) - 1))
    return hasil


def semua_transaksi(ind, min_nilai, min_harga, biaya_beli, biaya_jual):
    t = []
    for k, d in ind.items():
        if len(d) > 201:
            t += transaksi(jalankan(d, min_nilai, min_harga), k, biaya_beli, biaya_jual)
    return pd.DataFrame(t)


def simulasi(trx, ind, risiko, maks, biaya_beli, biaya_jual, slot=8):
    """Nilai portofolio harian (awal = 100) dengan maksimal `slot` saham."""
    kode = trx.kode.unique()
    harga = pd.DataFrame({k: ind[k].close for k in kode}).sort_index().ffill()
    hari = harga.index[harga.index >= trx.masuk.min()]
    per_hari = {h: g.sort_values("vol", ascending=False) for h, g in trx.groupby("masuk")}
    kas, pegang, nilai = 100.0, {}, []
    for h in hari:
        for k in [k for k, p in pegang.items() if p.selesai and p.keluar == h]:
            p = pegang.pop(k)
            kas += p.lembar * p.jual * (1 - biaya_jual - SLIP)
        baris = harga.loc[h]
        total = kas + sum(p.lembar * baris[k] for k, p in pegang.items())
        for p in per_hari.get(h, pd.DataFrame()).itertuples():
            if len(pegang) >= slot or p.kode in pegang or p.beli <= p.stop:
                continue
            belanja = min(risiko * total * p.beli / (p.beli - p.stop), maks * total,
                          kas / (1 + biaya_beli + SLIP))
            if belanja < 0.001 * total:
                continue
            kas -= belanja * (1 + biaya_beli + SLIP)
            pos = pd.Series(p._asdict())
            pos["lembar"] = belanja / p.beli
            pegang[p.kode] = pos
        nilai.append(kas + sum(p.lembar * baris[k] for k, p in pegang.items()))
    return pd.Series(nilai, index=hari)
