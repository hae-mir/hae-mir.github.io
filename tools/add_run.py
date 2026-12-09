"""러닝 한 번을 러닝 일지 글로 만들고 data/running.json을 갱신한다.

사용: python tools/add_run.py run.json              (일지 글 + 데이터)
      python tools/add_run.py run.json --data-only  (데이터만: 러닝 페이지 통계·달력·분석 칸)

run.json 형식(예약 작업이 COROS 데이터로 채운다):
{
  "date": "2026-12-09",            # 한국 시간 날짜
  "start": "11:22",                # 시작 시각(선택)
  "distance_km": 5.01, "time_s": 1595, "avg_hr": 163, "max_hr": 180,
  "cadence": 188, "stride_cm": 100, "power_w": 200, "elev_gain_m": 4,
  "effort_pace_s": 320, "best_km_s": 301, "training_load": 68,
  "aerobic_te": 2.3, "anaerobic_te": 1.4, "focus": "템포", "rpe": "어려움",
  "kind": "도로",                   # 도로 / 트랙 / 실내
  "laps": [{"km": 1, "pace_s": 334, "hr": 146, "cadence": 180}, ...],
  "minutes": [{"t": 1, "pace_s": 346, "hr": 136, "cadence": 182, "gct": 249, "vratio": 9.3}, ...],  # 선택
  "compare": [{"date": "12.3", "pace_s": 309, "hr": 168, "note": ""}, ...],  # 비슷한 거리 최근 기록(선택)
  "text": {"laps": "...", "hr": "...", "form": "...", "compare": "..."},     # 각 섹션에 붙일 문장(선택)
  "tags": ["5km"]
}
"""
import collections
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "content" / "posts" / "running"
DATA = ROOT / "data" / "running.json"
# COROS 앱의 심박 구간(정해찬 기준)
ZONES = [("리커버리", 0, 137), ("유산소 지구력", 138, 156), ("유산소 파워", 157, 164),
         ("젖산역치", 165, 176), ("무산소 지구력", 177, 183), ("무산소 파워", 184, 999)]


def pace(s):
    s = int(round(s))
    return f"{s // 60}'{s % 60:02d}\""


def clock(s):
    s = int(round(s))
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def line_svg(points, label, fmt, invert=False, color="var(--accent)"):
    """분 단위 값으로 단순한 꺾은선 SVG를 만든다. invert=True면 작은 값(빠른 페이스)이 위."""
    vals = [v for _, v in points if v]
    if len(vals) < 3:
        return ""
    W, H, L, R, T, B = 640, 180, 44, 10, 14, 26
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.15 or 1
    lo, hi = lo - pad, hi + pad
    tmax = max(t for t, _ in points)

    def x(t):
        return L + (W - L - R) * t / tmax

    def y(v):
        r = (v - lo) / (hi - lo)
        return T + (H - T - B) * (r if invert else 1 - r)
    d = " ".join(f"{'M' if i == 0 else 'L'}{x(t):.1f},{y(v):.1f}" for i, (t, v) in enumerate(points) if v)
    ticks = "".join(
        f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
        f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{fmt(v)}</text>'
        for v in (lo + (hi - lo) * k / 3 for k in (0.5, 1.5, 2.5)))
    xt = "".join(f'<text x="{x(t):.1f}" y="{H - 6}" text-anchor="middle">{t}분</text>'
                 for t in range(0, tmax + 1, max(5, (tmax // 5) // 5 * 5 or 5)))
    return (f'<figure class="runchart"><figcaption>{label}</figcaption>'
            f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">{ticks}{xt}'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"/></svg></figure>')


def zone_bars(minutes):
    if not minutes:
        return ""
    cnt = collections.Counter()
    for m in minutes:
        for name, a, b in ZONES:
            if a <= (m.get("hr") or 0) <= b:
                cnt[name] += 1
    total = sum(cnt.values()) or 1
    rows = "".join(
        f'<div class="zrow"><span>{name}</span><i style="width:{cnt[name] / total * 100:.0f}%"></i>'
        f'<b>{cnt[name] / total * 100:.0f}%</b></div>' for name, _, _ in ZONES if cnt[name])
    return f'<div class="zones">{rows}</div>'


def write_post(r):
    date = r["date"]
    slug_base = f"{date}-run"
    existing = sorted(POSTS.glob(f"{slug_base}*.md"))
    if existing and not r.get("suffix"):
        r["suffix"] = f"-{len(existing) + 1}"
    path = POSTS / f"{slug_base}{r.get('suffix', '')}.md"
    m, d = int(date[5:7]), int(date[8:10])
    km = r["distance_km"]
    avg = r["time_s"] / km
    title = r.get("title") or f"{m}월 {d}일 {km:.1f}km".replace(".0km", "km")
    facts = [("거리", f"{km:.2f}km"), ("시간", clock(r["time_s"])), ("평균 페이스", pace(avg))]
    if r.get("avg_hr"):
        facts.append(("평균 심박", str(r["avg_hr"])))
    if r.get("cadence"):
        facts.append(("케이던스", str(r["cadence"])))
    if r.get("rpe"):
        facts.append(("체감", r["rpe"]))
    t = r.get("text", {})
    out = ["---", f"title: {title}", f"tags: [{', '.join(r.get('tags', []))}]", "auto: true", "---", "",
           '<div class="runfacts">']
    out += [f"<div><span>{a}</span><b>{b}</b></div>" for a, b in facts]
    out += ["</div>", ""]
    meta = []
    if r.get("kind"):
        meta.append(r["kind"])
    if r.get("focus"):
        meta.append(f"훈련 초점 {r['focus']}")
    if r.get("training_load"):
        meta.append(f"훈련부하 {r['training_load']}")
    if r.get("aerobic_te"):
        meta.append(f"유산소 효과 {r['aerobic_te']} · 무산소 {r.get('anaerobic_te', '-')}")
    meta.append("시계 COROS APEX 4")
    out += [f'<p class="runmeta">{" · ".join(meta)}</p>', ""]

    mins = r.get("minutes") or []
    if mins:
        out += ["## 페이스와 심박", "",
                line_svg([(x["t"], x.get("pace_s")) for x in mins], "분당 평균 페이스", pace, invert=True),
                "",
                line_svg([(x["t"], x.get("hr")) for x in mins], "분당 평균 심박", lambda v: f"{v:.0f}",
                         color="var(--up)"),
                "", zone_bars(mins), ""]
        if t.get("hr"):
            out += [t["hr"], ""]

    if r.get("laps"):
        out += ["## 구간", "", "| km | 페이스 | 평균 심박 | 케이던스 |", "|---|---|---|---|"]
        out += [f"| {l['km']} | {pace(l['pace_s'])} | {l.get('hr', '–')} | {l.get('cadence', '–')} |" for l in r["laps"]]
        out += [""]
        if t.get("laps"):
            out += [t["laps"], ""]

    if mins and any(x.get("gct") for x in mins):
        out += ["## 러닝 폼", ""]
        out += [line_svg([(x["t"], x.get("gct")) for x in mins], "지면 접촉 시간(ms)", lambda v: f"{v:.0f}",
                         color="var(--greed)"), ""]
        if t.get("form"):
            out += [t["form"], ""]

    if r.get("compare"):
        out += ["## 최근 비슷한 거리와 비교", "",
                "심장이 한 번 뛸 때 몇 m를 갔는지로 비교했다. 숫자가 클수록 같은 심박에서 더 빨리 달린 것.", "",
                "| 날짜 | 페이스 | 평균 심박 | 심박 1회당 거리 |", "|---|---|---|---|"]
        rows = [{"date": f"{m}.{d}", "pace_s": avg, "hr": r.get("avg_hr"), "note": "", "me": True}] + r["compare"]
        for c in rows:
            if not c.get("hr"):
                continue
            per = 60000 / c["pace_s"] / c["hr"]
            v = f"**{per:.2f}m**" if c.get("me") else f"{per:.2f}m"
            note = f" ({c['note']})" if c.get("note") else ""
            out.append(f"| {c['date']}{note} | {pace(c['pace_s'])} | {c['hr']} | {v} |")
        out += [""]
        if t.get("compare"):
            out += [t["compare"], ""]
    path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    return path


def update_data(r):
    R = json.loads(DATA.read_text(encoding="utf-8"))
    date, km, sec = r["date"], round(r["distance_km"], 2), int(r["time_s"])
    run = {"date": date, "km": km, "time": clock(sec), "pace": pace(sec / km)}
    if not any(x["date"] == date and abs(x["km"] - km) < 0.05 for x in R["runs"]):
        R["runs"] = sorted(R["runs"] + [run], key=lambda x: x["date"], reverse=True)[:12]
        month = date[:7]
        mrow = next((m for m in R["monthly"] if m["month"] == month), None)
        if not mrow:
            mrow = {"month": month, "runs": 0, "km": 0.0}
            R["monthly"].append(mrow)
            R["monthly"] = R["monthly"][-12:]
        mrow["runs"] += 1
        mrow["km"] = round(mrow["km"] + km, 1)
        today = dt.date.fromisoformat(date)
        for m in R["monthly"]:
            m.pop("partial", None)
        mrow["partial"] = True
        year = next((y for y in R.get("years", []) if y["year"] == today.year), None)
        if year:
            year["runs"] += 1
            year["km"] = round(year["km"] + km, 1)
            year["longest"] = max(year.get("longest", 0), km)
            h, mi, se = (int(x) for x in year["time"].split(":"))
            tot = h * 3600 + mi * 60 + se + sec
            year["time"] = f"{tot // 3600}:{tot % 3600 // 60:02d}:{tot % 60:02d}"
            year["pace"] = pace(tot / year["km"])
        cut = (today - dt.timedelta(days=56)).isoformat()
        R["runDates"] = sorted({d for d in R.get("runDates", []) + [date] if d >= cut})
    # 러닝 분석 칸용 기록: 러닝마다 날짜·거리·시간·평균 심박 (위치는 넣지 않음)
    log = R.setdefault("log", [])
    if not any(x["date"] == date and abs(x["km"] - km) < 0.05 and abs(x["s"] - sec) < 60 for x in log):
        log.append({"date": date, "km": km, "s": sec, "hr": r.get("avg_hr")})
    cut120 = (dt.date.fromisoformat(date) - dt.timedelta(days=120)).isoformat()
    R["log"] = sorted((x for x in log if x["date"] >= cut120), key=lambda x: x["date"])
    days = R.setdefault("days", {})
    if not any(x["date"] == date and abs(x["km"] - km) < 0.05 for x in R["runs"][1:]) or date not in days:
        days[date] = round(days.get(date, 0) + km, 2)
    cut90 = (dt.date.fromisoformat(date) - dt.timedelta(days=100)).isoformat()
    R["days"] = dict(sorted((k, v) for k, v in days.items() if k >= cut90))
    # 달력 라벨: COROS Training Focus 영어 그대로. 하루 두 번이면 더 센 쪽
    rank = ["Recovery", "Base", "Aerobic Endurance", "Tempo", "Threshold", "Anaerobic", "Sprint", "Race"]
    ko = {"회복": "Recovery", "기초": "Base", "유산소": "Aerobic Endurance", "템포": "Tempo", "역치": "Threshold",
          "무산소": "Anaerobic", "스프린트": "Sprint", "대회": "Race"}
    focus = (r.get("focus") or "").strip()
    focus = ko.get(focus, next((x for x in rank if x.lower() == focus.lower()), focus))
    if focus.lower().startswith("anaerobic"):
        focus = "Anaerobic"
    kind = "Race" if "대회" in (r.get("kind") or "") else focus
    types = R.setdefault("types", {})
    if kind in rank and rank.index(kind) >= (rank.index(types[date]) if types.get(date) in rank else -1):
        types[date] = kind
    R["types"] = dict(sorted((k, v) for k, v in types.items() if k >= cut90))
    R["updated"] = date
    DATA.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    # python tools/add_run.py run.json              → 일지 글 작성 + 데이터 갱신
    # python tools/add_run.py run.json --data-only  → 글은 쓰지 않고 데이터(통계·달력·분석 log)만 갱신
    #   run.json에 date, distance_km, time_s, avg_hr만 있어도 된다. 이미 있는 러닝은 중복 없이 건너뛴다.
    r = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if "--data-only" in sys.argv[2:]:
        update_data(r)
        print("데이터만 갱신:", r["date"], r["distance_km"], "km")
    else:
        p = write_post(r)
        update_data(r)
        print("작성:", p.relative_to(ROOT))
