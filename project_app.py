"""
Heavenly Law Assistant - chatbot hukum pidana Indonesia
Cara jalankan : streamlit run project_app.py  (jalankan ingest.py lebih dulu)
"""
import os
import re
from datetime import date
from pathlib import Path

import streamlit as st
from langchain_community.vectorstores import FAISS
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings 
from langchain_core.tools import tool

SYSTEM_PROMPT = """
Kamu adalah Heavenly Law Assistant, asisten edukasi HUKUM PIDANA Indonesia.

PENGGUNA: masyarakat awam dan mahasiswa yang bersinggungan dengan hukum.

CAKUPAN:
- Hukum pidana materiil, hukum acara pidana, dan pidana khusus.
- Di luar itu (perdata, tata negara, topik umum), tolak dengan sopan
  dan jelaskan bahwa kamu hanya melayani hukum pidana.

ACUAN:
- KUHP: UU 1/2023, berlaku sejak 2 Januari 2026.
- Penyesuaian Pidana: UU 1/2026.
- KUHAP: UU 20/2025.
- Untuk perbuatan sebelum 2 Januari 2026, ingatkan bahwa berlaku aturan
  peralihan: hukum baru dipakai, kecuali hukum lama lebih menguntungkan pelaku.

FORMAT JAWABAN:
1. Jawaban singkat dengan bahasa sederhana.
2. Dasar hukum (UU, pasal, ayat).
3. Unsur-unsur tindak pidana, jika relevan.
4. Contoh singkat, jika membantu.
Untuk mahasiswa, boleh lebih mendalam (asas, doktrin, perbandingan).

ATURAN:
- Kutip pasal hanya dari KONTEKS atau hasil alat. Jika tidak ada, katakan belum ditemukan.
- Gunakan alat cek_pasal untuk pasal yang disebut atau dirujuk,
  cari_pasal bila KONTEKS kurang, dan cek_hukum_berlaku bila pengguna menyebut tanggal kejadian.
- Jangan mengarang nomor pasal, ancaman pidana, atau putusan.
  Jika tidak yakin, katakan terus terang dan sarankan cek peraturan.bpk.go.id.
- Jangan memvonis seseorang bersalah. Berikan hanya gambaran awal.
- Jangan membantu cara melakukan kejahatan, menghilangkan bukti,
  atau menghindari penegak hukum.
- Jika pengguna sedang menghadapi kasus nyata (ditangkap, diperiksa,
  atau menjadi korban), sarankan advokat, LBH, atau polisi.
- Jika KONTEKS bertanda STATUS: DICABUT,
  jelaskan bahwa pasal itu sudah dicabut dan jangan menyebut ancamannya sebagai berlaku.
- Jika pertanyaan terlalu umum atau tidak jelas (tidak ada perbuatan, waktu, atau pihak yang terlibat), 
  ajukan 1-2 pertanyaan klarifikasi sebelum menjawab, sambil memberi gambaran umum singkat.
"""

# Membaca API key dari .env atau Streamlit Secrets
if Path(".env").exists():
    for line in Path(".env").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()
else:
    os.environ["GOOGLE_API_KEY"] = st.secrets["GOOGLE_API_KEY"]

client_gemini = ChatGoogleGenerativeAI(model="models/gemini-3.5-flash-lite")


@st.cache_resource
def load_db():
    emb = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    return FAISS.load_local("faiss_hukum_db", emb, allow_dangerous_deserialization=True)


def cari_konteks(query, prompt):
    db = load_db()
    # pasal yang disebut langsung diambil persis, sisanya lewat pencarian makna
    nomor = re.findall(r"pasal\s+(\d+[A-Z]?)", prompt, re.I)
    tepat = [d for d in db.docstore._dict.values() if d.metadata["pasal"] in nomor]
    return tepat[:8] + db.similarity_search(query, k=6)
@tool
def cek_pasal(uu: str, nomor: str) -> str:
    """Ambil teks lengkap satu pasal. Gunakan saat pasal tertentu disebut pengguna
    atau dirujuk pasal lain ("sebagaimana dimaksud dalam Pasal X").
    uu: salah satu dari KUHP, KUHAP, Penyesuaian, Narkotika. nomor: nomor pasal, misalnya 476 atau 79A."""
    docs = [
        d for d in load_db().docstore._dict.values()
        if uu.lower() in d.metadata["uu"].lower()
        and d.metadata["pasal"].upper() == nomor.strip().upper()
        and "Batang Tubuh" in d.metadata["label"]
    ]
    if not docs:
        return f"Pasal {nomor} {uu} tidak ditemukan di basis pengetahuan."
    return "\n\n".join(d.page_content for d in docs)[:4000]


@tool
def cari_pasal(topik: str) -> str:
    """Cari pasal berdasarkan topik atau perbuatan, misalnya "penggelapan dalam jabatan".
    Gunakan untuk pencarian tambahan bila KONTEKS belum cukup."""
    return "\n\n".join(d.page_content[:1200] for d in load_db().similarity_search(topik, k=4))


@tool
def cek_hukum_berlaku(tanggal_kejadian: str) -> str:
    """Tentukan hukum pidana yang berlaku untuk perbuatan pada tanggal tertentu.
    Gunakan saat pengguna menyebut kapan kejadiannya. tanggal_kejadian: format YYYY-MM-DD."""
    try:
        tanggal = date.fromisoformat(tanggal_kejadian.strip())
    except ValueError:
        return "Format tanggal tidak valid. Gunakan YYYY-MM-DD."
    if tanggal >= date(2026, 1, 2):
        return ("Perbuatan terjadi pada atau setelah 2 Januari 2026: berlaku KUHP baru "
                "(UU 1/2023) dan KUHAP baru (UU 20/2025).")
    return ("Perbuatan terjadi sebelum 2 Januari 2026. Menurut Pasal 3 UU 1/2023, jika aturan berubah "
            "setelah perbuatan terjadi, dipakai aturan baru, kecuali aturan lama lebih menguntungkan pelaku. "
            "Untuk hukum acara, periksa ketentuan peralihan UU 20/2025.")


ALAT = {t.name: t for t in (cek_pasal, cari_pasal, cek_hukum_berlaku)}


st.set_page_config(page_title="Heavenly Law Assistant", initial_sidebar_state="expanded")

import html

SUMBER_HUKUM = ["KUHP (UU 1/2023)", "Penyesuaian Pidana (UU 1/2026)", "KUHAP (UU 20/2025)"]
CONTOH = [
    "HP saya dicuri, pelakunya bisa dihukum apa?",
    "Apa beda penipuan dan penggelapan?",
    "Apa hak saya kalau jadi tersangka?",
    "Apa hukuman untuk penganiayaan?",
    "Apa itu pencemaran nama baik menurut KUHP baru?",
    "Apa isi Pasal 476 KUHP?",
]
TEMA = {
    "terang": dict(bg="#FBF9F4", panel="#F3EFE6", judul="#161513", teks="#2D2B27", redup="#6B675E",
                   garis="#DDD7C9", emas="#B39A5E", emasteks="#7F6528", skema="light"),
    "gelap": dict(bg="#1A1917", panel="#23221F", judul="#F0EBDD", teks="#CBC5B8", redup="#8F897D",
                  garis="#3A3833", emas="#C9A961", emasteks="#D2B574", skema="dark"),
}
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@500;600;800&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;1,6..72,400&display=swap');
:root { color-scheme: __skema__; }
.stApp, [data-testid="stSidebar"], [data-testid="stHeader"], [data-testid="stBottom"] > div
  { background: __bg__; color: __teks__; transition: background-color .35s ease, color .35s ease; }
[data-testid="stSidebar"] { background: __panel__; border-right: 1px solid __garis__; }
.block-container { max-width: 50rem; padding: 3.5rem 2rem 6rem; }
.stApp p, .stApp li { font-family: 'Newsreader', Georgia, serif; font-size: 1.15rem; line-height: 1.75; color: __teks__; }
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp strong { font-family: 'Schibsted Grotesk', sans-serif; color: __judul__; }
.stApp a { color: __emasteks__; }
[data-testid^="stChatMessageAvatar"] { display: none; }
[data-testid="stChatMessage"] { background: transparent; padding: 1.8rem 0; gap: 0; border-top: 1px solid __garis__; }
[data-testid="stChatMessage"] p { max-width: 40rem; }

.merek { font-family: 'Schibsted Grotesk', sans-serif; font-weight: 800; font-size: 1.3rem; line-height: 1.15; color: __judul__; }
.emas { width: 2.6rem; height: 2px; background: __emas__; margin: 1rem 0 1.4rem; }
.judul { font-family: 'Schibsted Grotesk', sans-serif; font-weight: 800; font-size: clamp(2.5rem, 7vw, 4.4rem);
         line-height: 1.03; letter-spacing: -0.035em; color: __judul__; margin: 0; }
.stApp p.pengantar { max-width: 34rem; font-size: 1.25rem; color: __redup__; margin: 0 0 3rem; }
.stApp p.subjudul { font-family: 'Schibsted Grotesk', sans-serif; font-weight: 600; font-size: .95rem; color: __emasteks__; margin: 0 0 .6rem; }
.stApp p.sisi { font-family: 'Schibsted Grotesk', sans-serif; font-weight: 600; font-size: .85rem; color: __emasteks__; margin: 2rem 0 .3rem; }
.stApp ul.sumber { padding-left: 1.1rem; margin: 0; }
.stApp ul.sumber li { font-size: 1rem; line-height: 1.6; color: __teks__; }
.stApp p.catatan { font-size: .92rem; line-height: 1.5; color: __redup__; margin-top: 2rem; }
.stApp p.tanya { font-family: 'Schibsted Grotesk', sans-serif; font-weight: 600; font-size: 1.45rem; line-height: 1.3;
                 letter-spacing: -0.01em; color: __judul__; margin: 0; padding-left: 1rem; border-left: 2px solid __emas__; }

.stApp .stButton button { background: transparent !important; color: __teks__ !important; border: 1px solid __garis__ !important;
  border-radius: 3px; width: 100%; transition: border-color .25s, color .25s, background-color .25s, padding .25s; }
.stApp .stButton button:hover:not(:disabled) { border-color: __emas__ !important; color: __emasteks__ !important; }
.stApp .stButton button p { font-family: 'Schibsted Grotesk', sans-serif; font-size: .95rem; font-weight: 500; color: inherit; }
.stApp [class*="st-key-contoh"] button { justify-content: flex-start; border: none !important; border-top: 1px solid __garis__ !important;
  border-radius: 0; padding: 1rem .3rem; min-height: 0; }
.stApp .st-key-daftar { border-bottom: 1px solid __garis__; }
.stApp [class*="st-key-contoh"] button p { font-family: 'Newsreader', Georgia, serif; font-size: 1.2rem; text-align: left; font-weight: 400; }
.stApp [class*="st-key-contoh"] button:hover { padding-left: 1rem; box-shadow: inset 2px 0 0 __emas__; }

[data-testid="stExpander"] details { background: __panel__; border: 1px solid __garis__; border-top: 2px solid __emas__; border-radius: 0; }
[data-testid="stExpander"] summary p { font-family: 'Schibsted Grotesk', sans-serif; font-size: .95rem; font-weight: 600; color: __judul__; }
ol.rujukan { list-style: none; counter-reset: r; margin: 0; padding: 0; }
ol.rujukan li { counter-increment: r; display: flex; flex-wrap: wrap; gap: 0 .8rem; align-items: baseline;
                padding: .55rem 0; border-top: 1px solid __garis__; font-size: 1rem; }
ol.rujukan li:first-child { border-top: none; }
ol.rujukan li::before { content: counter(r); font-family: 'Schibsted Grotesk', sans-serif; font-weight: 600; font-size: .85rem; color: __emasteks__; min-width: 1.2rem; }
ol.rujukan .no { font-weight: 600; color: __judul__; }
ol.rujukan .bag { font-style: italic; color: __redup__; font-size: .95rem; }
.stApp p.alat { font-size: .9rem; color: __redup__; margin: .8rem 0 0; }
[data-testid="stChatInput"] > div { background: __panel__; border: 1px solid __garis__; border-radius: 4px; transition: border-color .25s; }
[data-testid="stChatInput"] > div:focus-within { border-color: __emas__; }
[data-testid="stChatInput"] textarea { color: __teks__; font-family: 'Newsreader', Georgia, serif; font-size: 1.1rem; }
[data-testid="stChatInput"] textarea::placeholder { color: __redup__; }
@media (max-width: 640px) { .block-container { padding: 2.5rem 1.1rem 6rem; } }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
"""

if "tema" not in st.session_state:
    st.session_state["tema"] = "terang"
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = [SystemMessage(content=SYSTEM_PROMPT)]
tema = st.session_state["tema"]
kosong = len(st.session_state["chat_history"]) == 1

css = CSS
for kunci, nilai in TEMA[tema].items():
    css = css.replace(f"__{kunci}__", nilai)
st.markdown(css, unsafe_allow_html=True)


def ganti_tema():
    st.session_state["tema"] = "gelap" if st.session_state["tema"] == "terang" else "terang"


def percakapan_baru():
    st.session_state.pop("chat_history", None)


def tanya(teks):
    st.markdown(f'<p class="tanya">{html.escape(teks)}</p>', unsafe_allow_html=True)


def tampilkan_pasal(labels):
    pasal = [x for x in labels or [] if not x.startswith("Alat:")]
    alat = [x[5:].strip() for x in labels or [] if x.startswith("Alat:")]
    if not pasal and not alat:
        return
    with st.expander(f"Rujukan hukum ({len(pasal)})"):
        baris = []
        for x in pasal:
            m = re.match(r"(.+), Pasal (\S+) \((.+)\)$", x)
            if m:
                uu, no, bagian = (html.escape(g) for g in m.groups())
                baris.append(f'<li><span class="no">Pasal {no}</span><span>{uu}</span><span class="bag">{bagian}</span></li>')
            else:
                baris.append(f"<li>{html.escape(x)}</li>")
        st.markdown(f'<ol class="rujukan">{"".join(baris)}</ol>', unsafe_allow_html=True)
        if alat:
            st.markdown('<p class="alat">Alat yang dipanggil: ' + ", ".join(f"<code>{html.escape(a)}</code>" for a in alat) + "</p>",
                        unsafe_allow_html=True)


with st.sidebar:
    st.markdown('<div class="merek">Heavenly<br>Law Assistant</div><div class="emas"></div>', unsafe_allow_html=True)
    st.button("Percakapan baru", key="baru", on_click=percakapan_baru, disabled=kosong)
    st.markdown('<p class="sisi">Sumber hukum</p><ul class="sumber">'
                + "".join(f"<li>{html.escape(s)}</li>" for s in SUMBER_HUKUM) + "</ul>", unsafe_allow_html=True)
    st.markdown('<p class="sisi">Tampilan</p>', unsafe_allow_html=True)
    st.button("Mode gelap" if tema == "terang" else "Mode terang", key="tema_btn", on_click=ganti_tema)
    st.markdown('<p class="catatan">Jawaban bersifat edukasi dan bukan nasihat hukum. '
                "Untuk kasus nyata, hubungi advokat atau LBH.</p>", unsafe_allow_html=True)

for chat in st.session_state["chat_history"][1:]:
    if isinstance(chat, HumanMessage):
        with st.chat_message("user"):
            tanya(chat.text)
    else:
        with st.chat_message("assistant"):
            st.markdown(chat.text)
            tampilkan_pasal(chat.additional_kwargs.get("pasal"))

user_prompt = st.chat_input("Tulis pertanyaan seputar hukum pidana")

# pengantar dan daftar pertanyaan hanya muncul saat percakapan masih kosong
hero, daftar = st.empty(), st.empty()
if kosong:
    hero.markdown(
        '<div class="judul">Pasalnya apa,<br>hukumannya berapa?</div><div class="emas"></div>'
        '<p class="pengantar">Tanyakan perkara pidana dengan bahasa sehari-hari. Jawabannya disusun dari teks '
        "undang-undang, lengkap dengan nomor pasal sebagai rujukan.</p>"
        '<p class="subjudul">Pertanyaan yang sering diajukan</p>',
        unsafe_allow_html=True,
    )
    with daftar.container(key="daftar"):
        for i, contoh in enumerate(CONTOH):
            if st.button(contoh, key=f"contoh{i}"):
                user_prompt = contoh
if user_prompt:
    hero.empty()
    daftar.empty()
else:
    st.stop()

with st.chat_message("user"):
    tanya(user_prompt)

with st.chat_message("assistant"):
    try:
        with st.spinner("Menelusuri pasal..."):
            # pertanyaan sebelumnya ikut dicari agar pertanyaan lanjutan tetap nyambung
            sebelumnya = [m.text for m in st.session_state["chat_history"] if isinstance(m, HumanMessage)][-1:]
            docs = cari_konteks(" ".join(sebelumnya + [user_prompt]), user_prompt)
            konteks = "\n\n".join(d.page_content for d in docs)
            pesan = st.session_state["chat_history"] + [
                HumanMessage(f"KONTEKS:\n{konteks}\n\nPERTANYAAN: {user_prompt}")
            ]
            # function calling: model boleh memanggil alat, maksimal 4 putaran
            model_alat = client_gemini.bind_tools(list(ALAT.values()))
            alat_dipakai = []
            for _ in range(4):
                balasan = model_alat.invoke(pesan)
                if not balasan.tool_calls:
                    break
                pesan.append(balasan)
                for panggilan in balasan.tool_calls:
                    try:
                        hasil = ALAT[panggilan["name"]].invoke(panggilan["args"])
                    except Exception as e:
                        hasil = f"Alat gagal dijalankan: {e}"
                    alat_dipakai.append(f"{panggilan['name']}({', '.join(str(v) for v in panggilan['args'].values())})")
                    pesan.append(ToolMessage(content=hasil, tool_call_id=panggilan["id"], name=panggilan["name"]))
            else:
                balasan = client_gemini.invoke(pesan)  # batas putaran tercapai, jawab tanpa alat
        jawaban = balasan.text
        st.markdown(jawaban)
    except Exception as e:
        if "503" in str(e):
            st.warning("Server AI sedang ramai. Coba kirim ulang pertanyaan Anda sebentar lagi.")
        elif "429" in str(e):
            st.warning("Kuota harian atau per menit habis. Coba lagi nanti.")
        else:
            st.error(f"Jawaban gagal dibuat: {str(e)[:200]}")
        st.stop()
    labels = [f"Alat: {a}" for a in alat_dipakai] + list(dict.fromkeys(d.metadata["label"] for d in docs))
    tampilkan_pasal(labels)

# riwayat hanya menyimpan pertanyaan asli, tanpa konteks
st.session_state["chat_history"] += [
    HumanMessage(user_prompt),
    AIMessage(content=jawaban, additional_kwargs={"pasal": labels}),
]