"""神奈川県 大和市（14213）：市の「家庭の資源とごみの分け方・出し方」カレンダー（2年分。地区ごとの10枚のPDF）と、
「住居表示から探す資源回収日・ごみ収集日」のページから収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

大和市の収集日は、収集区域番号（1〜10地区）ごとに曜日で決まる（燃やせるごみ 週2回、容器包装プラ 週1回、
燃やせないごみ・A資源・B資源 は「毎月1・3回目」「毎月2・4回目」の曜日）。祝日も収集する。
  ・カレンダー：「2025・2026年度 家庭の資源とごみの分け方・出し方」（2年に1度の発行。地区ごとの PDF。1ページに3か月）。
    日付のマスの絵（燃やせるごみ＝だいだいの袋「可」、燃やせないごみ＝紫の袋「不」、A資源＝緑の丸、B資源＝青の丸、容器包装プラ＝灰色の絵）を
    色と大きさで見分け、日付の数字の位置から日付を出す。「※回収日ではありません」の書いてある日（年末年始など）は収集なし（絵がない）。
  ・曜日の決まり：「住居表示から探す資源回収日・ごみ収集日」の表（町名・詳細ごとの収集区域番号と曜日）。カレンダーから読んだ日が、
    この曜日と年末年始のほかで合うかを見る。
  ・地区：同じ表の1行を1つの地区にする（町名と「詳細」（丁目・番地）。市の表のとおり。番地の長い行は、名前を短くして説明に番地を入れる）。

フォルダ（元データ/14_神奈川県/14213_大和市/<年度>年度/）に置くもの:
  住居表示から探す.html … https://www.city.yamato.lg.jp/gyosei/kurashi/gomi_recycle/kateikaraderugomi/wakekata_dashikata/9774.html
  カレンダー.html      … 同じフォルダの 9771.html（「家庭の資源とごみの分け方・出し方カレンダー」。地区番号別カレンダーの PDF へのリンク）
  <年>cal01.pdf〜<年>cal10.pdf … 上のページの「（2025・2026年度）1地区」…（市の名前のまま。2年分なので、年度の1年目の年がつく）
"""
import datetime as dt
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.yamato.lg.jp"
BASE = SITE + "/gyosei/kurashi/gomi_recycle/kateikaraderugomi/wakekata_dashikata/"
TABLE_PAGE = BASE + "9774.html"
CAL_PAGE = BASE + "9771.html"
NEED = ["住居表示から探す.html", "カレンダー.html"]
CATS = ["可燃", "不燃", "A資源", "B資源", "プラ"]
COLS = {"燃やせるごみ": "可燃", "燃やせないごみ": "不燃", "A資源": "A資源", "B資源": "B資源", "容器包装プラ": "プラ"}
# マスの絵（塗りの色・いちばん小さい幅と高さ）→ 区分。凡例の小さい絵は大きさで外す
ICON = {"#e77e62": ("可燃", 15, 14), "#9c8dc3": ("不燃", 15, 14), "#95cb6e": ("A資源", 19, 19),
        "#69b7df": ("B資源", 18, 18), "#58595b": ("プラ", 20, 12)}
WD = "月火水木金土日"
WDS = "日月火水木金土"
LONG = 30      # 詳細がこれより長い行は、地区名を「町名○丁目の一部（○地区）」にして、説明に詳細を入れる


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def read_table(path):
    """住居表示の表 → [{town, kana, detail, area, rules: {区分: 文}}]"""
    t = Path(path).read_text(encoding="utf-8")
    rows = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cells = [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", c))).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if len(cells) != 9:
            raise ValueError(f"住居表示の表の行が読めません：{cells}")
        if cells[0] == "かな":
            head = [nfkc(c).replace(" ", "") for c in cells[4:]]
            if head != list(COLS):
                raise ValueError(f"住居表示の表の見出しがちがいます：{head}")
            continue
        rows.append({"kana": cells[0], "town": cells[1], "detail": cells[2], "area": int(nfkc(cells[3])),
                     "rules": dict(zip(COLS.values(), (nfkc(c).replace(" ", "") for c in cells[4:])))})
    if len(rows) < 50:
        raise ValueError(f"住居表示の表が {len(rows)} 行しかありません")
    return rows


def parse_rule(s):
    """「火曜日・金曜日」→ {"w": [1, 4]}、「毎月2・4回目月曜日」→ {"w": [0], "n": [2, 4]}"""
    s = s.replace("･", "・")
    m = re.fullmatch(r"毎月(\d)・(\d)回目(.)曜日", s)
    if m:
        return {"w": [WD.index(m[3])], "n": [int(m[1]), int(m[2])]}
    ws = re.findall(r"(.)曜日", s)
    if ws and re.fullmatch(r"(.曜日・?)+", s):
        return {"w": [WD.index(k) for k in ws]}
    raise ValueError(f"曜日が読めません：「{s}」")


def say(r):
    w = "・".join(WD[k] for k in r["w"])
    return f"毎月{'・'.join(map(str, r['n']))}回目の{w}曜日" if "n" in r else f"毎週{w}曜日"


def hits(r, d):
    return d.weekday() in r["w"] and ("n" not in r or (d.day - 1) // 7 + 1 in r["n"])


def spans(page):
    return [{"x0": s["bbox"][0], "y0": s["bbox"][1], "x1": s["bbox"][2], "y1": s["bbox"][3], "t": s["text"].strip(), "sz": s["size"]}
            for b in page.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"] if s["text"].strip()]


def read_pdf(path, year):
    """カレンダーの PDF → ({日付: [区分]}, {収集なしの印の日付})。year 年度の12か月だけ"""
    doc = pymupdf.open(path)
    name = Path(path).name
    days, off, months = {}, set(), set()
    for page in doc:
        sp = spans(page)
        heads = sorted((s for s in sp if s["t"] == "日" and s["sz"] > 15 and s["x0"] > 380), key=lambda s: s["y0"])
        if not heads:
            continue
        icons = []
        for d in page.get_drawings():
            r = d["rect"]
            if not d.get("fill"):
                continue
            col = "#%02x%02x%02x" % tuple(round(v * 255) for v in d["fill"])
            if col in ICON and r.width >= ICON[col][1] and r.height >= ICON[col][2] and r.width < 30 and r.height < 30:
                icons.append((ICON[col][0], (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
        for bi, h in enumerate(heads):
            y_end = heads[bi + 1]["y0"] if bi + 1 < len(heads) else h["y0"] + 190
            row = sorted((s for s in sp if abs(s["y0"] - h["y0"]) < 2 and s["sz"] > 15 and s["t"] in WDS and s["x0"] > 380), key=lambda s: s["x0"])
            if "".join(s["t"] for s in row) != WDS:
                raise ValueError(f"{name}：曜日の見出しが読めません（{[s['t'] for s in row]}）")
            left = [s["x0"] - 22 for s in row]
            pitch = (left[-1] - left[0]) / 6

            def col_of(x):
                k = int((x - left[0]) // pitch)
                return k if 0 <= k <= 6 else None
            nums = [s for s in sp if re.fullmatch(r"\d{1,2}", s["t"]) and s["sz"] > 15 and h["y0"] + 10 < s["y0"] < y_end and col_of(s["x0"] + 2) is not None]
            if not nums:
                continue
            # 月：見出しの左の年（2026 など）と、1日の曜日から決める
            yr = [s for s in sp if re.fullmatch(r"20\d\d", s["t"]) and abs(s["y0"] - h["y0"]) < 6 and s["x0"] < h["x0"]]
            if len(yr) != 1:
                raise ValueError(f"{name}：月の表の年が読めません")
            yy = int(yr[0]["t"])
            one = [s for s in nums if s["t"] == "1"]
            if len(one) != 1:
                raise ValueError(f"{name}：{yy}年の月の表の1日が読めません（{[(round(s['x0']), round(s['y0'])) for s in one]}・見出し y={h['y0']:.0f}）")
            first = col_of(one[0]["x0"] + 2)
            cand = [m for m in range(1, 13) if (dt.date(yy, m, 1).weekday() + 1) % 7 == first
                    and max(int(s["t"]) for s in nums) == (dt.date(yy + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1)).day]
            for s in nums:
                if (col_of(s["x0"] + 2) - (int(s["t"]) - 1)) % 7 != first:
                    raise ValueError(f"{name}：{yy}年の月の表の {s['t']} 日の曜日の列が合いません")
            # 同じ形の月が2つ以上あるときは、前の月の次の月
            prev = sorted(months)
            if len(cand) > 1 and prev:
                ly, lm = prev[-1]
                nxt = (ly + lm // 12, lm % 12 + 1)
                cand = [m for m in cand if (yy, m) == nxt]
            if len(cand) != 1:
                raise ValueError(f"{name}：{yy}年の月の表の月が決まりません（{cand}）")
            mo = cand[0]
            months.add((yy, mo))
            fy = yy if mo >= 4 else yy - 1
            for c, x, y in icons:
                if not (h["y0"] + 10 < y < y_end):
                    continue
                k = col_of(x)
                if k is None:
                    continue
                cell = [s for s in nums if col_of(s["x0"] + 2) == k]
                if not cell:
                    raise ValueError(f"{name}：{yy}年{mo}月の絵（{c}）の日付が見つかりません")
                n = min(cell, key=lambda s: abs((s["y0"] + s["y1"]) / 2 - y))
                if abs((n["y0"] + n["y1"]) / 2 - y) > 14:
                    raise ValueError(f"{name}：{yy}年{mo}月の絵（{c}）の日付が見つかりません")
                if fy == year:
                    days.setdefault(dt.date(yy, mo, int(n["t"])).isoformat(), []).append(c)
            for s in sp:
                if s["t"].startswith("※回収日で") and h["y0"] + 10 < s["y0"] < y_end and col_of(s["x0"]) is not None:
                    k = col_of(s["x0"])
                    cell = [n for n in nums if col_of(n["x0"] + 2) == k and n["y0"] <= s["y0"] + 2]
                    n = max(cell, key=lambda n: n["y0"])
                    if fy == year:
                        off.add(dt.date(yy, mo, int(n["t"])).isoformat())
    want = {(year if m >= 4 else year + 1, m) for m in range(1, 13)}
    if not want <= months:
        raise ValueError(f"{name}：{year}年度の月がそろいません（ない月：{sorted(want - months)}）")
    return days, off


def area_name(r):
    d = r["detail"]
    if d in ("全域",):
        return r["town"], ""
    if len(d) <= LONG:
        return f"{r['town']} {d}", ""
    m = re.match(r"(\d+)丁目", nfkc(d))
    return f"{r['town']}{m[1] + '丁目' if m else ''}の一部（{r['area']}地区）", d


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14213" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(TABLE_PAGE))
    if "収集区域番号" not in page:
        plan.problem(f"{TABLE_PAGE} の表が見つかりません（ページがかわった？）")
    plan.add(TABLE_PAGE, dest / "住居表示から探す.html", page.encode("utf-8"))
    page = web.text(web.get(CAL_PAGE))
    plan.add(CAL_PAGE, dest / "カレンダー.html", page.encode("utf-8"))
    for i in range(1, 11):
        hs = [(u, label) for u, label in web.links(page, CAL_PAGE) if u.endswith(".pdf") and re.search(rf"[）)]{i}地区", nfkc(label))
              and (str(year) in label or str(year - 1) in label)]
        if not hs:
            plan.problem(f"{CAL_PAGE} に {i}地区の {year}年度のカレンダーが見つかりません")
            continue
        plan.add(hs[0][0], dest / hs[0][0].rsplit("/", 1)[1])


def pdf_of(folder, i):
    fs = sorted(Path(folder).glob(f"*cal{i:02d}.pdf"))
    if not fs:
        raise ValueError(f"…cal{i:02d}.pdf（{i}地区のカレンダー）がありません")
    return fs[-1]


def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_table(folder / "住居表示から探す.html")
    rules = {}
    for r in rows:
        rr = {c: parse_rule(s) for c, s in r["rules"].items()}
        if r["area"] in rules and rules[r["area"]] != rr:
            raise ValueError(f"{r['area']}地区の曜日が行によってちがいます（{r['town']} {r['detail']}）")
        rules[r["area"]] = rr
    if sorted(rules) != list(range(1, 11)):
        raise ValueError(f"収集区域番号がそろいません：{sorted(rules)}")
    schedules, problems = {}, []
    for i in range(1, 11):
        days, off = read_pdf(pdf_of(folder, i), year)
        odd = []
        d = dt.date(year, 4, 1)
        while d <= dt.date(year + 1, 3, 31):
            k = d.isoformat()
            got = sorted(days.get(k, []))
            want = sorted(c for c in CATS if hits(rules[i][c], d))
            if got != want:
                odd.append(f"{k}（{WD[d.weekday()]}）PDF {got or 'なし'}・曜日 {want or 'なし'}{'・回収日ではない印' if k in off else ''}")
                if not (k[5:] >= "12-25" or k[5:] <= "01-05"):      # 年末年始のほかでちがうのは読みまちがい
                    problems.append(f"{i}地区：{odd[-1]}")
            d += dt.timedelta(days=1)
        print(f"  {i}地区：曜日の決まりとちがう日 {len(odd)}（{'、'.join(odd)}）")
        schedules[f"{i}地区"] = {"rules": {c: say(rules[i][c]) for c in CATS},
                               "days": {k: [c for c in CATS if c in v] for k, v in sorted(days.items())}, "moved": {}}
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"カレンダーと曜日の決まりが合わないところが {len(problems)} あります")
    zy = zip_yomi()
    areas = []
    for r in rows:
        n, desc = area_name(r)
        a = {"n": n, "s": f"{r['area']}地区", "y": zy.get(r["town"]) or kana.yomi(r["town"])}
        if desc:
            a["d"] = desc
        areas.append(a)
    if len({a["n"] for a in areas}) != len(areas):
        raise ValueError("同じ名前の地区があります")
    print(f"大和市：地区 {len(areas)}（住居表示の表の行）・日程 {len(schedules)}")
    empty = lambda d: all(not schedules[n]["days"].get(d.isoformat()) for n in schedules)
    a = b = dt.date(year + 1, 1, 1)
    while empty(a - dt.timedelta(days=1)):
        a -= dt.timedelta(days=1)
    while empty(b + dt.timedelta(days=1)):
        b += dt.timedelta(days=1)
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [a.isoformat(), b.isoformat()], "tentative": False}}
