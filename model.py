"""Model Poisson + pemilihan pick. Murni Python, tanpa library tambahan."""
import math

MAXG = 10
MIN_EV = 0.02  # pick hanya keluar jika model unggul >= 2% dari harga bandar
W = {"good": 0.35, "limited": 0.15, "none": 0.0}  # bobot data riset vs odds


def devig(odds):
    inv = [1 / o for o in odds]
    s = sum(inv)
    return [x / s for x in inv]


def _pois(lam):
    p = [math.exp(-lam)]
    for k in range(1, MAXG + 1):
        p.append(p[-1] * lam / k)
    return p


def _dists(lh, la):
    ph, pa = _pois(lh), _pois(la)
    diff, tot = {}, {}
    for i in range(MAXG + 1):
        for j in range(MAXG + 1):
            p = ph[i] * pa[j]
            diff[i - j] = diff.get(i - j, 0) + p
            tot[i + j] = tot.get(i + j, 0) + p
    return diff, tot


def _split(off):
    return [off] if abs(off * 2 - round(off * 2)) < 1e-9 else [off - 0.25, off + 0.25]


def _settle(dist, sign, offset):
    """Return (menang, push, kalah) untuk seleksi dengan x = sign*v + offset."""
    w = p = l = 0.0
    parts = _split(offset)
    for off in parts:
        for v, pr in dist.items():
            x = sign * v + off
            if x > 1e-9:
                w += pr
            elif x < -1e-9:
                l += pr
            else:
                p += pr
    n = len(parts)
    return w / n, p / n, l / n


def _ev(w, l, odds):
    return w * (odds - 1) - l


def fit_market(p3, p_over, line):
    """Cari rata-rata gol (home, away) yang cocok dengan 1X2 dan O/U pasar."""
    best, steps = (9e9, 1.3, 1.1), [i / 10 for i in range(2, 41)]
    for lh in steps:
        for la in steps:
            d, t = _dists(lh, la)
            ph = sum(v for k, v in d.items() if k > 0)
            pd = d.get(0, 0)
            w, _, l = _settle(t, 1, -line)
            po = w / (w + l) if (w + l) > 0 else 0.5
            err = (ph - p3[0]) ** 2 + (pd - p3[1]) ** 2 + (1 - ph - pd - p3[2]) ** 2 + (po - p_over) ** 2
            if err < best[0]:
                best = (err, lh, la)
    return best[1], best[2]


def _num(v):
    return None if v is None else float(v)


def _fmt(x):
    return f"{x:+g}"


def analyze(m, r):
    r = r or {}
    q = r.get("data_quality") or "none"
    if q not in W:
        q = "none"
    out = {
        "league": m.get("league"), "home": m.get("home"), "away": m.get("away"),
        "odds": {k: m.get(k) for k in ("x12", "hdp", "ou")},
        "data_quality": q, "notes": r.get("notes"), "sources": (r.get("sources") or [])[:4],
        "pick": None, "confidence": "-", "reason": "", "alts": [], "xg": None,
    }
    try:
        x, ou = m["x12"], m["ou"]
        o3 = [float(x["home"]), float(x["draw"]), float(x["away"])]
        L, oo, uo = float(ou["line"]), float(ou["over_odds"]), float(ou["under_odds"])
    except (KeyError, TypeError, ValueError):
        out["reason"] = "Odds 1X2 atau O/U tidak terbaca lengkap, laga dilewati."
        return out

    lh, la = fit_market(devig(o3), devig([oo, uo])[0], L)
    if q != "none":
        try:
            hf, ha, af, aa = [float(r[k]) for k in ("home_for", "home_against", "away_for", "away_against")]
            w = W[q]
            clip = lambda v: min(1.1, max(0.8, float(v or 1)))
            lh = ((1 - w) * lh + w * (hf + aa) / 2) * clip(r.get("home_adj"))
            la = ((1 - w) * la + w * (af + ha) / 2) * clip(r.get("away_adj"))
        except (KeyError, TypeError, ValueError):
            q = out["data_quality"] = "none"
    out["xg"] = [round(lh, 2), round(la, 2)]
    if q == "none":
        out["reason"] = "Data riset tidak cukup. SKIP (tidak mau menebak)."
        return out

    diff, tot = _dists(lh, la)
    ph = sum(v for k, v in diff.items() if k > 0)
    pa = sum(v for k, v in diff.items() if k < 0)
    H, A = m["home"], m["away"]
    cands = [
        (f"Menang {H} @{o3[0]}", o3[0] * ph - 1, ph),
        (f"Menang {A} @{o3[2]}", o3[2] * pa - 1, pa),
    ]
    w_, _, l_ = _settle(tot, 1, -L)
    cands.append((f"Over {L:g} @{oo}", _ev(w_, l_, oo), w_))
    w_, _, l_ = _settle(tot, -1, L)
    cands.append((f"Under {L:g} @{uo}", _ev(w_, l_, uo), w_))
    h = m.get("hdp") or {}
    try:
        hl, ho, ao = float(h["line"]), float(h["home_odds"]), float(h["away_odds"])
        w_, _, l_ = _settle(diff, 1, hl)
        cands.append((f"Handicap {H} {_fmt(hl)} @{ho}", _ev(w_, l_, ho), w_))
        w_, _, l_ = _settle(diff, -1, -hl)
        cands.append((f"Handicap {A} {_fmt(-hl)} @{ao}", _ev(w_, l_, ao), w_))
    except (KeyError, TypeError, ValueError):
        pass

    cands.sort(key=lambda c: c[1], reverse=True)
    out["alts"] = [{"label": c[0], "ev": round(c[1], 3)} for c in cands[:3]]
    label, ev, pw = cands[0]
    if ev < MIN_EV:
        out["reason"] = f"SKIP: tidak ada market yang unggul dari harga bandar (terbaik {ev:+.1%})."
        return out
    out["pick"] = label
    out["confidence"] = "tinggi" if (ev >= 0.08 and q == "good") else "sedang" if ev >= 0.04 else "rendah"
    out["reason"] = f"Model memperkirakan {lh:.2f}-{la:.2f} gol; peluang pick {pw:.0%}, selisih nilai {ev:+.1%} dari harga bandar."
    return out
