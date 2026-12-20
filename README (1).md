# REBEL Match Analyzer

Upload screenshot tabel odds, aplikasi membaca semua laga, riset data nyata di web (5-8 laga terakhir, cedera), lalu memilih **satu market terbaik per laga** (menang, handicap +/-, over, under) atau **SKIP** bila tidak ada keunggulan yang jelas.

## Cara kerja
1. Claude (vision) membaca tim, 1X2, handicap, dan O/U dari screenshot.
2. Claude (web search) mencari statistik nyata tiap tim. Jika data tidak ditemukan, laga di-SKIP, bukan ditebak.
3. `model.py` memakai model Poisson: odds pasar digabung dengan data riset, lalu dibandingkan dengan harga bandar.
4. Market dengan selisih nilai terbesar (minimal 2%) jadi pick. Hasil: tabel semua laga dengan alasan, keyakinan, dan odds yang terbaca (cek manual jika perlu).

## Pasang tanpa Termux (cukup dari HP)
1. GitHub: buat repo baru, lalu **Add file > Upload files**, pilih semua file di folder ini (tanpa subfolder), **Commit**.
2. Buka render.com, login dengan GitHub, **New > Web Service**, pilih repo ini.
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
3. Di **Environment** isi:
   - `ANTHROPIC_API_KEY` = API key dari console.anthropic.com
   - `ACCESS_CODE` = kode rahasia buatan Anda (agar orang lain tidak memakai kuota API Anda)
4. Deploy, buka URL Render, masukkan kode akses, upload screenshot.

## Catatan
- Tiap analisa memakai API (baca gambar + web search per laga), jadi ada biaya per pemakaian. Maksimal 12 laga dan 6 gambar per analisa.
- Free plan Render tidur saat sepi, request pertama bisa lambat.
- Screenshot yang tajam (2-3 laga per gambar) memberi hasil baca odds paling akurat.
- Ini alat bantu analisa, bukan jaminan hasil. Odds bandar sudah memuat banyak informasi, jadi banyak laga akan berstatus SKIP, dan itu disengaja.
