# Heavenly Law Assistant

Chatbot edukasi **hukum pidana Indonesia**. Pengguna bisa bertanya dengan bahasa sehari-hari, lalu chatbot menjawab berdasarkan teks undang-undang dan menyertakan nomor pasal sebagai rujukan.

Dibuat untuk masyarakat umum yang belum paham pasal dan undang-undang, serta mahasiswa yang bersinggungan dengan hukum.

> Jawaban bersifat edukasi dan **bukan nasihat hukum**. Untuk kasus nyata, hubungi advokat atau LBH.

## Cara kerja singkat

1. Teks undang-undang (PDF) dipecah per pasal dan disimpan sebagai index pencarian (FAISS).
2. Saat pengguna bertanya, chatbot mengambil pasal yang paling relevan (RAG).
3. Model Gemini boleh memanggil tiga alat (function calling):
   - `cek_pasal`: mengambil teks lengkap satu pasal.
   - `cari_pasal`: mencari pasal berdasarkan topik.
   - `cek_hukum_berlaku`: menentukan KUHP lama atau baru untuk tanggal kejadian tertentu.
4. Jawaban ditampilkan beserta rujukan pasal dan alat yang dipakai.

## Sumber hukum

| Dokumen | Keterangan |
|---|---|
| UU 1/2023 | KUHP |
| UU 1/2026 | Penyesuaian Pidana |
| UU 20/2025 | KUHAP |

Dokumen resmi tersedia di [peraturan.bpk.go.id](https://peraturan.bpk.go.id).

## Cara menjalankan

### 1. Persiapan

- Python **3.13** (disarankan). Versi 3.15 belum didukung oleh `faiss-cpu`.
- API key Gemini dari [Google AI Studio](https://aistudio.google.com).

### 2. Instal

```
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Atur API key

Buat file `.env` di folder proyek:

```
GOOGLE_API_KEY=isi_api_key_anda
```

Jangan membagikan file `.env` dan jangan mengunggahnya ke GitHub.

### 4. Siapkan data

Letakkan PDF undang-undang di folder `data/`:

```
data/
├── UU Nomor 1 Tahun 2023.pdf
├── UU Nomor 1 Tahun 2026.pdf
└── kuhap.pdf
```

Lalu bangun index:

```
.\venv\Scripts\python.exe ingest.py
```

Proses ini memakai kuota embedding gratis Gemini (1.000 permintaan per hari). Jika kuota habis, jalankan lagi keesokan harinya. Skrip akan melanjutkan dari potongan terakhir, jadi **jangan hapus** folder `faiss_hukum_db`.

### 5. Jalankan aplikasi

```
.\venv\Scripts\python.exe -m streamlit run project_app.py
```

Buka `http://localhost:8501` di browser jika tidak terbuka otomatis.

## Cara menggunakan chatbot

1. Pilih salah satu pertanyaan populer di halaman awal, atau ketik pertanyaan sendiri di kolom bawah.
2. Baca jawabannya, lalu buka **Rujukan hukum** di bawah jawaban untuk melihat pasal yang dipakai.
3. Ajukan pertanyaan lanjutan. Chatbot mengingat percakapan sebelumnya.
4. Klik **Percakapan baru** di sidebar untuk memulai dari awal.
5. Gunakan tombol **Mode gelap / Mode terang** di sidebar untuk mengganti tampilan.

### Contoh pertanyaan

- HP saya dicuri, pelakunya bisa dihukum apa?
- Apa beda penipuan dan penggelapan?
- Apa hak saya kalau jadi tersangka?
- Apa isi Pasal 476 KUHP?
- Kejadiannya November 2025, hukum mana yang berlaku?

### Tips

- Sebut kejadian secara jelas (apa, kapan, bagaimana). Jawaban jadi lebih tepat.
- Sebut nomor pasal jika ingin membaca isi pasal tertentu.
- Chatbot hanya melayani **hukum pidana**. Pertanyaan perdata atau topik umum akan ditolak.

## Keterbatasan

- Basis pengetahuan hanya mencakup dokumen di atas. Undang-undang pidana khusus lain dan putusan pengadilan belum termasuk.
- Jawaban dibuat oleh model AI dan bisa keliru. Cocokkan dengan teks undang-undang