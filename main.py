import os, uuid, asyncio
from fastapi import FastAPI, UploadFile, Header, HTTPException
from fastapi.responses import FileResponse
import ai, model

app = FastAPI(title="REBEL Match Analyzer")
ACCESS = os.getenv("ACCESS_CODE", "")
JOBS = {}
MAX_MATCHES = 12


def check(code):
    if ACCESS and code != ACCESS:
        raise HTTPException(401, "Kode akses salah")


@app.get("/")
def index():
    return FileResponse("index.html")


@app.post("/api/analyze")
async def analyze(files: list[UploadFile], x_access_code: str = Header(default="")):
    check(x_access_code)
    imgs = []
    for f in files[:6]:
        data = await f.read()
        if len(data) > 5_000_000:
            raise HTTPException(413, "Satu gambar maksimal 5 MB")
        imgs.append((f.content_type or "image/jpeg", data))
    if not imgs:
        raise HTTPException(400, "Tidak ada gambar")
    if len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"status": "membaca screenshot...", "done": False, "results": []}
    asyncio.create_task(run(jid, imgs))
    return {"job_id": jid}


@app.get("/api/jobs/{jid}")
def job(jid: str, x_access_code: str = Header(default="")):
    check(x_access_code)
    if jid not in JOBS:
        raise HTTPException(404, "Job tidak ditemukan")
    return JOBS[jid]


async def run(jid, imgs):
    job = JOBS[jid]
    try:
        matches = (await ai.extract_matches(imgs))[:MAX_MATCHES]
        if not matches:
            job.update(status="Tidak ada pertandingan yang terbaca. Coba screenshot lebih tajam.", done=True)
            return
        sem, n, count = asyncio.Semaphore(3), len(matches), 0

        async def one(m):
            nonlocal count
            async with sem:
                try:
                    r = await ai.research(m)
                except Exception as e:
                    r = {"data_quality": "none", "notes": f"riset gagal: {e}"}
            count += 1
            job["status"] = f"riset {count}/{n} laga..."
            try:
                return model.analyze(m, r)
            except Exception as e:
                return {"home": m.get("home"), "away": m.get("away"), "league": m.get("league"),
                        "pick": None, "confidence": "-", "reason": f"error analisa: {e}", "alts": [], "odds": {}}

        job["results"] = await asyncio.gather(*[one(m) for m in matches])
        job.update(status="selesai", done=True)
    except Exception as e:
        job.update(status=f"error: {e}", done=True)
