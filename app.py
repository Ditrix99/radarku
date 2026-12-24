"""Radar Saham BEI - jalankan dengan: streamlit run app.py"""
import datetime as dt
import html
import threading

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import mesin as m

st.set_page_config(page_title="Radar Saham BEI", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")

GELAP = getattr(st.context.theme, "type", "light") == "dark"
W = dict(
    latar="#191919" if GELAP else "#ffffff", teks="#efefef" if GELAP else "#191919",
    redup="#a8a8a8" if GELAP else "#5f5f5f", garis="#383838" if GELAP else "#dedede",
    beli="#0aac23", jual="#dc3c3d", biru="#338ced" if GELAP else "#257de0", abu="#8a8a8a",
    beli_teks="#43c957" if GELAP else "#006c10", jual_teks="#f0797a" if GELAP else "#b32829",
)
st.markdown(f"""<style>
.block-container {{max-width:1120px; padding-top:3.2rem}}
.kartu-grid {{display:grid; grid-template-columns:repeat(auto-fill,minmax(min(100%,320px),1fr)); gap:14px; margin:6px 0 18px}}
.kartu {{border:1px solid {W['garis']}; border-radius:10px; padding:14px 16px; color:{W['teks']}; line-height:1.4}}
.atas {{display:flex; justify-content:space-between; align-items:flex-start; gap:10px}}
.kode {{font-size:1.45rem; font-weight:700; letter-spacing:.01em; line-height:1.15}}
.nama {{font-size:.86rem; color:{W['redup']}}}
.tanda {{font-size:.86rem; font-weight:700; border-radius:6px; padding:3px 10px; white-space:nowrap; border:1.5px solid currentColor}}
.t-beli {{background:#087a1a; border-color:#087a1a; color:#fff}}
.t-jual {{background:#b32829; border-color:#b32829; color:#fff}}
.t-lain {{color:{W['redup']}}}
.angka {{display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin:12px 0 8px}}
.petak {{display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px; margin:4px 0 20px; color:{W['teks']}}}
.petak span {{display:block; font-size:.86rem; color:{W['redup']}}}
.petak b {{font-size:1.7rem; font-weight:600; line-height:1.2}}
h1 {{font-size:clamp(1.8rem,6vw,2.5rem) !important; padding:0 0 .6rem !important}}
button[data-variant="segmented_control"][data-selected="true"], [data-testid="stBaseButton-segmented_controlActive"] {{color:{W['biru']} !important; border-color:{W['biru']} !important; background:{W['biru']}1f !important}}
[data-testid="stBaseButton-primaryFormSubmit"] {{background:#1b64be !important; border-color:#1b64be !important}}
.angka div > span {{display:block; font-size:.78rem; color:{W['redup']}}}
.angka div b {{font-size:1.08rem; font-variant-numeric:tabular-nums}}
.ket {{font-size:.9rem; margin:0}}
.naik {{color:{W['beli_teks']}}} .turun {{color:{W['jual_teks']}}}
.syarat {{list-style:none; margin:4px 0 12px; padding:0}}
.syarat li {{padding:8px 0; border-bottom:1px solid {W['garis']}; display:flex; gap:10px; margin:0}}
.syarat small {{display:block; color:{W['redup']}; font-size:.86rem}}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ bantuan
def rp(x):
    return ("-" if x < 0 else "") + "Rp\u00a0" + m.rb(abs(x))


def persen(x, tanda=True):
    return f"{x * 100:{'+' if tanda else ''}.1f}%".replace(".", ",")


def kali(x):
    return f"{x:.1f}x".replace(".", ",")


def tgl(x):
    bulan = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()
    return f"{x.day} {bulan[x.month - 1]} {x.year}"


def kartu(kode, nama, tanda, kelas, angka, ket):
    isi = "".join(f"<div><span>{a}</span><b>{b}</b></div>" for a, b in angka)
    return (f'<div class="kartu"><div class="atas"><div><div class="kode">{html.escape(kode)}</div>'
            f'<div class="nama">{html.escape(nama)}</div></div><div class="tanda {kelas}">{tanda}</div></div>'
            f'<div class="angka">{isi}</div><p class="ket">{ket}</p></div>')


def grid(daftar):
    st.markdown(f'<div class="kartu-grid">{"".join(daftar)}</div>', unsafe_allow_html=True)


def berwarna(x):
    kelas = "naik" if x >= 0.0005 else "turun" if x <= -0.0005 else ""
    return f'<span class="{kelas}">{persen(x)}</span>'


# ------------------------------------------------------------------ data
@st.cache_resource
def gudang():
    return {"kunci": threading.Lock(), "data": None, "nama": None, "ind": None, "versi": 0, "tunda": None}


def muat(ulang_gagal=False):
    g = gudang()
    with g["kunci"]:
        segar = g["data"] is not None and g["data"]["akhir"] == m.batas_final()
        sekarang = dt.datetime.now()
        if segar and not ulang_gagal:
            return g
        if g["ind"] and g["tunda"] and sekarang < g["tunda"]:
            return g                          # sumber data baru saja menolak, pakai data lama dulu
        nama = m.daftar_saham()
        data = None if ulang_gagal else m.baca_cache()
        if data is None:
            wadah = st.empty()
            with wadah.status("Mengambil data harga semua saham BEI. Pertama kali butuh beberapa menit.", expanded=True):
                bilah = st.progress(0.0, "Memeriksa daftar saham")
                try:
                    nama = {**m.saham_baru(), **nama}
                except Exception:
                    pass
                data = m.ambil(sorted(nama), g["data"] if ulang_gagal and segar else None,
                               lambda a, b: bilah.progress(a / b, f"{a} dari {b} saham"))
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


@st.cache_data(show_spinner="Menguji aturan pada data historis", max_entries=4)
def hasil_uji(versi, min_nilai, min_harga, risiko, maks, bb, bj):
    ind = gudang()["ind"]
    trx = m.semua_transaksi(ind, min_nilai, min_harga, bb, bj)
    return (trx, m.simulasi(trx, ind, risiko, maks, bb, bj)) if len(trx) else (trx, None)


st.title("Radar Saham BEI")
ulang = st.session_state.pop("ulang", False)
g = muat(ulang)
if not g["ind"]:
    st.error("Data harga belum bisa diambil. Yahoo Finance mungkin sedang membatasi permintaan. "
             "Tunggu sekitar 15 menit, lalu coba lagi.")
    if g["data"].get("pesan"):
        st.caption(f"Pesan teknis: {g['data']['pesan']}")
    if st.button("Coba lagi"):
        g["data"] = None
        st.rerun()
    st.stop()

with st.expander("Modal, risiko, dan biaya broker"):
    a, b, c = st.columns(3)
    modal = a.number_input("Modal (Rp)", 100_000, None, 10_000_000, 1_000_000, format="%d")
    risiko = b.number_input("Risiko per transaksi (%)", 0.1, 5.0, 1.0, 0.1,
                            help="Kerugian maksimal yang Anda terima kalau harga kena batas jual.") / 100
    maks = c.number_input("Maksimal per saham (% modal)", 5, 100, 20, 5) / 100
    a, b, c, d = st.columns(4)
    min_nilai = a.number_input("Transaksi harian minimal (Rp miliar)", 0.0, None, 10.0, 1.0,
                               help="Turunkan untuk melihat saham yang lebih sepi. Saham sepi lebih sulit dijual.") * 1e9
    min_harga = b.number_input("Harga minimal (Rp)", 1, None, 100, 10)
    bb = c.number_input("Biaya beli broker (%)", 0.0, 1.0, 0.15, 0.01) / 100
    bj = d.number_input("Biaya jual broker (%)", 0.0, 1.0, 0.25, 0.01) / 100

tabel, pasar = hasil_pindai(g["versi"], min_nilai, min_harga)
ihsg = g["data"]["ihsg"]

# Kondisi pasar
kiri, kanan = st.columns([3, 2])
with kiri:
    if ihsg is not None and len(ihsg) > 200:
        rata = ihsg.rolling(200).mean().iloc[-1]
        kuat = ihsg.iloc[-1] > rata
        st.markdown(f"**IHSG {m.rb(ihsg.iloc[-1])}** ({persen(ihsg.iloc[-1] / ihsg.iloc[-2] - 1)}), "
                    f"{'di atas' if kuat else 'di bawah'} rata-rata 200 hari ({m.rb(rata)}). "
                    + ("Tren pasar naik." if kuat else "**Tren pasar turun, lebih hati-hati membeli.**"))
    else:
        st.markdown("Data IHSG tidak tersedia saat ini.")
with kanan:
    st.markdown(f"Data penutupan **{tgl(pasar)}**, {len(tabel)} saham.")
if g["tunda"] and dt.datetime.now() < g["tunda"]:
    st.warning("Data terbaru belum bisa diambil, jadi yang tampil masih data lama. Aplikasi mencoba lagi dalam 15 menit.")
n_gagal = len(g["data"]["gagal"])
if n_gagal > 0.1 * len(g["nama"]):
    st.warning(f"Baru {len(tabel)} dari {len(g['nama'])} saham yang terambil. Yahoo Finance mungkin membatasi permintaan. "
               "Tunggu beberapa menit, lalu lanjutkan.")
    if st.button("Lanjutkan mengambil data"):
        st.session_state["ulang"] = True
        st.rerun()
elif n_gagal:
    st.caption(f"{n_gagal} saham tidak punya data di Yahoo Finance, misalnya karena sudah delisting.")

HALAMAN = ["Peluang", "Cek", "Posisi", "Hasil uji"]
hal = st.segmented_control("Halaman", HALAMAN, default="Peluang", label_visibility="collapsed") or "Peluang"


# ------------------------------------------------------------------ halaman
def lot_teks(harga, stop):
    lot = m.hitung_lot(harga, stop, modal, risiko, maks)
    if not lot:
        return "0 lot", "Modal belum cukup untuk 1 lot dengan batas risiko ini."
    return (f"{m.rb(lot)} lot", f"Perlu {rp(lot * 100 * harga)}. "
            f"Rugi sekitar {rp(lot * 100 * (harga - stop))} kalau kena batas jual, belum termasuk biaya.")


def kartu_beli(b):
    lot, ket = lot_teks(b.tutup, b.stop)
    return kartu(b.kode, b.nama, "BELI", "t-beli",
                 [("Harga tutup", m.rb(b.tutup)), ("Batas jual", m.rb(m.fraksi(b.stop))), ("Jumlah", lot)],
                 f"Menembus puncak 20 hari ({m.rb(b.puncak_lama)}) dengan volume "
                 f"{kali(b.kali_vol)} rata-rata. {ket}")


def kartu_hampir(b):
    return kartu(b.kode, b.nama, "HAMPIR", "t-lain",
                 [("Harga tutup", m.rb(b.tutup)), ("Target tembus", m.rb(b.puncak)),
                  ("Kurang", persen(max(0, b.puncak / b.tutup - 1), False))],
                 f"Belum sinyal beli. Tunggu harga tutup di atas {m.rb(b.puncak)} "
                 f"dengan volume minimal {m.rb(b.vol_butuh / 100)} lot.")


def kartu_jual(b):
    return kartu(b.kode, b.nama, "JUAL", "t-jual",
                 [("Harga tutup", m.rb(b.tutup)), ("Beli di", m.rb(b.masuk)), ("Hasil", berwarna(b.tutup / b.masuk - 1))],
                 "Harga tutup di bawah batas jual. Kalau Anda punya saham ini karena sinyal beli sebelumnya, "
                 "jual di pembukaan berikutnya.")


def kartu_tahan(b):
    return kartu(b.kode, b.nama, "TAHAN", "t-lain",
                 [("Harga tutup", m.rb(b.tutup)), ("Batas jual", m.rb(m.fraksi(b.batas))),
                  ("Sejak beli", berwarna(b.tutup / b.masuk - 1))],
                 f"Sinyal beli muncul {int(b.hari)} hari bursa lalu di sekitar {m.rb(b.masuk)}. "
                 "Sinyal lama, bukan untuk dibeli sekarang. "
                 f"Jual kalau harga tutup di bawah {m.rb(m.fraksi(b.batas))}.")


def peluang():
    jenis = {
        "Beli": ("Beli", kartu_beli, "Belum ada sinyal beli hari ini. Itu wajar, cek lagi besok setelah bursa tutup."),
        "Hampir": ("Hampir", kartu_hampir, "Belum ada saham yang mendekati sinyal beli."),
        "Jual": ("Jual", kartu_jual, "Tidak ada sinyal jual hari ini."),
        "Tahan": ("Tahan", kartu_tahan, "Tidak ada posisi berjalan menurut aturan ini."),
    }
    jumlah = tabel.ket.value_counts()
    pilih = st.segmented_control("Sinyal", list(jenis), default="Beli", label_visibility="collapsed",
                                 format_func=lambda k: f"{jenis[k][0]} ({jumlah.get(k, 0)})") or "Beli"
    _, buat, kosong = jenis[pilih]
    d = tabel[tabel.ket == pilih].sort_values("nilai", ascending=False)
    if not len(d):
        st.info(kosong)
    else:
        if pilih == "Beli":
            st.markdown("Pasang order untuk pembukaan bursa berikutnya di broker mana pun. "
                        "Batalkan kalau harga buka sudah di bawah batas jual.")
        grid([buat(b) for b in d.head(60).itertuples()])
        if len(d) > 60:
            st.caption(f"Menampilkan 60 saham paling ramai dari {len(d)}. Sisanya ada di tabel.")
    with st.expander("Tabel semua saham"):
        t = tabel.sort_values("nilai", ascending=False)
        t = pd.DataFrame({"Kode": t.kode, "Nama": t.nama, "Sinyal": t.ket.replace({"Hampir": "Hampir beli"}),
                          "Tutup": t.tutup, "Ubah (%)": (t.ubah * 100).round(2),
                          "Jual jika di bawah": t.batas.round(0), "Transaksi harian (Rp miliar)": (t.nilai / 1e9).round(1)})
        st.dataframe(t, hide_index=True, width="stretch")
        st.download_button("Unduh tabel (CSV)", t.to_csv(index=False), f"radar-{pasar:%Y-%m-%d}.csv", "text/csv")


def grafik(r, kode):
    d = r.iloc[-130:]
    f = go.Figure()
    f.add_candlestick(x=d.index, open=d.open, high=d.high, low=d.low, close=d.close, name="Harga",
                      increasing=dict(line=dict(color=W["beli"], width=1), fillcolor=W["beli"]),
                      decreasing=dict(line=dict(color=W["jual"], width=1), fillcolor=W["jual"]), showlegend=False)
    f.add_scatter(x=d.index, y=d.ma50, name="Rata-rata 50 hari", line=dict(color=W["biru"], width=2),
                  hovertemplate="%{y:,.0f}")
    f.add_scatter(x=d.index, y=d.batas, name="Batas jual", line=dict(color=W["abu"], width=2, dash="dot", shape="hv"),
                  hovertemplate="%{y:,.0f}", connectgaps=False)
    for nilai, nama, warna, simbol, y, pos in ((1, "Beli", W["beli_teks"], "triangle-up", d.low * .97, "bottom center"),
                                               (-1, "Jual", W["jual_teks"], "triangle-down", d.high * 1.03, "top center")):
        t = d.sinyal == nilai
        if t.any():
            f.add_scatter(x=d.index[t], y=y[t], mode="markers+text", name=nama, text=[nama.upper()] * int(t.sum()),
                          textposition=pos, marker=dict(symbol=simbol, size=12, color=warna),
                          textfont=dict(color=W["teks"], size=12), hoverinfo="skip", showlegend=False)
    gaya(f, 420)
    f.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])], rangeslider_visible=False)
    st.plotly_chart(f, width="stretch", config=dict(displayModeBar=False, scrollZoom=False), theme=None, key=f"g-{kode}")


def gaya(f, tinggi):
    f.update_layout(height=tinggi, margin=dict(l=0, r=0, t=36, b=0), paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)", font=dict(color=W["redup"], size=13), separators=",.",
                    hovermode="x unified", dragmode=False, legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
                    hoverlabel=dict(bgcolor=W["latar"], font=dict(color=W["teks"])))
    f.update_xaxes(showgrid=False, linecolor=W["garis"], fixedrange=True, tickformat="%d/%m/%y", nticks=5, automargin=True, showticklabels=True)
    f.update_yaxes(gridcolor=W["garis"], zeroline=False, side="right", fixedrange=True, tickformat=",.0f", automargin=True,
                   showticklabels=True)


def cek_saham():
    kode = sorted(g["ind"])
    awal = tabel.sort_values("nilai", ascending=False).kode.iloc[0]
    k = st.selectbox("Cari kode atau nama saham", kode, index=kode.index(awal), key="cek_kode",
                     format_func=lambda x: f"{x} · {g['nama'].get(x, x)}")
    b = tabel[tabel.kode == k].iloc[0]
    r = m.jalankan(g["ind"][k], min_nilai, min_harga)
    if b.ket == "Tidak aktif":
        grid([kartu(k, b.nama, "TIDAK AKTIF", "t-lain",
                    [("Harga terakhir", m.rb(b.tutup)), ("Transaksi terakhir", tgl(b.tgl)), ("", "")],
                    "Saham ini tidak ditransaksikan pada hari bursa terakhir. Bisa karena suspensi atau sangat sepi.")])
    elif b.ket == "Tunggu":
        grid([kartu(k, b.nama, "TUNGGU", "t-lain",
                    [("Harga tutup", m.rb(b.tutup)), ("Perubahan", berwarna(b.ubah)), ("Puncak 20 hari", m.rb(b.puncak))],
                    "Belum memenuhi syarat beli. Kalau Anda punya saham ini, cek di halaman Posisi.")])
    else:
        grid([{"Beli": kartu_beli, "Hampir": kartu_hampir, "Jual": kartu_jual, "Tahan": kartu_tahan}[b.ket](b)])
    grafik(r, k)
    kiri, kanan = st.columns(2)
    with kiri:
        st.subheader("Syarat beli hari ini")
        st.markdown('<ul class="syarat">' + "".join(
            f'<li><b class="{"naik" if ok else "turun"}">{"✓" if ok else "✗"}</b><div>{n}<small>{html.escape(ket)}</small></div></li>'
            for n, ok, ket in m.cek_syarat(r.iloc[-1], min_nilai, min_harga)) + "</ul>", unsafe_allow_html=True)
    with kanan:
        st.subheader("Hasil aturan di saham ini")
        t = pd.DataFrame(m.transaksi(r, k, bb, bj))
        if len(t):
            st.markdown(f"Sejak {tgl(r.index[0])}: **{len(t)} transaksi, {int((t.hasil > 0).sum())} untung**, "
                        f"rata-rata {persen(t.hasil.mean())} per transaksi setelah biaya. "
                        "Jumlahnya terlalu sedikit untuk jadi patokan.")
            st.dataframe(pd.DataFrame({"Beli": t.masuk.dt.date, "Harga beli": t.beli, "Jual": t.keluar.dt.date,
                                       "Harga jual": t.jual, "Hasil (%)": (t.hasil * 100).round(1),
                                       "Status": t.selesai.map({True: "Selesai", False: "Berjalan"})})[::-1],
                         hide_index=True, width="stretch")
        else:
            st.markdown("Belum pernah ada sinyal beli pada data yang tersedia.")


def posisi():
    st.markdown("Masukkan saham yang Anda punya, dari broker mana pun. Aplikasi memberi tahu kapan harus dijual.")
    daftar = st.session_state.setdefault("posisi", [])
    kode = sorted(g["ind"])
    with st.form("tambah", clear_on_submit=True):
        a, b, c, d = st.columns(4)
        k = a.selectbox("Saham", kode, index=None, placeholder="Pilih kode",
                        format_func=lambda x: f"{x} · {g['nama'].get(x, x)}")
        harga = b.number_input("Harga beli", 1, None, None, format="%d")
        lot = c.number_input("Lot", 1, None, None)
        beli = d.date_input("Tanggal beli", pasar.date(), max_value=dt.datetime.now(m.WIB).date(), format="DD/MM/YYYY")
        if st.form_submit_button("Tambah posisi", type="primary"):
            if k and harga and lot:
                daftar.append(dict(kode=k, harga=harga, lot=lot, tanggal=str(beli)))
                st.rerun()
            st.error("Isi saham, harga beli, dan lot.")
    if daftar:
        isi, total, modal_beli = [], 0.0, 0.0
        for p in daftar:
            if p["kode"] not in g["ind"]:
                continue
            x = m.nilai_posisi(g["ind"][p["kode"]], p["harga"], p["tanggal"])
            lembar = p["lot"] * 100
            dasar = lembar * p["harga"] * (1 + bb)
            rugi = lembar * x["tutup"] * (1 - bj) - dasar
            total, modal_beli = total + rugi, modal_beli + dasar
            jual = x["jual_sejak"]
            ket = (f"Sinyal jual muncul pada {tgl(jual)}. Jual di pembukaan bursa berikutnya." if jual is not None else
                   f"Masih boleh dipegang. Jual kalau harga tutup di bawah {m.rb(m.fraksi(x['batas']))}.")
            isi.append(kartu(p["kode"], f"{p['lot']} lot di {m.rb(p['harga'])}, {tgl(pd.Timestamp(p['tanggal']))}",
                             "JUAL" if jual is not None else "TAHAN", "t-jual" if jual is not None else "t-lain",
                             [("Harga tutup", m.rb(x["tutup"])), ("Batas jual", m.rb(m.fraksi(x["batas"]))),
                              ("Untung/rugi", f'{berwarna(rugi / dasar)}<br><small>{rp(rugi)}</small>')], ket))
        if modal_beli:
            st.markdown(f"Total untung/rugi setelah biaya: **{rp(total)}** ({persen(total / modal_beli)})")
        grid(isi)
        a, b = st.columns(2)
        hapus = a.selectbox("Hapus posisi", range(len(daftar)), index=None, placeholder="Pilih posisi",
                            format_func=lambda i: f"{daftar[i]['kode']}, {daftar[i]['lot']} lot di {m.rb(daftar[i]['harga'])}")
        if hapus is not None and a.button("Hapus"):
            daftar.pop(hapus)
            st.rerun()
        b.download_button("Simpan posisi ke file", pd.DataFrame(daftar).to_csv(index=False), "posisi-saham.csv", "text/csv")
    st.caption("Posisi hilang saat halaman ditutup. Simpan ke file, lalu buka lagi lewat tombol di bawah.")
    f = st.file_uploader("Buka file posisi", type="csv")
    if f and st.session_state.get("file_posisi") != f.file_id:
        st.session_state["file_posisi"] = f.file_id
        try:
            d = pd.read_csv(f)[["kode", "harga", "lot", "tanggal"]].astype({"harga": float, "lot": int})
            pd.to_datetime(d.tanggal)
            st.session_state["posisi"] = d.to_dict("records")
            st.rerun()
        except Exception:
            st.error("File tidak bisa dibaca. Pakai file yang disimpan dari halaman ini.")


def rekam_jejak():
    trx, nilai = hasil_uji(g["versi"], min_nilai, min_harga, risiko, maks, bb, bj)
    if nilai is None:
        st.info("Belum ada transaksi untuk diuji dengan pengaturan ini.")
        return
    s = trx[trx.selesai]
    turun = (nilai / nilai.cummax() - 1).min()
    st.markdown(f"Kalau aturan ini diikuti persis sejak {tgl(nilai.index[0])}, maksimal 8 saham sekaligus, "
                "setelah biaya broker dan selisih harga:")
    banding = None
    if ihsg is not None:
        x = ihsg.reindex(nilai.index).ffill().bfill()
        if x.notna().all():
            banding = x / x.iloc[0] * 100
    petak = [("Hasil aturan", persen(nilai.iloc[-1] / 100 - 1)),
             ("Hasil IHSG", persen(banding.iloc[-1] / 100 - 1) if banding is not None else "-"),
             ("Penurunan terdalam", persen(turun)),
             (f"Untung, dari {len(s)} transaksi", persen((s.hasil > 0).mean(), False))]
    st.markdown('<div class="petak">' + "".join(f"<div><span>{p}</span><b>{q}</b></div>" for p, q in petak) + "</div>",
                unsafe_allow_html=True)
    f = go.Figure()
    f.add_scatter(x=nilai.index, y=nilai, name="Aturan ini", line=dict(color=W["biru"], width=2), hovertemplate="%{y:.1f}")
    if banding is not None:
        f.add_scatter(x=banding.index, y=banding, name="IHSG", line=dict(color=W["abu"], width=2), hovertemplate="%{y:.1f}")
    gaya(f, 340)
    st.markdown("**Nilai portofolio, awal = 100**")
    st.plotly_chart(f, width="stretch", config=dict(displayModeBar=False), theme=None)
    th = s.groupby(s.masuk.dt.year).hasil.agg(["size", lambda x: (x > 0).mean() * 100, lambda x: x.mean() * 100]).round(1)
    th.columns = ["Transaksi", "Untung (%)", "Rata-rata hasil (%)"]
    th.index.name = "Tahun beli"
    st.dataframe(th.reset_index(), hide_index=True, width="stretch")
    st.markdown(f"Rata-rata saat untung {persen(s.hasil[s.hasil > 0].mean())}, saat rugi {persen(s.hasil[s.hasil <= 0].mean())}.")
    st.warning("Hasil masa lalu tidak menjamin hasil berikutnya. Uji terpisah pada data pertengahan 2020 sampai "
               "Februari 2025 menunjukkan aturan ini tidak konsisten mengalahkan pasar, dan rugi pada 2023 sampai awal 2025. "
               "Coba dulu tanpa uang asli.")


{"Peluang": peluang, "Cek": cek_saham, "Posisi": posisi, "Hasil uji": rekam_jejak}[hal]()

st.divider()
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
st.caption("Alat bantu berbasis aturan, bukan rekomendasi investasi. Keputusan dan risiko ada pada Anda.")
