"""My AI용 코스피·코스닥 장기 추이 요약을 data/daily.json에 넣기 (약 2KB)
사용: python3 tools/brief/index_summary.py <저장소 폴더>
- data/history/index_daily.json(일별 종가, GitHub Actions가 평일 07:17 갱신)을 읽어
  daily.json의 "indexHistory" 키를 만들거나 바꿉니다. 다른 키는 건드리지 않습니다.
"""
import json, sys, datetime as dt
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
src = json.loads((root / "data/history/index_daily.json").read_text(encoding="utf-8"))["data"]
# 아침 요약 기록(data/history/daily.json: 키 날짜의 전 영업일 종가)으로 최근 며칠 보완
try:
    for k0, v in json.loads((root / "data/history/daily.json").read_text(encoding="utf-8"))["data"].items():
        d = dt.date.fromisoformat(k0) - dt.timedelta(days=1)
        while d.weekday() >= 5:
            d -= dt.timedelta(days=1)
        d = d.isoformat()
        if d not in src and v.get("kospi") and v.get("kosdaq"):
            src[d] = {"kospi": float(v["kospi"]), "kosdaq": float(v["kosdaq"])}
except Exception:
    pass
days = sorted(src)
last = days[-1]
KEYS = ("kospi", "kosdaq")


def on_or_before(date):
    """date(YYYY-MM-DD) 이전 가장 가까운 거래일."""
    c = [d for d in days if d <= date]
    return c[-1] if c else None


def pct(a, b):
    return f"{(a - b) / b * 100:+.1f}%"


# 연도별 마지막 거래일 종가 (올해는 최근 종가)
year_end = []
for y in sorted({d[:4] for d in days}):
    d = on_or_before(f"{y}-12-31")
    row = {"year": y, "date": d}
    row.update({k: src[d][k] for k in KEYS if k in src[d]})
    year_end.append(row)

# 기간별 변화율 (최근 종가 기준)
ld = dt.date.fromisoformat(last)
changes = {}
for label, years in [("1년", 1), ("3년", 3), ("5년", 5), ("10년", 10)]:
    base = on_or_before(ld.replace(year=ld.year - years).isoformat())
    if base:
        changes[label] = {"base": base, **{k: pct(src[last][k], src[base][k]) for k in KEYS if k in src[last] and k in src[base]}}

# 최근 12개월 월평균 (이번 달은 진행 중)
months = sorted({d[:7] for d in days})[-12:]
monthly = []
for m in months:
    row = {"month": m + (" (진행 중)" if m == last[:7] else "")}
    for k in KEYS:
        v = [src[d][k] for d in days if d.startswith(m) and k in src[d]]
        if v:
            row[k] = round(sum(v) / len(v), 2)
    monthly.append(row)

# 10년 최고·최저
hi_lo = {}
for k in KEYS:
    s = [(src[d][k], d) for d in days if k in src[d]]
    hi_lo[k] = {"high": {"value": max(s)[0], "date": max(s)[1]}, "low": {"value": min(s)[0], "date": min(s)[1]}}

block = {
    "note": "코스피·코스닥 장기 추이(단위 pt). latest=최근 종가, changes=최근 종가의 기간별 등락률, yearEnd=연도별 마지막 거래일 종가(올해는 최근 종가), monthly=최근 12개월 월평균, highLow=2016년 이후 최고·최저 종가. 그날 시세는 markets를 보세요.",
    "asof": last,
    "latest": {k: src[last][k] for k in KEYS if k in src[last]},
    "changes": changes,
    "yearEnd": year_end,
    "monthly": monthly,
    "highLow": hi_lo,
    "src": "네이버 금융 일별 종가 (https://mingugim33.github.io/pcb-registry/data/history/index_daily.json), 차트: https://mingugim33.github.io/pcb-registry/#market",
}

p = root / "data/daily.json"
daily = json.loads(p.read_text(encoding="utf-8"))
out = {}
for k, v in daily.items():  # markets 바로 뒤에 넣기
    if k == "indexHistory":
        continue
    out[k] = v
    if k == "markets":
        out["indexHistory"] = block
if "indexHistory" not in out:
    out["indexHistory"] = block
p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("ok", last, len(json.dumps(block, ensure_ascii=False).encode()), "bytes")
