"""브리핑 메일 HTML 만들기 (회사 메일에서도 서식이 유지되도록 table + 인라인 스타일만 사용)
사용: python3 tools/brief/mail_html.py <브리핑.json> <출력.html> [--chart]
- 브리핑.json: data/briefings.json에 넣는 것과 같은 형식의 객체 하나
- --chart: 코스피·코스닥 그래프(cid:att0, 첫 번째 inline 첨부)를 지표 아래에 넣기
디자인: 흰 바탕, 박스 없음, 가는 구분선, 맑은 고딕 15px
"""
import datetime as dt
import html
import json
import sys

b = json.load(open(sys.argv[1], encoding="utf-8"))
out = sys.argv[2]
chart = "--chart" in sys.argv
D = b["date"]
SITE = "https://mingugim33.github.io/pcb-registry/"
e = html.escape
INK, SUB, LINE, ACC, LINK = "#222222", "#6b6b6b", "#e5e5e5", "#990f3d", "#0b5c8a"
FONT = "font-family:'맑은 고딕','Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',sans-serif;"
wd = "월화수목금토일"[dt.date.fromisoformat(D).weekday()]


def td(text, size=15, color=INK, extra=""):
    return f'<tr><td style="{FONT}font-size:{size}px;line-height:1.7;color:{color};{extra}">{text}</td></tr>'


def heading(text):
    return (f'<tr><td style="padding:30px 0 8px 0;border-bottom:1px solid {INK};{FONT}font-size:17px;'
            f'font-weight:bold;color:{INK}">{text}</td></tr>')


def col(ch):
    return "#c62828" if ch.startswith("+") else ("#1565c0" if ch[:1] in "-−" and ch != "-" else INK)


o = [f'<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
     f'<body style="margin:0;padding:0;background:#ffffff" bgcolor="#ffffff">'
     f'<table width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#ffffff"><tr><td align="center" style="padding:20px 16px">'
     f'<table width="620" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:620px">']
# 머리
o.append(td(f'PCB·디스플레이 브리핑 &nbsp;|&nbsp; {D} ({wd})', 13, SUB))
o.append(td(e(b["title"]), 21, INK, "font-weight:bold;line-height:1.45;padding:6px 0 4px 0"))
# 핵심 3줄
o.append(heading("오늘의 핵심 3줄"))
for i, t in enumerate(b["top3"], 1):
    o.append(td(f'<b style="color:{ACC}">{i}</b>&nbsp;&nbsp;{e(t)}', 15, INK, "padding:10px 0 0 0"))
# 지표
o.append(heading("단가 영향 지표"))
rows = "".join(
    f'<tr>'
    f'<td style="padding:10px 8px 10px 0;border-bottom:1px solid {LINE};{FONT}font-size:14px;color:{INK}">{e(i["name"])}<br><span style="font-size:12px;color:{SUB}">{e(i["unit"])}</span></td>'
    f'<td align="right" style="padding:10px 8px;border-bottom:1px solid {LINE};{FONT}font-size:14px;color:{INK};white-space:nowrap">{e(i["value"])}<br><span style="font-size:12px;color:{SUB}">1주 전 {e(i["prev"])}</span></td>'
    f'<td align="right" style="padding:10px 0 10px 8px;border-bottom:1px solid {LINE};{FONT}font-size:15px;font-weight:bold;color:{col(i["change"])};white-space:nowrap">{e(i["change"])}</td>'
    f'</tr>' for i in b["indicators"])
o.append(f'<tr><td><table width="100%" cellpadding="0" cellspacing="0" border="0">{rows}</table></td></tr>')
src = " · ".join(
    (f'{e(i["name"].split(" (")[0])} {e(i["asof"])}, <a href="{e(i["url"])}" style="color:{SUB}">{e(i["src"])}</a>' if i.get("url")
     else f'{e(i["name"].split(" (")[0])} {e(i["asof"])}, {e(i["src"])}') for i in b["indicators"])
o.append(td(src, 12, SUB, "padding:8px 0 0 0;line-height:1.6"))
o.append(td(f'<b style="color:{ACC}">단가 관점</b>&nbsp;&nbsp;{e(b["priceView"])}', 15, INK, "padding:12px 0 0 0"))
# 지수 그래프
if chart:
    o.append(heading("코스피·코스닥 1년 추이"))
    o.append(f'<tr><td style="padding:12px 0 0 0"><img src="cid:att0" width="560" alt="코스피·코스닥 최근 1년 추이" '
             f'style="display:block;width:100%;max-width:560px;height:auto;border:0"></td></tr>')
    o.append(td(f'10년 추이는 <a href="{SITE}#market" style="color:{LINK}">사이트 시세 탭</a>에서 볼 수 있어요.', 13, SUB, "padding:6px 0 0 0"))
# 섹션
for n, s in zip("①②③④", b["sections"]):
    o.append(heading(f"{n} {e(s['name'])}"))
    if not s["items"]:
        o.append(td("특이사항 없음", 14, SUB, "padding:12px 0 0 0"))
    for k, it in enumerate(s["items"]):
        sep = "" if k == 0 else f"border-top:1px solid {LINE};"
        t = (f'<a href="{e(it["url"])}" style="color:{INK};text-decoration:none">{e(it["title"])}</a>' if it.get("url") else e(it["title"]))
        o.append(f'<tr><td style="padding:16px 0 0 0;{sep}">'
                 f'<table width="100%" cellpadding="0" cellspacing="0" border="0">'
                 + td(t, 16, INK, "font-weight:bold;line-height:1.5")
                 + td(f'{e(it["src"])} · {e(it["date"])}', 12, SUB, "padding:2px 0 6px 0")
                 + td(e(it["summary"]), 15, INK)
                 + td(f'<b style="color:{ACC}">조달 관점</b>&nbsp;&nbsp;{e(it["view"])}', 15, INK, "padding:6px 0 16px 0")
                 + '</table></td></tr>')
# 용어
o.append(heading(f"⑤ 오늘의 용어 &nbsp;·&nbsp; {e(b['term']['name'])}"))
o.append(td(e(b["term"]["text"]), 15, INK, "padding:12px 0 0 0"))
# 꼬리
o.append(f'<tr><td style="padding:30px 0 0 0;border-bottom:1px solid {LINE}"></td></tr>')
o.append(td(f'사이트에서 보기: <a href="{SITE}#brief-{D}" style="color:{LINK}">{SITE}#brief-{D}</a>', 13, SUB, "padding:12px 0 0 0"))
o.append('</table></td></tr></table></body></html>')
open(out, "w", encoding="utf-8").write("".join(o))
print("ok", out)
