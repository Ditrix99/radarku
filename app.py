"""Radar Saham BEI - jalankan dengan: streamlit run app.py"""
import datetime as dt
import html
import json
import threading

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import gaya as gy
import jurnal as jr
import mesin as m

st.set_page_config(page_title="Radar Saham BEI", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")
ss = st.session_state
if gy.pasang_tema(st) and not ss.get("tema"):
    ss["tema"] = True
    st.rerun()
st.markdown(gy.CSS, unsafe_allow_html=True)
POLOS = dict(displayModeBar=False, scrollZoom=False)


# ------------------------------------------------------------------ bantuan
def rp(x):
    return ("-" if x < 0 else "") + "Rp\u00a0" + m.rb(abs(x))


def persen(x, tanda=True):
    return f"{x * 100:{'+' if tanda else ''}.1f}%".replace(".", ",")


def kali(x):
    return f"{x:.1f}x".replace(".", ",")


def angka(x, d=4):
    return f"{x:.{d}f}".rstrip("0").rstrip(".").replace(".", ",")


def tgl(x):
    bulan = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()
    return f"{x.day} {bulan[x.month - 1]} {x.year}"


def berwarna(x, teks=None):
    kelas = "naik" if x >= 0.0005 else "turun" if x <= -0.0005 else ""
    return f'<i class="{kelas}">{teks or persen(x)}</i>'


def hari_ini():
    return dt.datetime.now(m.WIB).date()


def tampil(f, kunci=None):
    st.plotly_chart(f, width="stretch", config=POLOS, theme=None, key=kunci)


def petak(isi):
    st.html('<div class="petak">' + "".join(f"<div><span>{a}</span><b>{b}</b></div>" for a, b in isi) + "</div>")


def kaki():
    tampilkan_dialog()
    st.divider()
    st.caption("Alat bantu berbasis aturan, bukan rekomendasi investasi. Keputusan dan risiko ada pada Anda.")


# ------------------------------------------------------------------ catatan pengguna, disimpan di browser
AWAL = dict(modal=10_000_000, risiko=1.0, maks=20, min_nilai=10.0, min_harga=100, bb=0.15, bj=0.25)
ss.setdefault("catatan", [])
ss.setdefault("atur", dict(AWAL))
ss.setdefault("dimuat", False)

KUNCI = "radar_saham_bei"
baca_browser = st.components.v2.component("baca_browser", html="<span></span>", js=f"""
export default function ({{ setStateValue, parentElement }}) {{
  if (parentElement.dataset?.sudah) return;
  if (parentElement.dataset) parentElement.dataset.sudah = "1";
  let isi = "gagal";
  try {{ isi = window.localStorage.getItem("{KUNCI}") ?? "{{}}"; }} catch (e) {{}}
  setStateValue("isi", isi);
}}""")
tulis_browser = st.components.v2.component("tulis_browser", html="<span></span>", js=f"""
export default function ({{ data }}) {{
  try {{ window.localStorage.setItem("{KUNCI}", data.tulis); }} catch (e) {{}}
}}""")


def isi_simpanan():
    return json.dumps({"catatan": ss["catatan"], "atur": ss["atur"]})


def sinkron():
    """Baca sekali saat halaman dibuka, lalu tulis setiap ada perubahan."""
    if ss["dimuat"]:
        tulis_browser(key="tulis", data={"tulis": isi_simpanan()}, height=1)
        return
    hasil = baca_browser(key="baca", default={"isi": None}, on_isi_change=lambda: None, height=1)
    if hasil.isi is not None:
        ss["dimuat"] = True
        try:
            d = json.loads(hasil.isi)
            sudah = ss["catatan"]
            ss["catatan"] = jr.dari_teks(json.dumps(d.get("catatan", []))) + sudah
            batas = dict(modal=(1e5, 1e15), risiko=(.1, 5), maks=(5, 100), min_nilai=(0, 1e6), min_harga=(1, 1e6), bb=(0, 1), bj=(0, 1))
            ss["atur"] = {k: type(v)(min(max(float(d.get("atur", {}).get(k, v)), batas[k][0]), batas[k][1])) for k, v in AWAL.items()}
            ss["versi_atur"] = ss.get("versi_atur", 0) + 1
        except Exception:
            ss["pesan"] = "Penyimpanan browser tidak bisa dibaca. Simpan cadangan lewat halaman Portofolio."
        st.rerun()


def punya():
    return jr.hitung(ss["catatan"])[0]


def tambah(jenis, kode, harga, jumlah, tanggal):
    biaya = 0 if kode == jr.EMAS else harga * jumlah * ss["atur"]["bb" if jenis == "beli" else "bj"] / 100
    c = dict(id=max([x["id"] for x in ss["catatan"]], default=0) + 1, jenis=jenis, kode=kode, harga=float(harga),
             jumlah=float(jumlah), tanggal=str(tanggal), biaya=float(biaya))
    salah = jr.periksa(ss["catatan"] + [c])
    if salah:
        st.error(salah)
        return
    ss["catatan"] = ss["catatan"] + [c]
    tutup()
    ss["pesan"] = f"{'Pembelian' if jenis == 'beli' else 'Penjualan'} {'emas' if kode == jr.EMAS else kode} dicatat."
    st.rerun()


def buka(jenis, *isi):
    ss["dialog"] = (jenis, isi)


def tutup():
    ss.pop("dialog", None)


@st.dialog("Catat pembelian", on_dismiss=tutup)
def dialog_beli(kode=None, harga=None, lot=None):
    st.markdown("Isi sesuai transaksi yang sudah Anda lakukan. Ini hanya catatan, bukan order.")
    if kode is None:
        daftar = gudang()["nama"] or {}
        kode = st.selectbox("Saham", sorted(daftar), index=None, placeholder="Pilih kode",
                            format_func=lambda x: f"{x} · {daftar.get(x, x)}")
    emas = kode == jr.EMAS
    st.markdown(f"**{'Tabungan Emas' if emas else kode or ''}**")
    h = st.number_input("Harga beli per gram (Rp)" if emas else "Harga beli per lembar (Rp)", 1, None, int(harga) if harga else None)
    n = (st.number_input("Jumlah (gram)", 0.0001, None, None, 0.1, format="%.4f") if emas
         else st.number_input("Jumlah (lot)", 1, None, int(lot) if lot else None))
    t = st.date_input("Tanggal beli", hari_ini(), max_value=hari_ini(), format="DD/MM/YYYY")
    if h and n:
        st.markdown(f"Total {rp(h * n * (1 if emas else 100))}, belum termasuk biaya.")
    if st.button("Simpan pembelian", type="primary", width="stretch"):
        if kode and h and n:
            tambah("beli", kode, h, n * (1 if emas else 100), t)
        else:
            st.error("Lengkapi dulu saham, harga, dan jumlahnya.")


@st.dialog("Catat penjualan", on_dismiss=tutup)
def dialog_jual(kode, harga=None):
    p = punya()[kode]
    emas = kode == jr.EMAS
    ada = p["jumlah"] if emas else round(p["jumlah"] / 100)
    st.markdown("Isi sesuai transaksi yang sudah Anda lakukan. Ini hanya catatan, bukan order.")
    st.markdown(f"**{'Tabungan Emas' if emas else kode}**, Anda punya {angka(ada)} {'gram' if emas else 'lot'}.")
    h = st.number_input("Harga jual per gram (Rp)" if emas else "Harga jual per lembar (Rp)", 1, None, int(harga) if harga else None)
    n = (st.number_input("Jumlah (gram)", 0.0001, float(ada), float(ada), 0.1, format="%.4f") if emas
         else st.number_input("Jumlah (lot)", 1, int(ada), int(ada)))
    t = st.date_input("Tanggal jual", hari_ini(), min_value=dt.date.fromisoformat(p["sejak"]), max_value=hari_ini(), format="DD/MM/YYYY")
    if h and n:
        lembar = n * (1 if emas else 100)
        bersih = h * lembar * (1 - (0 if emas else ss["atur"]["bj"] / 100)) - p["modal"] * lembar / p["jumlah"]
        st.markdown(f"Perkiraan hasil setelah biaya: **{'untung' if bersih >= 0 else 'rugi'} {rp(abs(bersih))}**.")
    if st.button("Simpan penjualan", type="primary", width="stretch"):
        if h and n:
            tambah("jual", kode, h, n * (1 if emas else 100), t)
        else:
            st.error("Lengkapi dulu harga dan jumlahnya.")


def tombol(kode, harga, asal, lot=None, beli=True, harga_jual=None):
    """Tombol pencatat. Tombol jual hanya muncul kalau pengguna punya."""
    milik = kode in punya()
    if not (beli or milik):
        return
    with st.container(horizontal=True, gap="small"):
        if beli:
            st.button("Saya sudah beli", key=f"beli-{asal}-{kode}", on_click=buka, args=("beli", kode, harga, lot))
        if milik:
            st.button("Saya sudah jual", key=f"jual-{asal}-{kode}", on_click=buka, args=("jual", kode, harga_jual or harga))


def tampilkan_dialog():
    if "dialog" in ss:
        jenis, isi = ss["dialog"]
        if jenis == "jual" and isi[0] not in punya():
            tutup()
        else:
            (dialog_beli if jenis == "beli" else dialog_jual)(*isi)


# ------------------------------------------------------------------ data
@st.cache_resource
def gudang():
    return {"kunci": threading.Lock(), "data": None, "nama": None, "ind": None, "versi": 0, "tunda": None, "tambahan": {}}


def muat(ulang_gagal=False):
    g = gudang()
    with g["kunci"]:
        segar = g["data"] is not None and g["data"]["akhir"] == m.batas_final()
        sekarang = dt.datetime.now()
        if segar and not ulang_gagal:
            return g
        if g["ind"] and g["tunda"] and sekarang < g["tunda"]:
            return g                          # sumber data baru saja menolak, pakai data lama dulu
        nama = {**m.daftar_saham(), **g["tambahan"]}
        data = None if ulang_gagal else m.baca_cache()
        lama = g["data"] if ulang_gagal and segar else data
        if data is None or set(nama) - set(data["saham"]) - set(data["gagal"]):
            wadah = st.empty()
            with wadah.status("Mengambil data harga semua saham BEI. Pertama kali butuh beberapa menit.", expanded=True):
                bilah = st.progress(0.0, "Memeriksa daftar saham")
                try:
                    nama = {**m.saham_baru(), **nama}
                except Exception:
                    pass
                data = m.ambil(sorted(nama), lama, lambda a, b: bilah.progress(a / b, f"{a} dari {b} saham"))
                data["nama"] = nama
            wadah.empty()
            if not data["saham"] and g["ind"]:
                g["tunda"] = sekarang + dt.timedelta(minutes=15)
                return g
            if data["saham"] and not data["terhenti"]:
                m.simpan_cache(data)
        g["data"], g["nama"] = data, data.get("nama", nama)
        g["ind"] = {k: m.indikator(d) for k, d in data["saham"].items() if len(d)}
        g["versi"] += 1
    return g


@st.cache_data(show_spinner="Memindai semua saham", max_entries=8)
def hasil_pindai(versi, min_nilai, min_harga):
    g = gudang()
    return m.pindai(g["ind"], g["nama"], min_nilai, min_harga)


@st.cache_data(show_spinner="Merangkum kondisi pasar", max_entries=2)
def kondisi_pasar(versi):
    return m.ringkas_pasar(gudang()["ind"])


@st.cache_data(show_spinner="Menguji aturan pada data historis", max_entries=4)
def hasil_uji(versi, min_nilai, min_harga, risiko, maks, bb, bj):
    ind = gudang()["ind"]
    trx = m.semua_transaksi(ind, min_nilai, min_harga, bb, bj)
    return (trx, m.simulasi(trx, ind, risiko, maks, bb, bj)) if len(trx) else (trx, None)


@st.cache_data(ttl=3600, show_spinner="Mengambil harga emas dan kurs rupiah")
def harga_emas():
    return m.ambil_emas()


# ------------------------------------------------------------------ halaman emas
def halaman_emas():
    try:
        d = m.sinyal_emas(harga_emas())
    except Exception:
        st.error("Harga emas belum bisa diambil dari Yahoo Finance. Coba lagi sekitar 15 menit lagi.")
        if st.button("Coba lagi"):
            st.rerun()
        return
    b = d.iloc[-1]
    t = d.iloc[-250:]
    ubah = b.harga / d.harga.iloc[-2] - 1
    tanda = {1: "BELI", -1: "JUAL"}.get(b.sinyal, "TAHAN" if b.status else "TUNGGU")
    st.html(gy.poster("emas", rp(b.harga), f"emas dunia per gram, {persen(ubah)}, satu tahun terakhir",
                      gy.siluet(t.harga, gy.KUNING, t.rata if t.rata.notna().all() else None),
                      gy.pita(t.harga.pct_change(), gy.MERAH, gy.KREM), "naik turun harian", gy.MERAH,
                      [("sinyal tren", tanda), ("rata-rata 200 hari", rp(b.rata)), ("data penutupan", tgl(d.index[-1])),
                       ("tempat beli", "Pegadaian")]))

    st.subheader("Harga Pegadaian hari ini")
    st.markdown("Angka di bawah masih **perkiraan** dari harga dunia. Ganti dengan harga Tabungan Emas yang tampil di "
                "aplikasi atau situs Pegadaian.")
    a, c = st.columns(2)
    beli = a.number_input("Harga beli (Rp per 0,01 gram)", 1, None, int(round(b.harga * m.PREMI_BELI / 1000) * 10), 10) * 100
    jual = c.number_input("Harga jual (Rp per 0,01 gram)", 1, None, int(round(b.harga * m.PREMI_JUAL / 1000) * 10), 10) * 100
    if jual > beli:
        st.error("Harga jual lebih tinggi dari harga beli. Cek lagi, mungkin tertukar.")
        return
    atas, bawah = b.rata * (1 + m.PITA_EMAS) * beli / b.harga, b.rata * (1 - m.PITA_EMAS) * jual / b.harga
    lalu = d[d.sinyal != 0]
    sejak = f" Sinyal terakhir: {'beli' if lalu.sinyal.iloc[-1] == 1 else 'jual'} pada {tgl(lalu.index[-1])}." if len(lalu) else ""
    ket = {"BELI": "Harga baru saja masuk tren naik.",
           "JUAL": "Harga baru saja masuk tren turun. Untuk simpanan jangka panjang, tidak perlu dijual.",
           "TAHAN": f"Tren masih naik.{sejak}", "TUNGGU": f"Tren sedang turun, belum ada sinyal beli.{sejak}"}[tanda]
    petak([("Sinyal tren", tanda), ("Jual per gram di bawah" if b.status else "Beli per gram di atas", m.rb(bawah if b.status else atas)),
           ("Impas kalau harga jual naik", persen(beli / jual - 1, False))])
    st.markdown(ket)
    tombol(jr.EMAS, beli, "emas", harga_jual=jual)

    milik = punya().get(jr.EMAS)
    if milik:
        nilai = milik["jumlah"] * jual
        st.subheader("Emas yang saya punya")
        petak([("Jumlah", f"{angka(milik['jumlah'])} gram"), ("Nilai kalau dijual", rp(nilai)),
               ("Untung/rugi", berwarna(nilai / milik["modal"] - 1)), ("Harga beli rata-rata", rp(milik["harga_rata"]))])

    st.subheader("Pergerakan harga")
    t = d.iloc[-500:]
    f = go.Figure()
    f.add_scatter(x=t.index, y=t.harga, name="Emas dunia per gram", line=dict(color=gy.HITAM, width=2.5), fill="tozeroy",
                  fillcolor="rgba(255,183,0,.55)", hovertemplate="%{y:,.0f}")
    f.add_scatter(x=t.index, y=t.rata, name="Rata-rata 200 hari", line=dict(color=gy.MERAH, width=2.5), hovertemplate="%{y:,.0f}")
    for nilai, nama, warna, simbol, pos in ((1, "BELI", gy.BIRU, "triangle-up", "top center"), (-1, "JUAL", gy.MERAH, "triangle-down", "bottom center")):
        x = t[t.sinyal == nilai]
        f.add_scatter(x=x.index, y=x.harga, mode="markers+text", text=[nama] * len(x), textposition=pos, showlegend=False, hoverinfo="skip",
                      marker=dict(symbol=simbol, size=15, color=warna, line=dict(color=gy.HITAM, width=1.5)), textfont=dict(size=12, color=gy.HITAM))
    tanda_saya(f, jr.EMAS, t.index[0], 1)
    gy.grafik(f, 380, legenda=True, side="right", range=[t.harga.min() * .9, t.harga.max() * 1.07])
    f.update_xaxes(tickformat="%m/%y", nticks=7)
    tampil(f, "g-emas")

    st.subheader("Rencana beli")
    uang = st.number_input("Uang yang mau dibelikan emas (Rp)", 10_000, None, 1_000_000, 100_000)
    gram = uang / beli
    tampil(gy.batang_mendatar(go, ["Uang Anda", "Kalau langsung<br>dijual"], [uang, gram * jual], [rp(uang), rp(gram * jual)],
                              [gy.HITAM, gy.KUNING], 44, .6), "g-rencana")
    st.markdown(f"Dapat sekitar **{angka(gram)} gram**. Anda baru impas saat harga **jual** Pegadaian mencapai {rp(beli / 100)} per 0,01 gram.")

    st.subheader("Semakin lama disimpan, semakin sering untung")
    lama, untung = ["1 bulan", "3 bulan", "6 bulan", "1 tahun", "2 tahun", "3 tahun"], [27, 48, 64, 76, 86, 92]
    f = go.Figure(go.Bar(x=lama, y=untung, marker_color=[gy.MERAH if u < 50 else gy.BIRU for u in untung], text=[f"{u}%" for u in untung],
                         textposition="outside", cliponaxis=False, hoverinfo="skip", textfont=dict(size=16)))
    gy.grafik(f, 280, visible=False, range=[0, 105])
    tampil(f, "g-lama")
    st.markdown("Persentase kejadian untung setelah dipotong selisih harga beli dan jual 3%, dari data bulanan April 2005 sampai November 2026.")
    f = gy.batang_mendatar(go, ["Beli lalu simpan", "Ikut sinyal<br>keluar-masuk"], [1211, 421], ["+1.211%", "+421%"], [gy.BIRU, gy.HITAM], 44, .4)
    st.markdown("**Hasil uji 2006 sampai November 2026**")
    tampil(f, "g-banding")
    st.warning("Emas di Pegadaian lebih cocok disimpan daripada sering dijual-beli. Pada uji yang sama, mencicil rutin tiap bulan juga "
               "lebih baik daripada menunggu harga turun. Hasil masa lalu tidak menjamin hasil berikutnya.")
    st.caption("Belum termasuk biaya pengelolaan rekening Pegadaian Rp30.000 per tahun. "
               "Harga dunia dihitung dari emas berjangka dan kurs dolar di Yahoo Finance.")


def tanda_saya(f, kode, awal, kali_harga=1, **k):
    """Titik transaksi milik pengguna pada grafik harga."""
    c = [x for x in ss["catatan"] if x["kode"] == kode and pd.Timestamp(x["tanggal"]) >= awal]
    for jenis, warna in (("beli", gy.BIRU), ("jual", gy.MERAH)):
        x = [i for i in c if i["jenis"] == jenis]
        if x:
            f.add_scatter(x=[pd.Timestamp(i["tanggal"]) for i in x], y=[i["harga"] * kali_harga for i in x], mode="markers", name=f"Saya {jenis}",
                          marker=dict(symbol="circle", size=15, color=warna, line=dict(color=gy.HITAM, width=3)), hovertemplate="%{y:,.0f}", **k)


# ------------------------------------------------------------------ kerangka halaman
sinkron()
if ss.get("pesan"):
    st.toast(ss.pop("pesan"))
with st.container(key="menu"):
    HALAMAN = ["Peluang", "Cek", "Portofolio", "Emas", "Uji"]
    hal = st.segmented_control("Halaman", HALAMAN, default="Peluang", label_visibility="collapsed") or "Peluang"
if hal == "Emas":
    halaman_emas()
    kaki()
    st.stop()

g = muat(ss.pop("ulang", False))
if not g["ind"]:
    st.error("Data harga belum bisa diambil. Yahoo Finance mungkin sedang membatasi permintaan. "
             "Tunggu sekitar 15 menit, lalu coba lagi.")
    if g["data"].get("pesan"):
        st.caption(f"Pesan teknis: {g['data']['pesan']}")
    if st.button("Coba lagi"):
        g["data"] = None
        st.rerun()
    st.stop()

A = ss["atur"]
modal, risiko, maks = A["modal"], A["risiko"] / 100, A["maks"] / 100
min_nilai, min_harga, bb, bj = A["min_nilai"] * 1e9, A["min_harga"], A["bb"] / 100, A["bj"] / 100
tabel, pasar = hasil_pindai(g["versi"], min_nilai, min_harga)
ihsg = g["data"]["ihsg"]
ihsg = ihsg if ihsg is not None and len(ihsg) > 200 else None


def simpan_atur(k, kunci):
    # hanya perubahan dari pengguna yang disimpan, bukan nilai awal kotak isian
    ss["atur"] = {**ss["atur"], k: type(AWAL[k])(ss[kunci])}


def isian(kol, label, k, lo, hi, langkah, bantu=None):
    kunci = f"a_{k}_{ss.get('versi_atur', 0)}"
    kol.number_input(label, lo, hi, A[k], langkah, key=kunci, help=bantu, on_change=simpan_atur, args=(k, kunci))


def pengaturan():
    with st.expander("Modal, risiko, dan biaya broker"):
        a, b, c = st.columns(3, vertical_alignment="bottom")
        isian(a, "Modal (Rp)", "modal", 100_000, None, 1_000_000)
        isian(b, "Risiko per transaksi (%)", "risiko", 0.1, 5.0, 0.1, "Kerugian maksimal yang Anda terima kalau harga kena batas jual.")
        isian(c, "Maksimal per saham (% modal)", "maks", 5, 100, 5)
        a, b = st.columns(2, vertical_alignment="bottom")
        isian(a, "Transaksi harian minimal (Rp miliar)", "min_nilai", 0.0, None, 1.0,
              "Turunkan untuk melihat saham yang lebih sepi. Saham sepi lebih sulit dijual.")
        isian(b, "Harga minimal (Rp)", "min_harga", 1, None, 10)
        a, b = st.columns(2, vertical_alignment="bottom")
        isian(a, "Biaya beli broker (%)", "bb", 0.0, 1.0, 0.01)
        isian(b, "Biaya jual broker (%)", "bj", 0.0, 1.0, 0.01)


def info_data():
    if g["tunda"] and dt.datetime.now() < g["tunda"]:
        st.warning("Data terbaru belum bisa diambil, jadi yang tampil masih data lama. Aplikasi mencoba lagi dalam 15 menit.")
    n = len(g["data"]["gagal"])
    if n > 0.1 * len(g["nama"]):
        st.warning(f"Baru {len(tabel)} dari {len(g['nama'])} saham yang terambil. Yahoo Finance mungkin membatasi permintaan. "
                   "Tunggu beberapa menit, lalu lanjutkan.")
        if st.button("Lanjutkan mengambil data"):
            ss["ulang"] = True
            st.rerun()
    elif n:
        st.caption(f"{n} saham tidak punya data di Yahoo Finance, misalnya karena sudah delisting.")


def posisi_saham(kode, p):
    return m.nilai_posisi(g["ind"][kode], p["harga_rata"], p["sejak"])


# ------------------------------------------------------------------ peluang
def lot_teks(harga, stop):
    lot = m.hitung_lot(harga, stop, modal, risiko, maks)
    if not lot:
        return 0, "Modal belum cukup untuk 1 lot dengan batas risiko ini."
    return lot, (f"Perlu {rp(lot * 100 * harga)}. Rugi sekitar {rp(lot * 100 * (harga - stop))} "
                 "kalau kena batas jual, belum termasuk biaya.")


def kartu(kode, nama, tanda, isi, ket, batas=None):
    warna = {"BELI": gy.BIRU, "JUAL": gy.MERAH, "HAMPIR": gy.KUNING}.get(tanda, gy.HITAM)
    gelap = warna == gy.HITAM
    harga = g["ind"][kode].close.iloc[-60:]
    strip = gy.siluet(harga, warna, [batas] * len(harga) if batas == batas and batas else None, isi=gy.KREM if gelap else gy.HITAM,
                      warna_garis=gy.MERAH if gelap else gy.KREM, lebar=400, tinggi=90, atas=.3)
    label = f' style="background:{gy.KREM};color:{gy.HITAM}"' if gelap else ""
    a = "".join(f"<div><span>{x}</span><b>{y}</b></div>" for x, y in isi)
    st.html(f'<div class="kartu"><div class="strip">{strip}<div class="tanda"{label}>{tanda}</div></div><div class="kode">{html.escape(kode)}</div>'
            f'<div class="nama">{html.escape(nama)}</div><div class="angka">{a}</div><p>{ket}</p></div>')


def kartu_sinyal(b):
    lot = None
    if b.ket == "Beli":
        lot, ket = lot_teks(b.tutup, b.stop)
        kartu(b.kode, b.nama, "BELI", [("Harga tutup", m.rb(b.tutup)), ("Batas jual", m.rb(m.fraksi(b.stop))), ("Jumlah", f"{m.rb(lot)} lot")],
              f"Menembus puncak 20 hari ({m.rb(b.puncak_lama)}) dengan volume {kali(b.kali_vol)} rata-rata. {ket}", b.stop)
    elif b.ket == "Hampir":
        kartu(b.kode, b.nama, "HAMPIR", [("Harga tutup", m.rb(b.tutup)), ("Target tembus", m.rb(b.puncak)),
                                         ("Kurang", persen(max(0, b.puncak / b.tutup - 1), False))],
              f"Belum sinyal beli. Tunggu harga tutup di atas {m.rb(b.puncak)} dengan volume minimal {m.rb(b.vol_butuh / 100)} lot.", b.puncak)
    elif b.ket == "Jual":
        kartu(b.kode, b.nama, "JUAL", [("Harga tutup", m.rb(b.tutup)), ("Beli di", m.rb(b.masuk)), ("Hasil", berwarna(b.tutup / b.masuk - 1))],
              "Harga tutup di bawah batas jual. Kalau Anda punya saham ini, jual di pembukaan berikutnya.")
    else:
        kartu(b.kode, b.nama, "TAHAN", [("Harga tutup", m.rb(b.tutup)), ("Batas jual", m.rb(m.fraksi(b.batas))),
                                        ("Sejak beli", berwarna(b.tutup / b.masuk - 1))],
              f"Sinyal beli muncul {int(b.hari)} hari bursa lalu di sekitar {m.rb(b.masuk)}. Sinyal lama, bukan untuk dibeli sekarang.", b.batas)
    tombol(b.kode, b.tutup, "sinyal", lot or None, beli=b.ket != "Jual")


def peluang():
    kp = kondisi_pasar(g["versi"])
    jumlah = tabel.ket.value_counts()
    if ihsg is not None:
        rata = ihsg.rolling(200).mean()
        naik = ihsg.iloc[-1] > rata.iloc[-1]
        s, r = ihsg.iloc[-250:], rata.iloc[-250:]
        atas = gy.siluet(s, gy.BIRU, r if r.notna().all() else None)
        judul, ket = f"IHSG {m.rb(ihsg.iloc[-1])}", f"{persen(ihsg.iloc[-1] / ihsg.iloc[-2] - 1)}, satu tahun terakhir"
        tren = "naik" if naik else "turun, lebih hati-hati"
    else:
        atas, judul, ket, tren = gy.siluet(kp.lebar, gy.BIRU), "Data IHSG tidak tersedia", "saham dalam tren naik, satu tahun", "-"
    st.html(gy.poster("peluang", judul, ket, atas, gy.pita(kp.nilai, gy.MERAH, gy.KREM), "nilai transaksi harian", gy.MERAH,
                      [("tren pasar", tren), ("data penutupan", tgl(pasar)), ("saham dipantau", m.rb(len(tabel))),
                       ("sinyal beli hari ini", int(jumlah.get("Beli", 0)))]))
    info_data()

    kena = [k for k, p in punya().items() if k in g["ind"] and posisi_saham(k, p)["jual_sejak"] is not None]
    if kena:
        st.html(f'<div class="peringatan">Sudah kena sinyal jual: {", ".join(map(html.escape, kena))}. Lihat halaman Portofolio.</div>')
    pengaturan()

    jenis = {"Beli": "Belum ada sinyal beli hari ini. Itu wajar, cek lagi besok setelah bursa tutup.",
             "Hampir": "Belum ada saham yang mendekati sinyal beli.", "Jual": "Tidak ada sinyal jual hari ini.",
             "Tahan": "Tidak ada posisi berjalan menurut aturan ini."}
    with st.container(key="sinyal"):
        pilih = st.segmented_control("Sinyal", list(jenis), default="Beli", label_visibility="collapsed",
                                     format_func=lambda k: f"{k} {jumlah.get(k, 0)}") or "Beli"
    d = tabel[tabel.ket == pilih].sort_values("nilai", ascending=False)
    if not len(d):
        st.info(jenis[pilih])
    else:
        if pilih == "Beli":
            st.markdown("Pasang order untuk pembukaan bursa berikutnya di broker mana pun. "
                        "Batalkan kalau harga buka sudah di bawah batas jual. Setelah terbeli, tekan **Saya sudah beli**.")
        with st.container(key="kartu"):
            for b in d.head(24).itertuples():
                with st.container(key=f"k-{b.kode}"):
                    kartu_sinyal(b)
        if len(d) > 24:
            st.caption(f"Menampilkan 24 saham paling ramai dari {len(d)}. Sisanya ada di tabel.")

    st.subheader("Pasar hari ini")
    aktif = tabel[tabel.ket != "Tidak aktif"]
    a, b = st.columns(2, gap="large")
    with a:
        x = aktif.ubah * 100
        st.markdown(f"**{int((x > 0).sum())} saham naik, {int((x == 0).sum())} tetap, {int((x < 0).sum())} turun**")
        batas = [-np.inf, -5, -3, -1, -1e-9, 1e-9, 1, 3, 5, np.inf]
        n = np.histogram(x, batas)[0]
        nama = ["< -5%", "-5", "-3", "-1", "0", "+1", "+3", "+5", "> 5%"]
        f = go.Figure(go.Bar(x=nama, y=n, marker_color=[gy.MERAH] * 4 + ["#b9ae98"] + [gy.BIRU] * 4, text=n, textposition="outside",
                             cliponaxis=False, hoverinfo="skip"))
        gy.grafik(f, 270, visible=False, range=[0, max(n) * 1.15])
        f.update_xaxes(type="category")
        tampil(f, "g-sebar")
    with b:
        st.markdown(f"**{kp.lebar.iloc[-1]:.0f}% saham di atas rata-rata 200 hari**")
        f = go.Figure(go.Scatter(x=kp.index, y=kp.lebar, fill="tozeroy", line=dict(color=gy.HITAM, width=2.5), fillcolor=gy.BIRU,
                                 hovertemplate="%{y:.0f}%<extra></extra>"))
        gy.grafik(f, 270, side="right", range=[0, max(60, kp.lebar.max() * 1.1)], ticksuffix="%")
        f.update_xaxes(tickformat="%m/%y", nticks=6)
        tampil(f, "g-lebar")
    likuid = aktif[aktif.likuid]
    a, b, c = st.columns(3, gap="large")
    for kol, judul, x, warna in ((a, "Paling naik", likuid.nlargest(7, "ubah"), gy.BIRU), (b, "Paling turun", likuid.nsmallest(7, "ubah"), gy.MERAH)):
        with kol:
            st.markdown(f"**{judul}**")
            if len(x):
                tampil(gy.batang_mendatar(go, list(x.kode), list(x.ubah.abs() * 100), [persen(i) for i in x.ubah], warna), f"g-{judul}")
    with c:
        x = aktif.nlargest(7, "nilai_hari")
        st.markdown("**Transaksi terbesar, Rp miliar**")
        tampil(gy.batang_mendatar(go, list(x.kode), list(x.nilai_hari / 1e9), [m.rb(i / 1e9) for i in x.nilai_hari], gy.HITAM), "g-ramai")

    with st.expander("Tabel semua saham"):
        t = tabel.sort_values("nilai", ascending=False)
        t = pd.DataFrame({"Kode": t.kode, "Nama": t.nama, "Sinyal": t.ket.replace({"Hampir": "Hampir beli"}),
                          "Tutup": t.tutup, "Ubah (%)": (t.ubah * 100).round(2),
                          "Jual jika di bawah": t.batas.round(0), "Transaksi harian (Rp miliar)": (t.nilai / 1e9).round(1)})
        st.dataframe(t, hide_index=True, width="stretch")
        st.download_button("Unduh tabel (CSV)", t.to_csv(index=False), f"radar-{pasar:%Y-%m-%d}.csv", "text/csv")
    with st.expander("Cara kerja sinyal"):
        st.markdown("""
**Beli** kalau semua ini terpenuhi pada penutupan bursa:

- harga di atas rata-rata 200 hari, dan rata-rata 50 hari di atas rata-rata 200 hari
- harga tutup menembus harga tertinggi 20 hari sebelumnya
- volume lebih dari 1,5x rata-rata 20 hari
- saham cukup ramai ditransaksikan

**Jual** kalau harga tutup di bawah batas jual, yaitu yang lebih tinggi antara stop awal (3x rata-rata gerak harian)
dan harga terendah 10 hari.

Data harian dari Yahoo Finance, diperbarui setelah pukul 16.30 WIB. Cocokkan harga di aplikasi broker sebelum memasang order.
""")


# ------------------------------------------------------------------ cek saham
def grafik_harga(r, kode):
    d = r.iloc[-130:]
    f = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.76, .24], vertical_spacing=.04)
    f.add_candlestick(x=d.index, open=d.open, high=d.high, low=d.low, close=d.close, name="Harga", showlegend=False,
                      increasing=dict(line=dict(color=gy.BIRU_GARIS, width=1.2), fillcolor=gy.BIRU),
                      decreasing=dict(line=dict(color=gy.MERAH, width=1.2), fillcolor=gy.MERAH), row=1, col=1)
    f.add_scatter(x=d.index, y=d.ma50, name="Rata-rata 50 hari", line=dict(color=gy.HITAM, width=2), hovertemplate="%{y:,.0f}", row=1, col=1)
    f.add_scatter(x=d.index, y=d.batas, name="Batas jual", line=dict(color=gy.MERAH, width=2.5, dash="dot", shape="hv"),
                  hovertemplate="%{y:,.0f}", connectgaps=False, row=1, col=1)
    for nilai, nama, warna, simbol, y, pos in ((1, "BELI", gy.BIRU, "triangle-up", d.low * .97, "bottom center"),
                                               (-1, "JUAL", gy.MERAH, "triangle-down", d.high * 1.03, "top center")):
        t = d.sinyal == nilai
        if t.any():
            f.add_scatter(x=d.index[t], y=y[t], mode="markers+text", text=[nama] * int(t.sum()), textposition=pos, hoverinfo="skip",
                          marker=dict(symbol=simbol, size=14, color=warna, line=dict(color=gy.HITAM, width=1.5)),
                          textfont=dict(color=gy.HITAM, size=12), showlegend=False, row=1, col=1)
    tanda_saya(f, kode, d.index[0], row=1, col=1)
    f.add_bar(x=d.index, y=d.volume / 100, marker_color=np.where(d.close >= d.open, gy.BIRU, gy.MERAH), name="Volume (lot)", showlegend=False,
              hovertemplate="%{y:,.0f} lot", row=2, col=1)
    gy.grafik(f, 500, legenda=True, side="right")
    f.update_yaxes(nticks=3, tickformat=".2s", row=2, col=1)
    f.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])], rangeslider_visible=False, tickformat="%d/%m", nticks=7)
    f.update_xaxes(showticklabels=False, row=1, col=1)
    tampil(f, f"g-{kode}")


def cek_saham():
    kode = sorted(g["ind"])
    awal = tabel.sort_values("nilai", ascending=False).kode.iloc[0]
    if "kode_baru" in ss:
        ss["cek_kode"] = ss.pop("kode_baru")
    k = st.selectbox("Cari kode atau nama saham", kode, index=kode.index(awal), key="cek_kode",
                     format_func=lambda x: f"{x} · {g['nama'].get(x, x)}")
    b = tabel[tabel.kode == k].iloc[0]
    r = m.jalankan(g["ind"][k], min_nilai, min_harga)
    t = r.iloc[-250:]
    tanda = {"Hampir": "HAMPIR BELI"}.get(b.ket, b.ket.upper())
    warna, warna_pita = (gy.MERAH, gy.BIRU) if b.ket == "Jual" else (gy.KUNING, gy.MERAH) if b.ket == "Hampir" else (gy.BIRU, gy.MERAH)
    lot, ket_lot = lot_teks(b.tutup, b.stop) if b.ket == "Beli" else (None, "")
    st.html(gy.poster(k, m.rb(b.tutup), f"{html.escape(b.nama)}, {persen(b.ubah)}, satu tahun terakhir",
                      gy.siluet(t.close, warna, t.ma200 if t.ma200.notna().all() else None), gy.pita(t.volume, warna_pita, gy.KREM),
                      "volume harian", warna_pita,
                      [("sinyal", tanda), ("batas jual", m.rb(m.fraksi(b.batas)) if b.batas == b.batas else "-"),
                       ("puncak 20 hari", m.rb(b.puncak)), ("transaksi terakhir", tgl(b.tgl))]))
    st.markdown({
        "Beli": f"Sinyal beli hari ini. Jumlah yang disarankan **{lot} lot**. {ket_lot}",
        "Hampir": f"Belum sinyal beli. Tunggu harga tutup di atas {m.rb(b.puncak)} dengan volume minimal {m.rb(b.vol_butuh / 100)} lot.",
        "Jual": "Harga tutup di bawah batas jual. Kalau Anda punya saham ini, jual di pembukaan berikutnya.",
        "Tahan": f"Sinyal beli sudah lewat {0 if b.hari != b.hari else int(b.hari)} hari bursa. Jangan mengejar sekarang.",
        "Tidak aktif": "Tidak ditransaksikan pada hari bursa terakhir. Bisa karena suspensi atau sangat sepi.",
    }.get(b.ket, "Belum memenuhi syarat beli."))
    tombol(k, b.tutup, "cek", lot)
    grafik_harga(r, k)

    kiri, kanan = st.columns(2, gap="large")
    with kiri:
        st.subheader("Syarat beli hari ini")
        st.html('<ul class="syarat">' + "".join(
            f'<li><b class="{"ya" if ok else "tidak"}">{"✓" if ok else "✕"}</b><div>{n}<small>{html.escape(x)}</small></div></li>'
            for n, ok, x in m.cek_syarat(r.iloc[-1], min_nilai, min_harga)) + "</ul>")
    with kanan:
        st.subheader("Posisi harga setahun")
        lo, hi = t.low.min(), t.high.max()
        p = (b.tutup - lo) / ((hi - lo) or 1) * 100
        st.html(f'<div class="rentang">Harga sekarang {persen(1 - b.tutup / hi, False)} di bawah titik tertinggi<div class="jalur"><div class="isi" style="width:{p:.1f}%"></div>'
                f'<div class="kini" style="left:{p:.1f}%"></div></div><div class="ujung"><span>Terendah {m.rb(lo)}</span><span>Tertinggi {m.rb(hi)}</span></div></div>')
        st.subheader("Dibanding IHSG" if ihsg is not None else "Perubahan harga")
        nama, saham, indeks = [], [], []
        for n, x in ((21, "1 bulan"), (63, "3 bulan"), (126, "6 bulan"), (250, "1 tahun")):
            if len(r) > n:
                nama.append(x)
                saham.append((r.close.iloc[-1] / r.close.iloc[-1 - n] - 1) * 100)
                if ihsg is not None:
                    dasar = ihsg.asof(r.index[-1 - n])
                    indeks.append((ihsg.iloc[-1] / dasar - 1) * 100 if dasar == dasar else None)
        if nama:
            f = go.Figure()
            for n, v, w in ((k, saham, gy.BIRU), ("IHSG", indeks, gy.HITAM)):
                if v:
                    f.add_bar(x=nama, y=v, name=n, marker_color=w, text=["" if i is None else f"{i:+.0f}%" for i in v], textposition="outside",
                              cliponaxis=False, hoverinfo="skip")
            semua = [i for i in saham + indeks if i is not None] + [0]
            ruang = (max(semua) - min(semua) or 1) * .16
            gy.grafik(f, 270, legenda=True, visible=False, range=[min(semua) - ruang, max(semua) + ruang])
            f.add_hline(y=0, line=dict(color=gy.HITAM, width=2))
            tampil(f, "g-kinerja")

    st.subheader("Hasil aturan di saham ini")
    x = pd.DataFrame(m.transaksi(r, k, bb, bj))
    if len(x):
        st.markdown(f"Sejak {tgl(r.index[0])}: **{len(x)} transaksi, {int((x.hasil > 0).sum())} untung**, rata-rata {persen(x.hasil.mean())} "
                    "per transaksi setelah biaya. Jumlahnya terlalu sedikit untuk jadi patokan.")
        v = list(x.hasil * 100)
        f = go.Figure(go.Bar(x=[tgl(i) for i in x.masuk], y=v, marker_color=[gy.BIRU if i > 0 else gy.MERAH for i in v], text=[f"{i:+.1f}%".replace(".", ",") for i in v],
                             textposition="outside", cliponaxis=False, hoverinfo="skip", width=.5 if len(v) > 2 else .2))
        ruang = (max(v + [0]) - min(v + [0]) or 1) * .18
        gy.grafik(f, 240, visible=False, range=[min(v + [0]) - ruang, max(v + [0]) + ruang])
        f.add_hline(y=0, line=dict(color=gy.HITAM, width=2))
        f.update_xaxes(type="category", linewidth=0)
        tampil(f, "g-hasil-saham")
    else:
        st.markdown("Belum pernah ada sinyal beli pada data yang tersedia.")

    with st.expander("Saham tidak ada di daftar?"):
        with st.form("tambah_kode", clear_on_submit=True, border=False):
            baru = st.text_input("Kode saham, misalnya saham yang baru IPO", max_chars=4).strip().upper()
            if st.form_submit_button("Tambahkan") and baru:
                if baru in g["ind"]:
                    st.info(f"{baru} sudah ada di daftar.")
                else:
                    try:
                        dapat = m.unduh([baru + ".JK"]).get(baru + ".JK")
                        dapat = m.rapikan(dapat, m.batas_final()) if dapat is not None else []
                    except Exception:
                        dapat = []
                    if len(dapat):
                        g["tambahan"][baru] = g["nama"][baru] = baru
                        g["data"]["saham"][baru], g["ind"][baru] = dapat, m.indikator(dapat)
                        g["versi"] += 1
                        ss["kode_baru"] = baru
                        st.rerun()
                    st.error(f"{baru} belum ada datanya di Yahoo Finance.")


# ------------------------------------------------------------------ portofolio
def harga_pakai(kode):
    """Deret harga jual untuk kode yang ada di catatan."""
    if kode in g["ind"]:
        return g["ind"][kode].close
    if kode == jr.EMAS:
        try:
            return harga_emas() * m.PREMI_JUAL
        except Exception:
            return None
    return None


def sebut(kode):
    return "Emas" if kode == jr.EMAS else kode


def portofolio():
    catatan = ss["catatan"]
    pos, jual = jr.hitung(catatan)
    harga = {k: s for k in {c["kode"] for c in catatan} if (s := harga_pakai(k)) is not None}
    rw = jr.riwayat(catatan, harga)
    kini = {k: p["jumlah"] * (harga[k].iloc[-1] if k in harga else p["harga_rata"]) for k, p in pos.items()}
    nilai, modal_kini = sum(kini.values()), sum(p["modal"] for p in pos.values())
    selesai = sum(j["untung"] for j in jual)
    berjalan = nilai - modal_kini
    if len(rw) > 1:
        atas = gy.siluet(rw.nilai, gy.MERAH, rw.modal)
        ket = "nilai yang Anda pegang. Garis putus-putus: modal"
    else:
        atas, ket = gy.siluet([0, 0], gy.MERAH, atas=.8), "nilai yang Anda pegang" if catatan else "belum ada catatan"
    st.html(gy.poster("portofolio", rp(nilai), ket, atas,
                      gy.pita(rw.untung.diff().fillna(rw.untung) if len(rw) > 1 else [], gy.BIRU, gy.HITAM), "untung rugi harian", gy.BIRU,
                      [("untung/rugi berjalan", rp(berjalan)), ("sudah direalisasi", rp(selesai)), ("jumlah posisi", len(pos)),
                       ("data penutupan", tgl(pasar))]))
    with st.container(horizontal=True, gap="small"):
        st.button("Catat pembelian", key="beli-manual", on_click=buka, args=("beli",))
        if st.button("Catat beli emas", key="emas-manual"):
            try:
                buka("beli", jr.EMAS, harga_emas().iloc[-1] * m.PREMI_BELI)
            except Exception:
                buka("beli", jr.EMAS)
    if not catatan:
        st.info("Setelah membeli saham atau emas, tekan **Saya sudah beli** di kartunya atau **Catat pembelian** di atas. "
                "Grafik untung-rugi Anda akan muncul di sini.")
    else:
        if pos:
            st.subheader("Yang sedang saya pegang")
            with st.container(key="kartu_saya"):
                for k, p in sorted(pos.items(), key=lambda x: -kini[x[0]]):
                    with st.container(key=f"p-{k}"):
                        kartu_posisi(k, p, kini[k], harga)
        if len(rw) > 1:
            st.subheader("Untung dan rugi dari waktu ke waktu")
            f = go.Figure()
            f.add_scatter(x=rw.index, y=rw.untung.clip(lower=0), fill="tozeroy", fillcolor=gy.BIRU, line=dict(width=0), hoverinfo="skip")
            f.add_scatter(x=rw.index, y=rw.untung.clip(upper=0), fill="tozeroy", fillcolor=gy.MERAH, line=dict(width=0), hoverinfo="skip")
            f.add_scatter(x=rw.index, y=rw.untung, line=dict(color=gy.HITAM, width=2.5), hovertemplate="Rp %{y:,.0f}<extra></extra>",
                          mode="lines" if len(rw) > 3 else "lines+markers")
            for c in catatan:
                h = pd.Timestamp(c["tanggal"])
                f.add_scatter(x=[h], y=[rw.untung.get(h, 0)], mode="markers", hovertemplate=f"{c['jenis']} {sebut(c['kode'])}<extra></extra>",
                              marker=dict(size=14, symbol="triangle-up" if c["jenis"] == "beli" else "triangle-down",
                                          color=gy.BIRU if c["jenis"] == "beli" else gy.MERAH, line=dict(color=gy.HITAM, width=2)))
            f.add_hline(y=0, line=dict(color=gy.HITAM, width=1.5))
            gy.grafik(f, 340, side="right")
            f.update_xaxes(tickformat="%d/%m/%y", nticks=6)
            tampil(f, "g-untung")
            st.caption("Segitiga ke atas: saya beli. Segitiga ke bawah: saya jual. Sudah termasuk biaya broker saat transaksi.")
        a, b = st.columns(2, gap="large")
        if pos:
            with a:
                st.subheader("Pembagian dana")
                u = sorted(kini, key=kini.get, reverse=True)
                tampil(gy.batang_mendatar(go, [sebut(k) for k in u], [kini[k] for k in u], [persen(kini[k] / nilai, False) for k in u], gy.HITAM, 38), "g-bagi")
            with b:
                st.subheader("Untung/rugi per posisi")
                u = sorted(pos, key=lambda k: kini[k] - pos[k]["modal"], reverse=True)
                v = [kini[k] - pos[k]["modal"] for k in u]
                tampil(gy.batang_mendatar(go, [sebut(k) for k in u], v, [persen(kini[k] / pos[k]["modal"] - 1) for k in u],
                                          [gy.BIRU if i >= 0 else gy.MERAH for i in v], 38), "g-per-posisi")
        if jual:
            st.subheader("Penjualan yang sudah selesai")
            menang = sum(j["untung"] > 0 for j in jual)
            petak([("Hasil bersih", rp(selesai)), ("Penjualan untung", f"{menang} dari {len(jual)}"),
                   ("Rata-rata hasil", persen(float(np.mean([j["hasil"] for j in jual]))))])
            v = [j["untung"] for j in jual]
            f = go.Figure(go.Bar(x=[f"{sebut(j['kode'])}<br>{tgl(pd.Timestamp(j['tanggal']))}" + "\u200b" * i for i, j in enumerate(jual)], y=v,
                                 marker_color=[gy.BIRU if i >= 0 else gy.MERAH for i in v], text=[persen(j["hasil"]) for j in jual],
                                 textposition="outside", cliponaxis=False, hoverinfo="skip", width=.5 if len(v) > 2 else .2))
            ruang = (max(v + [0]) - min(v + [0]) or 1) * .18
            gy.grafik(f, 270, visible=False, range=[min(v + [0]) - ruang, max(v + [0]) + ruang])
            f.add_hline(y=0, line=dict(color=gy.HITAM, width=2))
            f.update_xaxes(type="category", linewidth=0)
            tampil(f, "g-selesai")
        riwayat_catatan(catatan)
    cadangan()


def kartu_posisi(k, p, nilai, harga):
    satuan = f"{angka(p['jumlah'])} gram" if k == jr.EMAS else f"{m.rb(p['jumlah'] / 100)} lot"
    hasil = nilai / p["modal"] - 1
    ket = f"{satuan} di {rp(p['harga_rata'])}, sejak {tgl(pd.Timestamp(p['sejak']))}. "
    tanda, batas, kini = "TAHAN", None, harga[k].iloc[-1] if k in harga else p["harga_rata"]
    if k in g["ind"]:
        x = posisi_saham(k, p)
        batas = x["batas"]
        if x["jual_sejak"] is not None:
            tanda, ket = "JUAL", ket + (f"Sinyal jual muncul {tgl(x['jual_sejak'])}. "
                                         + ("Jual di pembukaan berikutnya." if x["jual_sejak"] == pasar else "Menurut aturan, seharusnya sudah dijual."))
        else:
            ket += f"Jual kalau harga tutup di bawah {m.rb(m.fraksi(batas))}."
    elif k == jr.EMAS:
        ket += "Nilai dihitung dari perkiraan harga jual Pegadaian."
    s = harga[k].iloc[-60:] if k in harga else pd.Series([1, 1])
    warna = gy.MERAH if tanda == "JUAL" else gy.KUNING if k == jr.EMAS else gy.BIRU if hasil >= 0 else gy.HITAM
    gelap = warna == gy.HITAM
    strip = gy.siluet(s, warna, [p["harga_rata"]] * len(s), isi=gy.KREM if gelap else gy.HITAM, warna_garis=gy.MERAH if gelap else gy.KREM,
                      lebar=400, tinggi=90, atas=.3)
    label = f' style="background:{gy.KREM};color:{gy.HITAM}"' if gelap else ""
    st.html(f'<div class="kartu"><div class="strip">{strip}<div class="tanda"{label}>{tanda}</div></div><div class="kode">{sebut(k)}</div>'
            f'<div class="nama">{html.escape("Tabungan Emas Pegadaian" if k == jr.EMAS else g["nama"].get(k, k))}</div><div class="angka">'
            f'<div><span>{"Harga jual" if k == jr.EMAS else "Harga tutup"}</span><b>{m.rb(kini)}</b></div><div><span>Batas jual</span><b>{m.rb(m.fraksi(batas)) if batas else "-"}</b></div>'
            f'<div><span>Untung/rugi</span><b>{berwarna(hasil)}</b></div></div><p>{ket}</p><p>{"Untung" if nilai >= p["modal"] else "Rugi"} {rp(abs(nilai - p["modal"]))}. Garis putus-putus: harga beli Anda.</p></div>')
    tombol(k, kini, "saya", beli=False)


def riwayat_catatan(catatan):
    with st.expander(f"Riwayat transaksi ({len(catatan)})"):
        u = jr.urut(catatan)[::-1]
        st.dataframe(pd.DataFrame([{
            "Tanggal": c["tanggal"], "Jenis": c["jenis"].capitalize(), "Nama": sebut(c["kode"]), "Harga": c["harga"],
            "Jumlah": f"{angka(c['jumlah'])} gram" if c["kode"] == jr.EMAS else f"{m.rb(c['jumlah'] / 100)} lot",
            "Total (Rp)": round(c["harga"] * c["jumlah"]), "Biaya (Rp)": round(c["biaya"])} for c in u]), hide_index=True, width="stretch")
        nomor = {c["id"]: f"{c['tanggal']}, {c['jenis']} {sebut(c['kode'])} di {m.rb(c['harga'])}" for c in u}
        hapus = st.selectbox("Hapus transaksi yang salah catat", list(nomor), index=None, placeholder="Pilih transaksi", format_func=nomor.get)
        if hapus is not None and st.button("Hapus transaksi"):
            sisa = [c for c in catatan if c["id"] != hapus]
            if jr.periksa(sisa):
                st.error("Pembelian ini tidak bisa dihapus karena sudah ada penjualannya. Hapus penjualannya dulu.")
            else:
                ss["catatan"], ss["pesan"] = sisa, "Transaksi dihapus."
                st.rerun()


def cadangan():
    with st.expander("Cadangan catatan"):
        st.markdown("Catatan tersimpan di browser perangkat ini saja. Unduh cadangan kalau mau pindah perangkat atau menghapus data browser.")
        st.download_button("Unduh cadangan", isi_simpanan(), "catatan-radar.json", "application/json")
        f = st.file_uploader("Buka cadangan. Catatan di perangkat ini akan diganti.", type="json")
        if f and ss.get("file_cadangan") != f.file_id:
            ss["file_cadangan"] = f.file_id
            try:
                ss["catatan"] = jr.dari_teks(json.dumps(json.load(f)["catatan"]))
                ss["pesan"] = "Cadangan dibuka."
                st.rerun()
            except (ValueError, KeyError, TypeError):
                st.error("File tidak bisa dibaca. Pakai file yang diunduh dari halaman ini.")


# ------------------------------------------------------------------ uji aturan
def uji():
    trx, nilai = hasil_uji(g["versi"], min_nilai, min_harga, risiko, maks, bb, bj)
    if nilai is None:
        st.info("Belum ada transaksi untuk diuji dengan pengaturan ini.")
        return
    s = trx[trx.selesai]
    turun = (nilai / nilai.cummax() - 1) * 100
    banding = None
    if ihsg is not None:
        x = ihsg.reindex(nilai.index).ffill().bfill()
        if x.notna().all():
            banding = x / x.iloc[0] * 100
    hasil, hasil_ihsg = nilai.iloc[-1] / 100 - 1, banding.iloc[-1] / 100 - 1 if banding is not None else None
    st.html(gy.poster("uji", persen(hasil), f"hasil aturan ini sejak {tgl(nilai.index[0])}. Garis putus-putus: IHSG",
                      gy.siluet(nilai, gy.BIRU, banding), gy.pita(s.sort_values("masuk").hasil.clip(-.5, .5), gy.KUNING, gy.HITAM),
                      "hasil tiap transaksi", gy.KUNING,
                      [("hasil IHSG", persen(hasil_ihsg) if hasil_ihsg is not None else "-"), ("penurunan terdalam", persen(turun.min() / 100)),
                       ("transaksi selesai", len(s)), ("transaksi untung", persen((s.hasil > 0).mean(), False))]))
    st.markdown("Simulasi kalau aturan ini diikuti persis, maksimal 8 saham sekaligus, setelah biaya broker dan selisih harga.")
    st.subheader("Nilai portofolio, awal = 100")
    f = go.Figure()
    f.add_scatter(x=nilai.index, y=nilai, name="Aturan ini", line=dict(color=gy.BIRU_GARIS, width=3), hovertemplate="%{y:.1f}")
    if banding is not None:
        f.add_scatter(x=banding.index, y=banding, name="IHSG", line=dict(color=gy.HITAM, width=2.5), hovertemplate="%{y:.1f}")
    gy.grafik(f, 340, legenda=True, side="right")
    f.update_xaxes(tickformat="%m/%y", nticks=7)
    tampil(f, "g-uji")
    st.subheader("Seberapa dalam pernah turun")
    f = go.Figure(go.Scatter(x=turun.index, y=turun, fill="tozeroy", fillcolor=gy.MERAH, line=dict(color=gy.HITAM, width=2), hovertemplate="%{y:.1f}%<extra></extra>"))
    gy.grafik(f, 220, side="right", ticksuffix="%")
    f.update_xaxes(tickformat="%m/%y", nticks=7)
    tampil(f, "g-turun")
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("Rata-rata per transaksi, tiap tahun")
        th = s.groupby(s.masuk.dt.year).hasil.agg(["mean", "size"])
        v = list(th["mean"] * 100)
        f = go.Figure(go.Bar(x=[f"{i}<br>{n} transaksi" for i, n in zip(th.index, th["size"])], y=v, marker_color=[gy.BIRU if i > 0 else gy.MERAH for i in v],
                             text=[f"{i:+.1f}%".replace(".", ",") for i in v], textposition="outside", cliponaxis=False, hoverinfo="skip"))
        ruang = (max(v + [0]) - min(v + [0]) or 1) * .18
        gy.grafik(f, 280, visible=False, range=[min(v + [0]) - ruang, max(v + [0]) + ruang])
        f.add_hline(y=0, line=dict(color=gy.HITAM, width=2))
        f.update_xaxes(type="category", linewidth=0)
        tampil(f, "g-tahun")
    with b:
        st.subheader("Sebaran hasil transaksi")
        batas = [-np.inf, -.2, -.1, -.05, 0, .05, .1, .2, .5, np.inf]
        n = np.histogram(s.hasil, batas)[0]
        nama = ["< -20%", "-20", "-10", "-5", "+5", "+10", "+20", "+50", "> 50%"]
        f = go.Figure(go.Bar(x=nama, y=n, marker_color=[gy.MERAH] * 4 + [gy.BIRU] * 5, text=n, textposition="outside", cliponaxis=False, hoverinfo="skip"))
        gy.grafik(f, 280, visible=False, range=[0, max(n) * 1.15])
        f.update_xaxes(type="category")
        tampil(f, "g-sebaran")
    st.markdown(f"Rata-rata saat untung {persen(s.hasil[s.hasil > 0].mean())}, saat rugi {persen(s.hasil[s.hasil <= 0].mean())}.")
    st.warning("Hasil masa lalu tidak menjamin hasil berikutnya. Uji terpisah pada data pertengahan 2020 sampai "
               "Februari 2025 menunjukkan aturan ini tidak konsisten mengalahkan pasar, dan rugi pada 2023 sampai awal 2025. "
               "Coba dulu tanpa uang asli.")


{"Peluang": peluang, "Cek": cek_saham, "Portofolio": portofolio, "Uji": uji}[hal]()
kaki()
