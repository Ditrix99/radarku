"""Warna, huruf, poster SVG, dan gaya grafik Radar Saham BEI."""
import base64
import html

import numpy as np

BIRU, MERAH, KREM, HITAM, KUNING = "#0a8cff", "#ff2a00", "#f5eddf", "#0b0b0b", "#ffb700"
KREM_TUA, REDUP = "#e9dfcc", "#5b564c"
BIRU_TEKS, MERAH_TEKS, BIRU_GARIS = "#0059b8", "#c21f00", "#0a7cf0"
HURUF = "Inter Tight"
URL_HURUF = "https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700;800;900&display=swap"
TUMPUK = f"'{HURUF}','Helvetica Neue',Helvetica,Arial,sans-serif"


def pasang_tema(st):
    """Tema tetap krem di semua perangkat. Hasil True kalau halaman perlu dimuat ulang sekali."""
    from streamlit import config
    atur = {"base": "light", "primaryColor": HITAM, "backgroundColor": KREM, "secondaryBackgroundColor": KREM_TUA,
            "textColor": HITAM, "borderColor": HITAM, "dataframeBorderColor": "#cbbfa8", "baseRadius": "none",
            "buttonRadius": "none", "showWidgetBorder": True, "font": f"{HURUF}:{URL_HURUF}, sans-serif",
            "headingFont": f"{HURUF}:{URL_HURUF}, sans-serif"}
    ubah = False
    for k, v in atur.items():
        try:
            if config.get_option(f"theme.{k}") != v:
                config.set_option(f"theme.{k}", v)
                ubah = True
        except Exception:
            pass
    return ubah


CSS = f"""<style>
@import url('{URL_HURUF}');
.stApp, .stApp p, .stApp label, .stApp input, .stApp button, .stApp li, .stApp h1, .stApp h2, .stApp h3 {{font-family:{TUMPUK}}}
.stApp {{background:{KREM}; color:{HITAM}}}
[data-testid="stHeader"] {{background:transparent}}
.block-container {{max-width:1180px; padding:2.6rem 1.25rem 4rem}}
.stApp h2, .stApp h3 {{font-weight:800; letter-spacing:-.022em; line-height:1.05}}
.stApp h3 {{font-size:1.65rem; padding:1.1rem 0 .3rem}}
.poster {{border:0; margin:0; color:{HITAM}}}
.poster img, .kartu .strip img {{display:block; width:100%; height:100%; object-fit:fill; border-radius:0}}
.poster .atas img, .kartu .strip img {{height:calc(100% + 1px)}}
.poster .atas {{position:relative; height:clamp(205px,24vw,260px); background:{HITAM}}}
.poster .cap {{position:absolute; left:16px; right:16px; top:12px; font-size:.86rem; line-height:1.35; font-weight:500}}
.poster .cap b {{display:block; font-size:clamp(1.5rem,3.6vw,2.4rem); font-weight:800; letter-spacing:-.03em; line-height:1}}
.poster .pita {{position:relative; height:clamp(54px,8vw,84px); border-top:9px solid {HITAM}}}
.poster .pita span {{position:absolute; right:14px; bottom:7px; font-size:.8rem; font-weight:600; padding:1px 6px}}
.poster h1 {{font-size:clamp(4rem,14.5vw,10.2rem) !important; font-weight:800 !important; letter-spacing:-.034em !important; line-height:1 !important;
  margin:0 !important; padding:0 0 clamp(8px,1.4vw,18px) !important; text-transform:lowercase; color:{HITAM}}}
.meta {{display:grid; grid-template-columns:repeat(auto-fit,minmax(135px,1fr)); gap:10px 18px; font-size:.9rem; line-height:1.3; padding-bottom:4px}}
.meta span {{display:block}} .meta b {{display:block; font-weight:700; font-variant-numeric:tabular-nums}}
.st-key-menu [role="radiogroup"] {{gap:0; flex-wrap:nowrap}}
.st-key-menu button {{background:transparent !important; border:0 !important; padding:.35rem .7rem !important; color:{HITAM} !important; min-height:44px}}
.st-key-menu button p {{font-size:clamp(.95rem,2.2vw,1.12rem) !important; font-weight:700; letter-spacing:-.02em; text-transform:lowercase}}
.st-key-menu button[data-selected="true"] {{background:{HITAM} !important; color:{KREM} !important}}
.st-key-sinyal button {{border:1.5px solid {HITAM} !important; background:transparent !important; color:{HITAM} !important; min-height:44px}}
.st-key-sinyal button p {{font-weight:700}}
.st-key-sinyal button[data-selected="true"] {{background:{HITAM} !important; color:{KREM} !important}}
.st-key-kartu, .st-key-kartu_saya {{display:grid !important; grid-template-columns:repeat(auto-fill,minmax(min(100%,320px),1fr)); gap:22px 18px; align-items:start}}
.st-key-kartu > div, .st-key-kartu_saya > div {{width:100% !important}}
.kartu {{color:{HITAM}; line-height:1.38}}
.kartu .strip {{position:relative; height:84px; background:{HITAM}; border-bottom:6px solid {HITAM}}}
.kartu .tanda {{position:absolute; left:0; top:0; background:{HITAM}; color:{KREM}; font-size:.88rem; font-weight:800; padding:4px 10px}}
.kartu .kode {{font-size:2.5rem; font-weight:800; letter-spacing:-.04em; line-height:1; margin-top:10px}}
.kartu .nama {{font-size:.92rem; color:{REDUP}}}
.kartu .angka {{display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin:12px 0 8px}}
.kartu .angka span {{display:block; font-size:.82rem; color:{REDUP}}}
.kartu .angka b {{font-size:1.12rem; font-weight:700; font-variant-numeric:tabular-nums; letter-spacing:-.02em}}
.kartu .angka b i {{font-style:normal}}
.kartu p {{margin:0; font-size:.95rem}}
.naik {{color:{BIRU_TEKS}}} .turun {{color:{MERAH_TEKS}}}
.peringatan {{background:{MERAH}; color:{HITAM}; padding:14px 16px; font-weight:600; font-size:1.02rem; border-left:12px solid {HITAM}}}
.petak {{display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px 18px; margin:2px 0 10px}}
.petak div {{border-top:4px solid {HITAM}; padding-top:8px}}
.petak i {{font-style:normal}}
.petak span {{display:block; font-size:.9rem}}
.petak b {{font-size:clamp(1.6rem,3.6vw,2.25rem); font-weight:800; letter-spacing:-.035em; line-height:1.1; font-variant-numeric:tabular-nums}}
.stApp .syarat {{list-style:none; margin:0 !important; padding:0 !important}}
.stApp .syarat li {{display:flex; gap:12px; padding:10px 0; border-bottom:1px solid {HITAM}; margin:0; line-height:1.35}}
.syarat li > b {{width:26px; height:26px; flex:none; display:grid; place-items:center; font-size:.95rem}}
.syarat .ya {{background:{BIRU}}} .syarat .tidak {{background:{MERAH}}}
.syarat small {{display:block; font-size:.9rem; color:{REDUP}}}
.rentang {{margin:4px 0 14px; font-size:.9rem}}
.rentang .jalur {{position:relative; height:22px; background:{KREM_TUA}; border-bottom:4px solid {HITAM}; margin:6px 0}}
.rentang .isi {{position:absolute; left:0; top:0; bottom:0; background:{BIRU}}}
.rentang .kini {{position:absolute; top:-5px; bottom:-4px; width:6px; margin-left:-3px; background:{HITAM}}}
.rentang .ujung {{display:flex; justify-content:space-between; font-variant-numeric:tabular-nums}}
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {{background:{HITAM}; color:{KREM}; border:0; min-height:44px}}
.stApp button[kind="secondary"] {{background:transparent; border:1.5px solid {HITAM}; color:{HITAM}; min-height:44px}}
.stApp button[kind] p {{font-weight:700}}
.stApp button[kind="primary"]:hover {{background:{BIRU}; color:{HITAM}}} .stApp button[kind="secondary"]:hover {{background:{KREM_TUA}; color:{HITAM}; border-color:{HITAM}}}
.stApp [class*="st-key-jual-"] button {{background:{MERAH}; color:{HITAM}; border:0; min-height:44px}}
.stApp [class*="st-key-beli-"] button {{background:{BIRU}; color:{HITAM}; border:0; min-height:44px}}
.stApp [class*="st-key-jual-"] button:hover, .stApp [class*="st-key-beli-"] button:hover {{background:{HITAM}; color:{KREM}}}
.stApp button:focus-visible {{outline:3px solid {BIRU_TEKS}; outline-offset:2px}}
.stApp button p {{white-space:nowrap}}
[data-testid="stAlert"] > div {{background:{KREM_TUA}; color:{HITAM}; border-left:10px solid {HITAM}}}
[data-testid="stAlert"] * {{color:{HITAM} !important}}
</style>"""


def _gambar(lebar, tinggi, latar, isi):
    """SVG sebagai gambar, karena st.html membuang tag svg."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lebar} {tinggi}" preserveAspectRatio="none">'
           f'<rect width="{lebar}" height="{tinggi}" fill="{latar}"/>{isi}</svg>')
    return f'<img alt="" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">'


def _titik(nilai, lebar, tinggi, atas, dasar=None, puncak=None):
    y = np.asarray(nilai, float)
    lo = np.nanmin(y) if dasar is None else dasar
    hi = np.nanmax(y) if puncak is None else puncak
    x = np.linspace(0, lebar, len(y))
    return x, atas + (hi - y) / ((hi - lo) or 1) * (tinggi - atas)


def _jalur(x, y):
    return " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y) if b == b)


def siluet(nilai, latar, garis=None, isi=HITAM, warna_garis=KREM, lebar=1000, tinggi=250, atas=.4, lantai=.18):
    """Bidang datar dari deret harga. garis: deret pembanding yang digambar di atasnya."""
    y = np.asarray(nilai, float)
    semua = np.concatenate([y, np.asarray(garis, float)]) if garis is not None else y
    lo, hi = np.nanmin(semua), np.nanmax(semua)
    lo -= (hi - lo) * lantai / (1 - lantai) if hi > lo else 1
    x, t = _titik(y, lebar, tinggi, tinggi * atas, lo, hi)
    s = f'<polygon points="0,{tinggi} {_jalur(x, t)} {lebar},{tinggi}" fill="{isi}"/>'
    if garis is not None:
        gx, gy = _titik(garis, lebar, tinggi, tinggi * atas, lo, hi)
        s += (f'<polyline points="{_jalur(gx, gy)}" fill="none" stroke="{warna_garis}" stroke-width="2.5" '
              'stroke-dasharray="7 5" vector-effect="non-scaling-stroke"/>')
    return _gambar(lebar, tinggi, latar, s)


def pita(nilai, latar, warna):
    """Garis tipis tegak dari deret angka. Angka negatif digambar ke bawah."""
    v = np.nan_to_num(np.asarray(nilai, float))
    if not len(v) or not np.abs(v).max():
        v = np.zeros(2)
    pos, neg = max(v.max(), 0), max(-v.min(), 0)
    jarak = (pos + neg) or 1
    nol = 8 + 64 * pos / jarak
    x = np.linspace(8, 992, len(v))
    g = "".join(f"M{a:.1f},{nol:.1f}V{nol - 64 * b / jarak:.1f}" for a, b in zip(x, v))
    return _gambar(1000, 80, latar, f'<path d="{g}M0,{nol:.1f}H1000" stroke="{warna}" stroke-width="1.3" fill="none" '
                                    'vector-effect="non-scaling-stroke"/>')


def poster(kata, angka, ket, svg_atas, svg_pita, ket_pita, latar_pita, meta):
    m = "".join(f"<div><span>{a}</span><b>{b}</b></div>" for a, b in meta)
    return (f'<section class="poster"><div class="atas">{svg_atas}<div class="cap"><b>{angka}</b>{ket}</div></div>'
            f'<div class="pita">{svg_pita}<span style="background:{latar_pita}">{ket_pita}</span></div>'
            f'<h1>{html.escape(kata)}</h1><div class="meta">{m}</div></section>')


def grafik(f, tinggi, legenda=False, satuan=",.0f", **y):
    """Gaya bersama untuk semua grafik Plotly."""
    f.update_layout(height=tinggi, margin=dict(l=0, r=8, t=34 if legenda else 8, b=0), paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)", font=dict(family=TUMPUK, color=HITAM, size=13), separators=",.",
                    hovermode="x unified", dragmode=False, showlegend=legenda, bargap=.28,
                    legend=dict(orientation="h", y=1.01, yanchor="bottom", x=0, font=dict(size=13)),
                    hoverlabel=dict(bgcolor=KREM, bordercolor=HITAM, font=dict(color=HITAM, family=TUMPUK)))
    f.update_xaxes(showgrid=False, linecolor=HITAM, linewidth=2, fixedrange=True, automargin=True, showticklabels=True, zeroline=False)
    f.update_yaxes(gridcolor="rgba(11,11,11,.14)", zeroline=False, fixedrange=True, automargin=True, tickformat=satuan, **y)
    return f


def batang_mendatar(go, label, nilai, teks, warna, tinggi_baris=30, sisa=.24):
    """Batang mendatar dengan angka langsung di ujungnya."""
    f = go.Figure(go.Bar(x=nilai, y=label, orientation="h", marker_color=warna, text=teks, textposition="outside",
                         cliponaxis=False, hoverinfo="skip", textfont=dict(size=13)))
    grafik(f, 24 + tinggi_baris * len(label))
    lo, hi = min(0, min(nilai)), max(0, max(nilai))
    ruang = (hi - lo or 1) * sisa
    f.update_xaxes(visible=False, range=[lo - (ruang if lo < 0 else 0), hi + ruang])
    f.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(size=14), type="category")
    f.update_layout(margin=dict(l=0, r=8, t=4, b=0), hovermode=False)
    return f
