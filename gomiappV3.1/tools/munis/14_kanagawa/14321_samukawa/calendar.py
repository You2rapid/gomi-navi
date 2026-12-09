"""神奈川県 寒川町（14321）：「寒川町ごみ分別収集日程表」（区域1〜4。PDF。文字）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

寒川町は町を4つの区域に分けて収集する（祝日も収集）。
  ・日程表 PDF（area<n>_R8_calender.pdf）は2ページ（4〜9月・10〜3月）に6か月ずつのカレンダーがあり、日付の数字の下に
    「可燃ごみ」「プラスチック製 容器包装」などの区分の文字がある。これを1日ずつ読む（read_pdf）。
  ・町のページ「ごみ分別収集日程表」の表（収集日程表.html）の曜日（「毎週 月・木」「毎月 第1・第3火」）から作った日と
    1日ずつくらべ、ちがう日は年末年始（12/26〜1/9 と、1月の第1週の代わりの日）だけであることを確かめる（read_rules・make_calendar）。
    年末年始の日程は町のページでは画像なので、カレンダーのとおりにする。
"""
import datetime as dt
import html as H
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))

SITE = "https://www.town.samukawa.kanagawa.jp"
PAGE = SITE + "/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/shushu/1393052843966.html"
PDF = SITE + "/material/files/group/13/area{n}_R8_calender.pdf"
AREAS = ["区域1", "区域2", "区域3", "区域4"]
NEED = ["収集日程表.html"] + [f"area{i}_R8_calender.pdf" for i in range(1, 5)]
CATS = ["もえる", "プラ", "不燃", "ペット", "古紙", "かん", "びん", "金属", "剪定"]
WORD = {"可燃ごみ": "もえる", "剪定枝・スプレーかん": "剪定", "不燃ごみ": "不燃", "プラスチック製容器包装": "プラ", "古紙": "古紙",
        "かん・段ボール": "かん", "びん・衣類布類": "びん", "ペットボトル": "ペット", "金属類・廃食用油・蛍光灯": "金属"}
WD = "月火水木金土日"
HEAD = "日月火水木金土"
# アプリに出す名前（町のページの見出し「区域1 （倉見・宮山の一部）」など）
NAME = {"区域1": "区域1（倉見・宮山の一部）", "区域2": "区域2（小動・小谷・宮山の一部・岡田の一部）",
        "区域3": "区域3（大蔵・岡田の一部・中瀬・一之宮の一部・大曲の一部）", "区域4": "区域4（一之宮の一部・大曲の一部・田端）"}
YOMI = {"区域1": "くいき1", "区域2": "くいき2", "区域3": "くいき3", "区域4": "くいき4"}


def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def read_rules(folder):
    """→ {区域: {区分: (曜日の文字, 第何週（None は毎週）)}}, {区域: 町名の説明}"""
    s = (Path(folder) / "収集日程表.html").read_text(encoding="utf-8")
    out, towns = {}, {}
    for tb in re.findall(r"<table.*?</table>", s, re.S):
        cap = norm(H.unescape(re.sub(r"<[^>]+>", "", re.search(r"<caption>(.*?)</caption>", tb, re.S)[1])))
        m = re.match(r"(区域\d)[（(](.*)[)）]$", cap)
        if not m:
            continue
        area, towns[area] = m[1], m[2]
        rules = out.setdefault(area, {})
        for tr in re.findall(r"<tr.*?</tr>", tb, re.S):
            c = [norm(H.unescape(re.sub(r"<[^>]+>", "", x))) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            c = [x for x in c if x and x != area]
            if len(c) != 2 or c[0] not in WORD:
                continue
            w = re.fullmatch(r"(毎週|毎月)(.+)曜日", c[1])
            if not w:
                raise ValueError(f"{area} {c[0]}：「{c[1]}」が読めません")
            if w[1] == "毎週":
                rules[WORD[c[0]]] = (w[2].replace("・", ""), None)
            else:
                mm = re.fullmatch(r"((?:第\d・?)+)([月火水木金土])", w[2])
                rules[WORD[c[0]]] = (mm[2], tuple(int(x) for x in re.findall(r"\d", mm[1])))
    if sorted(out) != AREAS or any(sorted(v) != sorted(CATS) for v in out.values()):
        raise ValueError(f"収集日程表の表が読めません：{ {k: sorted(v) for k, v in out.items()} }")
    return out, towns


def by_rule(rules, d):
    cs = []
    for c, (wds, nth) in rules.items():
        if WD[d.weekday()] in wds and (not nth or (d.day - 1) // 7 + 1 in nth):
            cs.append(c)
    return cs


def read_pdf(path, year):
    """→ {日付: [区分]}（カレンダーに書いてある区分）"""
    doc = pymupdf.open(path)
    out = {}
    if len(doc) != 2:
        raise ValueError(f"{path.name}：ページが {len(doc)} です（2 のはず）")
    for pi, months in enumerate([[(year, m) for m in range(4, 10)], [(year, 10), (year, 11), (year, 12), (year + 1, 1), (year + 1, 2), (year + 1, 3)]]):
        page = doc[pi]
        spans = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    t = norm(sp["text"])
                    if t:
                        x0, y0, x1, y1 = sp["bbox"]
                        spans.append((t, (x0 + x1) / 2, (y0 + y1) / 2, sp["size"]))
        heads = sorted([s for s in spans if s[0] == "日" and 8.5 < s[3] < 10], key=lambda s: (round(s[2] / 50), s[1]))
        if len(heads) != 6:
            raise ValueError(f"{path.name} {pi + 1}ページ：月の見出しが {len(heads)} です（6 のはず）")
        for k, h in enumerate(heads):
            y, m = months[k]
            cols = [h]
            for ch in HEAD[1:]:
                cand = [s for s in spans if s[0] == ch and abs(s[2] - h[2]) < 2 and s[1] > cols[-1][1]]
                cols.append(min(cand, key=lambda s: s[1]))
            cx = [c[1] for c in cols]
            half = (cx[2] - cx[1]) / 2   # 日曜の列はせまいので、ほかの列のはばの半分を使う
            x_lo, x_hi = cx[0] - half, cx[6] + half
            # 日付の数字。「24/31」は1つのマスに2つの日（同じ曜日。区分は両方の日に同じ）
            nums = [s for s in spans if re.fullmatch(r"\d+(?:/\d+)?", s[0]) and 8 < s[3] < 9 and x_lo < s[1] < x_hi and s[2] > h[2] + 3]
            nums = [s for s in nums if s[2] < h[2] + 270]
            rows = sorted({round(s[2]) for s in nums})
            keep = []
            for r in rows:   # 「23/30」の下の「30」は同じ行（行の間は約45）
                if not keep or r - keep[-1] > 25:
                    keep.append(r)
            rows = keep
            first = (dt.date(y, m, 1).weekday() + 1) % 7
            days = {}
            for s in nums:
                ci = min(range(7), key=lambda i: abs(cx[i] - s[1]))
                ri = max(i for i, r in enumerate(rows) if r <= s[2] + 3)
                for v in s[0].split("/"):
                    day = int(v)
                    try:
                        d = dt.date(y, m, day)
                    except ValueError:
                        raise ValueError(f"{path.name} {m}月：日付 {v} がおかしい")
                    if (d.weekday() + 1) % 7 != ci:
                        raise ValueError(f"{path.name} {m}月{day}日：曜日の列が合いません")
                    days[d] = (ri, ci, rows[ri])
            n_days = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
            if len(days) < n_days - 1:
                raise ValueError(f"{path.name} {m}月：日付が {len(days)} です（{n_days} のはず）")
            for dd in range(1, n_days + 1):   # 書いてない日（区域3の 2026-08-31 など）は収集なし。あとで曜日の表とくらべる
                out.setdefault(dt.date(y, m, dd).isoformat(), [])
            for d, (ri, ci, ny) in days.items():
                y_hi = rows[ri + 1] - 2 if ri + 1 < len(rows) else ny + 40
                lo, hi = cx[ci] - half, cx[ci] + half
                if ci == 0:
                    lo = x_lo - 5
                txt = "".join(s[0] for s in sorted([s for s in spans if not re.fullmatch(r"[\d/]+", s[0]) and lo < s[1] < hi and ny + 3 < s[2] < y_hi and s[3] < 10],
                                                    key=lambda s: (round(s[2]), s[1])))
                cs = []
                rest = txt.replace("/", "")
                for w, c in sorted(WORD.items(), key=lambda kv: -len(kv[0])):
                    if w in rest:
                        cs.append(c)
                        rest = rest.replace(w, "", 1)
                if rest:
                    raise ValueError(f"{path.name} {d}：区分の文字「{rest}」がわかりません（{txt}）")
                out[d.isoformat()] = sorted(cs, key=CATS.index)
    return out


def download(year, dest, web, plan):
    plan.add(PAGE, dest / "収集日程表.html")
    for i in range(1, 5):
        plan.add(PDF.format(n=i), dest / f"area{i}_R8_calender.pdf")


def make_calendar(folder, year):
    folder = Path(folder)
    if year != 2026:
        raise ValueError("寒川町の日程表のファイル名（R8）は2026年度用。新しい年度にあわせて直す")
    rules, towns = read_rules(folder)
    page = norm(H.unescape(re.sub(r"<[^>]+>", "", (folder / "収集日程表.html").read_text(encoding="utf-8"))))
    for v in NAME.values():
        if v.replace("（", "(").replace("）", ")") not in page:
            raise ValueError(f"町のページに「{v}」がありません（NAME を直す）")
    schedules, areas = {}, []
    for i, area in enumerate(AREAS, 1):
        pdf = read_pdf(folder / f"area{i}_R8_calender.pdf", year)
        diff = []
        for iso, got in pdf.items():
            want = sorted(by_rule(rules[area], dt.date.fromisoformat(iso)), key=CATS.index)
            if want != got:
                diff.append((iso, want, got))
        bad = [x for x in diff if not (f"{year}-12-26" <= x[0] <= f"{year + 1}-01-09" or x[0][:7] == f"{year + 1}-01")]
        if bad:
            raise ValueError(f"{area}：カレンダーと曜日の表が合わない日があります {bad}")
        for x in diff:
            print(f"  {area} 年末年始：{x[0]} 表の曜日 {x[1]} → カレンダー {x[2]}")
        r = {}
        for c in CATS:
            wds, nth = rules[area][c]
            r[c] = (f"第{'・'.join(map(str, nth))}{wds}曜日" if nth else f"毎週{'・'.join(wds)}曜日")
        schedules[NAME[area]] = {"rules": r, "days": {k: v for k, v in sorted(pdf.items()) if v}, "moved": {}}
        areas.append({"n": NAME[area], "s": NAME[area], "y": YOMI[area]})
        print(f"寒川町 {area}（{towns[area]}）：{len(schedules[NAME[area]]['days'])}日")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-30", f"{year + 1}-01-03"], "tentative": False}}
