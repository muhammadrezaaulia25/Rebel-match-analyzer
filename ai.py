"""Baca screenshot + riset web lewat Claude API."""
import os, json, base64
from datetime import date
from anthropic import AsyncAnthropic

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
_c = None


def client():
    global _c
    if _c is None:
        _c = AsyncAnthropic()  # membaca ANTHROPIC_API_KEY
    return _c


def _parse(text, key):
    dec = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = dec.raw_decode(text[i:])
            except ValueError:
                continue
            if isinstance(obj, dict) and key in obj:
                return obj
    return None


def _text(r):
    return "".join(b.text for b in r.content if b.type == "text")


EXTRACT = """Ini screenshot tabel odds sepak bola dari situs bandar. Baca SEMUA pertandingan yang terlihat jelas.
Jawab HANYA JSON: {"matches":[{"league":str,"home":str,"away":str,
"x12":{"home":num,"draw":num,"away":num},
"hdp":{"line":num,"home_odds":num,"away_odds":num},
"ou":{"line":num,"over_odds":num,"under_odds":num}}]}
Aturan: pakai kolom FULL TIME saja (bukan First Half). Tuan rumah = baris atas.
Garis HDP dari sudut pandang tuan rumah: garis tertulis di baris atas (mis. 0:1/4) berarti tuan rumah memberi -> negatif (-0.25);
garis di baris bawah (mis. 1/4:0) berarti tuan rumah menerima -> positif (+0.25); 0:0 = 0. Pecahan: 1/4=0.25, 1/2=0.5, 3/4=0.75, "1 3/4"=1.75.
Garis O/U: "2 1/2"=2.5, "3 1/4"=3.25, "3"=3. Odds desimal.
Jika suatu angka tidak terbaca jelas, isi null. Jangan menebak angka."""

RESEARCH = """Hari ini {today}. Riset pertandingan: {home} vs {away} ({league}).
Cari di web data NYATA: 5-8 laga resmi terakhir tiap tim (gol dicetak dan kebobolan), cedera/skorsing pemain kunci, kondisi kompetisi.
Jawab HANYA JSON: {"home_for":num,"home_against":num,"away_for":num,"away_against":num (semua rata-rata gol per laga),
"n_home":int,"n_away":int (jumlah laga yang dihitung),
"home_adj":num,"away_adj":num (0.8-1.1; 1.0 jika tidak ada cedera/faktor penting),
"notes":"ringkasan 1-2 kalimat bahasa Indonesia",
"data_quality":"good|limited|none","sources":[url]}
good = minimal 5 laga tiap tim dari sumber jelas; limited = data sedikit; none = tidak ditemukan.
JANGAN mengarang angka. Jika tidak ketemu, isi null dan data_quality none."""


async def extract_matches(images):
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(d).decode()}}
        for mt, d in images
    ]
    content.append({"type": "text", "text": EXTRACT})
    r = await client().messages.create(model=MODEL, max_tokens=4000, messages=[{"role": "user", "content": content}])
    obj = _parse(_text(r), "matches")
    return obj["matches"] if obj else []


async def research(m):
    p = (RESEARCH.replace("{today}", date.today().isoformat())
         .replace("{home}", str(m.get("home"))).replace("{away}", str(m.get("away")))
         .replace("{league}", str(m.get("league"))))
    r = await client().messages.create(
        model=MODEL, max_tokens=3000,
        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 6}],
        messages=[{"role": "user", "content": p}],
    )
    return _parse(_text(r), "data_quality") or {"data_quality": "none", "notes": "riset tidak menghasilkan data"}
