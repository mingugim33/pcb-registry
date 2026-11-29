import json, pathlib, sys, datetime
repo = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
L = json.loads((repo/"data/companies.json").read_text(encoding="utf8"))
for c in L:
    p = repo/"data/profiles"/(c["id"]+".json")
    if p.exists(): c["profile"] = json.loads(p.read_text(encoding="utf8"))
B = json.loads((repo/"data/briefings.json").read_text(encoding="utf8"))
S = json.loads((repo/"data/lessons.json").read_text(encoding="utf8"))
B = sorted(B, key=lambda b: b["date"], reverse=True)[:30]
d = {"synced": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
     "companies": sorted(L, key=lambda c: c.get("order", 999)), "briefings": B, "lessons": S}
out.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
print(out.stat().st_size, "bytes,", sum(1 for c in L if "profile" in c), "profiles")
