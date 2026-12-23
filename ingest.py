"""
Membangun index FAISS dari PDF undang-undang, dipecah per pasal.
Jalankan: python ingest.py  (bisa dijalankan ulang jika terhenti karena kuota)
"""
import os
import re
import time
from pathlib import Path

import pymupdf
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

# nama file di folder data/ -> label sumber
SUMBER = {
    "UU Nomor 1 Tahun 2023.pdf": "UU 1/2023 (KUHP)",
    "UU Nomor 1 Tahun 2026.pdf": "UU 1/2026 (Penyesuaian Pidana)",
    "kuhap.pdf": "UU 20/2025 (KUHAP)",
    "narkotika.pdf": "UU 35/2009 (Narkotika)"
}
PERLU_BERSIH = {"narkotika.pdf"}  # PDF pindaian yang ada watermark-nya
DB_DIR = "faiss_hukum_db"
BATCH = 30


DICABUT = {
    "UU 35/2009 (Narkotika)": (
        111, 126,
        "STATUS: DICABUT oleh UU 1/2023 (KUHP) yang berlaku sejak 2 Januari 2026 (menurut BPK). "
        "Jangan dikutip sebagai ketentuan yang masih berlaku.",
    ),
}


def bersihkan(teks):
    # blok watermark: dari www.djpp... sampai http://www.djpp...
    teks = re.sub(r"www\.djpp\.depkumham\.go\.id[\s\S]*?http://www\.djpp\.depkumham\.go\.id", "", teks)
    teks = re.sub(r"(?m)^[ \t]*-\s*\d+\s*-[ \t]*$", "", teks)   # nomor halaman "- 12 -"
    teks = re.sub(r"(?m)^[^\n]{0,40}\. \. \.[ \t]*$", "", teks)  # kata sambung bawah halaman
    return re.sub(r"\n{3,}", "\n\n", teks)


def status_pasal(uu, nomor):
    rentang = DICABUT.get(uu)
    angka = re.match(r"\d+", nomor)
    if rentang and angka and rentang[0] <= int(angka.group()) <= rentang[1]:
        return rentang[2]
    return ""


def pecah_per_pasal(teks, uu):
    penjelasan = re.search(r"(?m)^\s*PENJELASAN\s*\n\s*ATAS\b", teks)
    batas = penjelasan.start() if penjelasan else len(teks)
    splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=200)
    dokumen = []
    for bagian, isi in (("Batang Tubuh", teks[:batas]), ("Penjelasan", teks[batas:])):
        judul = list(re.finditer(r"(?m)^[ \t]*Pasal[ \t]+(\d+[A-Z]?)[ \t]*$", isi))
        for i, m in enumerate(judul):
            akhir = judul[i + 1].start() if i + 1 < len(judul) else len(isi)
            label = f"{uu}, Pasal {m.group(1)} ({bagian})"
            status = status_pasal(uu, m.group(1)) if bagian == "Batang Tubuh" else ""
            awal = f"{label}\n{status}\n" if status else f"{label}\n"
            for potongan in splitter.split_text(isi[m.start():akhir].strip()):
                dokumen.append(Document(
                    page_content=awal + potongan,
                    metadata={"uu": uu, "pasal": m.group(1), "label": label, "status": status},
                ))
    return dokumen


def main():
    if Path(".env").exists():
        for baris in Path(".env").read_text().splitlines():
            if baris.strip() and not baris.startswith("#"):
                k, v = baris.split("=", 1)
                os.environ[k.strip()] = v.strip()

    dokumen = []
    for nama, uu in SUMBER.items():
        with pymupdf.open(Path("data") / nama) as pdf:
            teks = "\n".join(halaman.get_text() for halaman in pdf)
        if nama in PERLU_BERSIH:
            teks = bersihkan(teks)
        hasil = pecah_per_pasal(teks, uu)
        nomor = {d.metadata["pasal"] for d in hasil}
        print(f"{uu}: {len(nomor)} nomor pasal, {len(hasil)} potongan")
        dokumen += hasil

    embedding = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    db = None
    if (Path(DB_DIR) / "index.faiss").exists():
        db = FAISS.load_local(DB_DIR, embedding, allow_dangerous_deserialization=True)
    mulai = db.index.ntotal if db else 0    

    for i in range(mulai, len(dokumen), BATCH):
        kelompok = dokumen[i:i + BATCH]
        if db is None:
            db = FAISS.from_documents(kelompok, embedding)
        else:
            db.add_documents(kelompok)
        db.save_local(DB_DIR)
        print(f"Tersimpan {i + len(kelompok)}/{len(dokumen)}")
        if i + BATCH < len(dokumen):
            time.sleep(65)  # jeda batas kuota per menit


if __name__ == "__main__":
    main()