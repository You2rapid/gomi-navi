"""神奈川県 葉山町（14301）：「ごみと資源物の収集カレンダー」（令和8年度版。6地区）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

葉山町のカレンダーは地区ごとの PDF（1か月1ページ。一色台地区のほかは横向きのページ）。日付のマスの中に区分の囲み（色つきの四角）があり、
毎週の区分は何週分もつながった1つの縦長の囲みになっている。
  ・日付の数字（大きな字）の位置からマスの範囲（右どなりの列・下の行の数字まで）を決め、マスと重なる色つきの囲みの色で区分を決める（COLORS）。
  ・列（曜日）は見出しの「日」「月」…の位置から。数字の列と、その日の本当の曜日が合わないもの（一色台地区の4月の、火曜の下の「1」など）は使わない。
  ・年末年始（12/29〜1/2）は「収集なし」の赤い囲み。祝日も収集。
  ・一色台地区のカレンダーには資源ステーション（缶・紙・びん・埋立ごみなど）の収集日がない（戸別収集と草木類だけ）。
"""
import collections
import datetime as dt
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.town.hayama.lg.jp"
PAGE = SITE + "/soshiki/kankyou/1/1/2/1265.html"
PDF = SITE + "/material/files/group/11/"
# 地区 → (PDF のファイル名, 読み)
AREAS = {
    "一色地区": ("R8isshiki.pdf", "いっしき"),
    "一色第2町内会地区（つつじヶ丘側）": ("R8isshikidai2.pdf", "いっしきだい2ちょうないかい・つつじがおか"),
    "長柄地区": ("R8naae.pdf", "ながえ"),
    "堀内地区": ("R8horiuch.pdf", "ほりうち"),
    "木古庭・上山口・下山口地区": ("R8kikobakamisimo.pdf", "きこば・かみやまぐち・しもやまぐち"),
    "一色台地区": ("R8isshikidai.pdf", "いっしきだい"),
}
NEED = [f for f, y in AREAS.values()]
# 囲みの色 → 区分（上：5地区のカレンダー、下：一色台地区のカレンダー）
COLORS = {
    "#faa619": "もやす", "#f6adcd": "生ごみ", "#bbb8dc": "容器プラ", "#f36f21": "プラごみ",
    "#d3d2c3": "缶紙布", "#84d5f7": "びん", "#fff200": "埋立", "#a3ce46": "草木",
    "#f79646": "もやす", "#ff99cc": "生ごみ", "#e2c5ff": "容器プラ", "#ff5d37": "プラごみ", "#92d050": "草木",
}
OFF = {"#f04b5b"}   # 年末年始の「収集なし」
CATS = ["生ごみ", "もやす", "容器プラ", "プラごみ", "缶紙布", "びん", "埋立", "草木"]
WD = "月火水木金土日"


def read_pdf(path, year):
    out = {}
    doc = pymupdf.open(path)
    for pi, page in enumerate(doc):
        m = page.rotation_matrix
        nums, hdr, mon = [], [], None
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    t = unicodedata.normalize("NFKC", sp["text"]).strip()
                    if len(t) == 1 and t in "日月火水木金土":
                        hdr.append((t, pymupdf.Rect(sp["bbox"]) * m))
                    if t.isdigit() and 14 < sp["size"] < 19:
                        nums.append((int(t), pymupdf.Rect(sp["bbox"]) * m))
                    if t.endswith("月") and t[:-1].isdigit() and sp["size"] > 25:
                        mon = int(t[:-1])
                    if t.isdigit() and sp["size"] > 30:
                        mon = int(t)
        if mon is None:
            continue   # 表紙・分け方・粗大ごみなどのページ
        y = year if mon >= 4 else year + 1
        rows = collections.defaultdict(dict)
        for t, r in hdr:
            rows[round(r.y0 / 6)][t] = (r.x0 + r.x1) / 2
        hd = [v for v in rows.values() if len(v) == 7]
        if not hd:
            raise ValueError(f"{path.name} {pi + 1}ページ：曜日の見出しが見つかりません")
        centers = [hd[0][c] for c in "日月火水木金土"]
        good = []
        for n, r in nums:
            col = sum(1 for c in centers if c < r.x0)
            try:
                d = dt.date(y, mon, n)
            except ValueError:
                continue
            if col != (d.weekday() + 1) % 7:
                continue   # 前後の月の日・まちがって残った数字
            if any(n == g[0] for g in good):
                if any(n == g[0] and abs(r.x0 - g[1].x0) < 2 and abs(r.y0 - g[1].y0) < 2 for g in good):
                    continue   # 同じ字が重なっている
                raise ValueError(f"{path.name} {mon}月：{n}日の数字が2つ")
            good.append((n, r))
        last = (dt.date(y + (mon == 12), mon % 12 + 1, 1) - dt.timedelta(1)).day
        if sorted(n for n, r in good) != list(range(1, last + 1)):
            raise ValueError(f"{path.name} {mon}月：日付が {len(good)} 日分（{last} のはず）")
        boxes = []
        for g in page.get_drawings():
            fl, r = g.get("fill"), g["rect"] * m
            if fl is None or r.width < 15 or r.height < 15:
                continue
            boxes.append(("#%02x%02x%02x" % tuple(round(x * 255) for x in fl[:3]), r))
        xs = sorted({round(r.x0) for n, r in good})
        ys = sorted({round(r.y0) for n, r in good})

        def nxt(v, arr, w):
            bigger = [a for a in arr if a > v + 5]
            return (bigger[0] if bigger else v + w) - 3

        for n, r in good:
            cell = pymupdf.Rect(r.x0 - 3, r.y0 - 3, nxt(r.x0, xs, 125), nxt(r.y0, ys, 85))
            cs = set()
            for col, b in boxes:
                i = b & cell
                if not i.is_empty and i.width > 15 and i.height > 15:
                    if col in COLORS:
                        cs.add(COLORS[col])
                    elif col in OFF:
                        cs.add("休")
            if "休" in cs and len(cs) > 1:
                raise ValueError(f"{path.name} {mon}/{n}：収集なしと収集日が重なっている {cs}")
            out[dt.date(y, mon, n).isoformat()] = cs - {"休"}
    return out


def rule(dates):
    ws = collections.Counter(d.weekday() for d in dates)
    if len(ws) > 2:
        raise ValueError(f"曜日が {ws}")
    if min(ws.values()) > 40:
        return f"毎週{'・'.join(WD[w] for w in sorted(ws))}曜日"
    if len(ws) > 1:
        raise ValueError(f"曜日が {ws}")
    w = next(iter(ws))
    nth = collections.Counter((d.day - 1) // 7 + 1 for d in dates)
    top = sorted(k for k, v in nth.most_common(2 if len(dates) > 15 else 1))
    return f"第{'・'.join(map(str, top))}{WD[w]}曜日"


def download(year, dest, web, plan):
    plan.add(PAGE, dest / "収集日カラーカレンダー.html")
    for f in NEED:
        plan.add(PDF + f, dest / f)


def make_calendar(folder, year):
    folder = Path(folder)
    if year != 2026:
        raise ValueError("ファイル名（R8〜.pdf）は令和8年度用。新しい年度にあわせて直す")
    schedules, areas = {}, []
    for name, (f, yomi) in AREAS.items():
        cal = read_pdf(folder / f, year)
        n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
        if len(cal) != n:
            raise ValueError(f"{name}：日付が {len(cal)} 日分（{n} のはず）")
        rules = {}
        for c in CATS:
            ds = [dt.date.fromisoformat(k) for k, v in cal.items() if c in v]
            if ds:
                rules[c] = rule(ds)
        days = {k: sorted(v, key=CATS.index) for k, v in sorted(cal.items()) if v}
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": yomi})
        print(f"葉山町 {name}：{len(days)}日 {rules}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-29", f"{year + 1}-01-02"], "tentative": False}}
