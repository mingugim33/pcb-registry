"""시세 과거 데이터 채우기 (GitHub Actions에서 실행)
- FRED(미 연준 경제자료, 키 없음): 구리·주석 월평균(IMF), 원/달러·엔·위안·대만달러 일별 환율
- 세계은행 Pink Sheet: 금·은·구리·주석 월평균
결과: data/history/monthly.json, data/history/fx_daily.json
"""
import csv, io, json, re, sys, urllib.request, datetime as dt
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "data/history")
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 pcb-registry-history"}
log = []

def get(url, binary=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        b = r.read()
    return b if binary else b.decode("utf-8", "replace")

def fred(series, start):
    rows = csv.reader(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}")))
    next(rows)
    out = {}
    for d, v in rows:
        try: out[d] = float(v)
        except ValueError: pass
    return out

monthly = {"note": "월평균. 구리·주석 USD/톤, 금·은 USD/트로이온스, 환율 원/외화(엔은 100엔당)", "series": {}, "sources": {}}
# 1) FRED 금속 (IMF 월평균)
for key, sid, name in [("copper", "PCOPPUSDM", "구리"), ("tin", "PTINUSDM", "주석")]:
    try:
        s = fred(sid, "2010-01-01")
        monthly["series"][key] = {"name": name, "unit": "USD/톤", "data": {d[:7]: round(v, 2) for d, v in s.items()}}
        monthly["sources"][key] = f"FRED {sid} (IMF Primary Commodity Prices)"
        log.append(f"{name}: {len(s)}개월")
    except Exception as e:
        log.append(f"{name} 실패: {e}")

# 2) FRED 환율 일별 → 원화 환산
fx = {}
try:
    kr = fred("DEXKOUS", "2015-01-01")          # 원/달러
    jp = fred("DEXJPUS", "2015-01-01")          # 엔/달러
    cn = fred("DEXCHUS", "2015-01-01")          # 위안/달러
    tw = fred("DEXTAUS", "2015-01-01")          # 대만달러/달러
    for d, k in kr.items():
        row = {"USD": round(k, 2)}
        if d in jp: row["JPY100"] = round(k / jp[d] * 100, 2)
        if d in cn: row["CNY"] = round(k / cn[d], 2)
        if d in tw: row["TWD"] = round(k / tw[d], 2)
        fx[d] = row
    (OUT / "fx_daily.json").write_text(json.dumps({"note": "원화 기준 일별 환율(뉴욕 정오 기준, FRED). USD=원/달러, JPY100=원/100엔, CNY=원/위안, TWD=원/대만달러",
        "source": "FRED DEXKOUS, DEXJPUS, DEXCHUS, DEXTAUS", "data": fx}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log.append(f"환율 일별: {len(fx)}일")
    # 월평균
    acc = {}
    for d, row in fx.items():
        for c, v in row.items(): acc.setdefault(c, {}).setdefault(d[:7], []).append(v)
    for c, m in acc.items():
        monthly["series"]["fx_" + c] = {"name": {"USD": "원/달러", "JPY100": "원/100엔", "CNY": "원/위안", "TWD": "원/대만달러"}[c], "unit": "원",
                                        "data": {k: round(sum(v) / len(v), 2) for k, v in m.items()}}
    monthly["sources"]["fx"] = "FRED 일별 환율의 월평균"
except Exception as e:
    log.append(f"환율 실패: {e}")

# 3) 세계은행 Pink Sheet (금·은, 구리·주석 보완)
try:
    page = get("https://www.worldbank.org/en/research/commodity-markets")
    m = re.search(r'https?://[^"\']+CMO-Historical-Data-Monthly\.xlsx', page)
    if not m: raise RuntimeError("엑셀 링크를 못 찾음")
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(get(m.group(0), True)), read_only=True, data_only=True)
    ws = wb["Monthly Prices"]
    rows = list(ws.iter_rows(values_only=True))
    hdr_i = next(i for i, r in enumerate(rows) if r and any(isinstance(c, str) and "Copper" in c for c in r))
    hdr = [str(c or "") for c in rows[hdr_i]]
    want = {"gold": ("Gold", "금", "USD/트로이온스"), "silver": ("Silver", "은", "USD/트로이온스"),
            "copper_wb": ("Copper", "구리(세계은행)", "USD/톤"), "tin_wb": ("Tin", "주석(세계은행)", "USD/톤")}
    for key, (col, name, unit) in want.items():
        j = next(i for i, h in enumerate(hdr) if h.strip().startswith(col))
        data = {}
        for r in rows[hdr_i + 1:]:
            p = str(r[0] or "")
            mm = re.match(r"(\d{4})M(\d{2})", p)
            if mm and isinstance(r[j], (int, float)) and int(mm.group(1)) >= 2010:
                data[f"{mm.group(1)}-{mm.group(2)}"] = round(float(r[j]), 2)
        monthly["series"][key] = {"name": name, "unit": unit, "data": data}
        log.append(f"{name}: {len(data)}개월")
    monthly["sources"]["worldbank"] = "World Bank Commodity Price Data (Pink Sheet) " + m.group(0)
except Exception as e:
    log.append(f"세계은행 실패: {e}")

# 4) 코스피·코스닥 일별 종가 (2016년~) — 네이버 차트 → 실패 시 야후 파이낸스
IDX_START = "2016-01-01"

def naver_index(symbol):
    xml = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={symbol}&timeframe=day&count=3500&requestType=0", True).decode("euc-kr", "replace")
    out = {}
    for d in re.findall(r'data="([^"]+)"', xml):
        p = d.split("|")
        if len(p) >= 5 and re.fullmatch(r"\d{8}", p[0]):
            out[f"{p[0][:4]}-{p[0][4:6]}-{p[0][6:8]}"] = round(float(p[4]), 2)
    return out

def yahoo_index(ticker):
    p1 = int(dt.datetime(2016, 1, 1).timestamp())
    p2 = int(dt.datetime.utcnow().timestamp()) + 86400
    j = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(ticker)}?period1={p1}&period2={p2}&interval=1d"))
    r = j["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 32400)
    out = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is not None:
            out[dt.datetime.utcfromtimestamp(t + off).strftime("%Y-%m-%d")] = round(float(c), 2)
    return out

idx = {}
for key, nsym, ysym, name in [("kospi", "KOSPI", "^KS11", "코스피"), ("kosdaq", "KOSDAQ", "^KQ11", "코스닥")]:
    s, src = {}, ""
    for fn, arg, label in [(naver_index, nsym, "네이버"), (yahoo_index, ysym, "야후")]:
        try:
            kst = dt.datetime.utcnow() + dt.timedelta(hours=9)
            cut = kst.strftime("%Y-%m-%d") if kst.hour * 60 + kst.minute >= 15 * 60 + 40 else (kst - dt.timedelta(days=1)).strftime("%Y-%m-%d")
            s = {d: v for d, v in fn(arg).items() if IDX_START <= d <= cut}  # 장 마감 전 당일 값(장중)은 빼기
            if len(s) > 1000:
                src = label
                break
            log.append(f"{name} {label}: 데이터 부족({len(s)}일)")
        except Exception as e:
            log.append(f"{name} {label} 실패: {e}")
    if not src:
        continue
    for d, v in s.items():
        idx.setdefault(d, {})[key] = v
    acc = {}
    for d, v in s.items():
        acc.setdefault(d[:7], []).append(v)
    monthly["series"][key] = {"name": name, "unit": "pt", "data": {m: round(sum(v) / len(v), 2) for m, v in acc.items()}}
    monthly["sources"][key] = f"{src} 일별 종가의 월평균"
    log.append(f"{name}: {len(s)}일 ({src}, {min(s)}~{max(s)})")
if idx:
    (OUT / "index_daily.json").write_text(json.dumps({"note": "코스피·코스닥 일별 종가(pt). 2016년부터.", "source": "네이버 금융 차트(실패 시 야후 파이낸스)",
        "updated": dt.datetime.utcnow().strftime("%Y-%m-%d"), "data": dict(sorted(idx.items()))}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

monthly["updated"] = dt.datetime.utcnow().strftime("%Y-%m-%d")
(OUT / "monthly.json").write_text(json.dumps(monthly, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("\n".join(log))
if not monthly["series"]:
    sys.exit(1)
