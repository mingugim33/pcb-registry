// 브리핑 메일용 코스피·코스닥 최근 1년 추이 PNG 만들기
// 사용: node tools/brief/index_chart.js data/history/index_daily.json data/history/daily.json 출력.png
// - index_daily.json: 일별 종가 (GitHub Actions가 평일 07:17 갱신)
// - daily.json: 아침 요약 시세(키 날짜의 전 영업일 종가) → 더 최근 값이 있으면 보완
const fs = require("fs");
const { chromium } = require("playwright");
const [, , idxPath, dailyPath, out] = process.argv;
const d = {};
try { Object.assign(d, JSON.parse(fs.readFileSync(idxPath, "utf8")).data || {}); } catch (e) {}
try {
  const prev = k => { const t = new Date(k + "T00:00:00Z"); do { t.setUTCDate(t.getUTCDate() - 1); } while ([0, 6].includes(t.getUTCDay())); return t.toISOString().slice(0, 10); };
  for (const [k0, v] of Object.entries(JSON.parse(fs.readFileSync(dailyPath, "utf8")).data || {})) {
    const k = prev(k0), o = {};
    if (v.kospi) o.kospi = v.kospi; if (v.kosdaq) o.kosdaq = v.kosdaq;
    if (Object.keys(o).length && !d[k]) d[k] = o;
  }
} catch (e) {}
const rows = Object.keys(d).sort().map(k => ({ d: k, ...d[k] }));
if (rows.length < 30) { console.error("데이터 부족"); process.exit(2); }
const last = rows[rows.length - 1].d, from = new Date(last); from.setFullYear(from.getFullYear() - 1);
const pts = rows.filter(x => x.d >= from.toISOString().slice(0, 10));
const fmt = v => v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function chart(key, name) {
  const p = pts.filter(x => x[key] != null), vs = p.map(x => x[key]);
  const mn = Math.min(...vs), mx = Math.max(...vs), W = 560, H = 150, P = 4;
  const X = i => P + i * (W - 2 * P) / (p.length - 1), Y = v => P + (H - 2 * P) * (1 - (v - mn) / ((mx - mn) || 1));
  const path = p.map((x, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(x[key]).toFixed(1)).join("");
  const ch = (vs[vs.length - 1] - vs[0]) / vs[0] * 100, col = ch >= 0 ? "#c62828" : "#1565c0";
  const months = []; let pm = ""; p.forEach((x, i) => { const m = x.d.slice(0, 7); if (m !== pm) { if (pm && (+m.slice(5)) % 3 === 1) months.push([i, m.slice(2).replace("-", ".")]); pm = m; } });
  return `<div class="c"><div class="h"><b>${name}</b> <span class="v">${fmt(vs[vs.length - 1])}</span> <span style="color:${col}">${ch >= 0 ? "+" : ""}${ch.toFixed(1)}% <small>1년</small></span></div>
  <svg width="${W}" height="${H + 18}">${months.map(([i, m]) => `<line x1="${X(i)}" x2="${X(i)}" y1="0" y2="${H}" stroke="#e8c4ba"/><text x="${X(i) + 3}" y="${H + 14}" font-size="11" fill="#5e5350">${m}</text>`).join("")}
  <path d="${path} L${X(p.length - 1)} ${H} L${X(0)} ${H}Z" fill="#990f3d" opacity=".08"/><path d="${path}" fill="none" stroke="#990f3d" stroke-width="1.6"/></svg>
  <div class="s">최고 ${fmt(mx)} · 최저 ${fmt(mn)}</div></div>`;
}
const html = `<html><head><meta charset="utf-8"><style>body{margin:0;background:#fff6f3;font:14px 'Noto Sans KR','Malgun Gothic',sans-serif;color:#1a1817}
.w{padding:14px 16px;width:560px}.t{font-size:12px;color:#5e5350;margin-bottom:6px}.c{margin-bottom:10px}.h{font-size:15px}.v{font-weight:800;font-size:18px;margin:0 4px}
small{color:#5e5350;font-size:11px}.s{font-size:12px;color:#5e5350}</style></head><body><div class="w" id="w">
<div class="t">코스피·코스닥 최근 1년 일별 종가 (${pts[0].d} ~ ${last})</div>${chart("kospi", "코스피")}${chart("kosdaq", "코스닥")}</div></body></html>`;
(async () => {
  const b = await chromium.launch(); const pg = await b.newPage({ deviceScaleFactor: 2 });
  await pg.setContent(html); await (await pg.$("#w")).screenshot({ path: out });
  await b.close(); console.log("ok", last, pts.length + "일");
})();
