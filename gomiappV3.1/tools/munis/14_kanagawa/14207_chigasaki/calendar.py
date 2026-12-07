"""神奈川県 茅ヶ崎市（14207）：市の「ごみと資源物の収集カレンダー」（地区ごとの8枚のPDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

茅ヶ崎市の収集日は、1番〜8番の地区ごとのカレンダー（1年分。1ページ目に4〜9月、2ページ目に10〜3月。1ページに6か月）。
  カレンダーの PDF は文字が図形になっていて読めないので、**日付のマスの色**で区分を決める（区分ごとに色がちがう）：
    燃やせるごみ（ピンク）・燃やせないごみ（緑）・プラスチック製容器包装類（青緑）・びん・かん・ペットボトル・廃食用油・金属類（青）・
    古紙類（茶）・衣類・布類（だいだい）・スプレーかん（紫）。「収集無し」と土・日は白。
  マス（幅57・高さ60）の位置から日付を決める：月の表は横に3つ・縦に2つ。月〜金の列（ページごとに15列）と、行（縦に5行×2）。
  日曜はじまりで、1日の曜日から日付を出す。5行目に「24/31」のように2つの日付が入るマスは、2つの日とも同じ区分（マスの色が1つ）。
  地区（町名）：カレンダーのページ（R8(2026)年度版ごみと資源物の収集カレンダー）の「1番地区 香川・松風台・…地区」。1つの町名を1つの地区にする。

フォルダ（元データ/14_神奈川県/14207_茅ヶ崎市/<年度>年度/）に置くもの:
  カレンダー.html … https://www.city.chigasaki.kanagawa.jp/kankyo/gomi/1003229/index.html からリンクのある「R8(2026)年度版ごみと資源物の収集カレンダー」のページ
  カレンダー1番地区.pdf〜カレンダー8番地区.pdf … 上のページの「○番地区ごみと資源物の収集カレンダー」（月別表示でないほう）
"""
import calendar as _cal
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

SITE = "https://www.city.chigasaki.kanagawa.jp"
INDEX = SITE + "/kankyo/gomi/1003229/index.html"
NEED = ["カレンダー.html"] + [f"カレンダー{i}番地区.pdf" for i in range(1, 9)]
CATS = ["燃やせる", "燃やせない", "プラ", "びん", "古紙", "衣類", "スプレー"]
# マスの色（PDF の塗りの RGB）→ 区分
COLOR = {(0.985, 0.832, 0.85): "燃やせる", (0.783, 0.859, 0.798): "燃やせない", (0.76, 0.848, 0.852): "プラ",
         (0.75, 0.781, 0.881): "びん", (0.781, 0.736, 0.688): "古紙", (0.978, 0.643, 0.297): "衣類",
         (0.814, 0.762, 0.859): "スプレー"}
WD = "月火水木金土日"


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def cells(path):
    """PDF → [(ページ, x0, y0, 区分)]"""
    out = []
    for pi, page in enumerate(pymupdf.open(path)):
        for d in page.get_drawings():
            r = d["rect"]
            if d.get("fill") and 50 < r.width < 64 and 55 < r.height < 65:
                k = tuple(round(v, 3) for v in d["fill"])
                if k not in COLOR:
                    raise ValueError(f"{Path(path).name}：知らない色のマス {k}（{pi + 1}ページ x={r.x0:.0f} y={r.y0:.0f}）")
                out.append((pi, r.x0, r.y0, COLOR[k]))
    return out


def clusters(vals, tol=4):
    out = []
    for v in sorted(vals):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(c) / len(c) for c in out]


def nearest(cs, v):
    i = min(range(len(cs)), key=lambda k: abs(cs[k] - v))
    if abs(cs[i] - v) > 6:
        raise ValueError(f"マスの位置 {v:.0f} が列・行に合いません")
    return i


def read_pdfs(folder, year):
    """{地区の番号: {日付: [区分]}}"""
    allc = {i: cells(folder / f"カレンダー{i}番地区.pdf") for i in range(1, 9)}
    ys = clusters([y for cs in allc.values() for p, x, y, c in cs])
    if len(ys) != 10:
        raise ValueError(f"マスの行が {len(ys)}（10 のはず：月の表2段×5行）")
    xs = {}
    for pi in (0, 1):
        xs[pi] = clusters([x for cs in allc.values() for p, x, y, c in cs if p == pi])
        if len(xs[pi]) != 15:
            raise ValueError(f"{pi + 1}ページのマスの列が {len(xs[pi])}（15 のはず：月の表3つ×月〜金）")
    out = {}
    for i, cs in allc.items():
        days = {}
        for p, x, y, c in cs:
            ci, ri = nearest(xs[p], x), nearest(ys, y)
            block = (ri // 5) * 3 + ci // 5            # 0〜5（ページの中の月の表）
            mo = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3][p * 6 + block]
            yy = year if mo >= 4 else year + 1
            first = (dt.date(yy, mo, 1).weekday() + 1) % 7     # 日曜=0
            w = ci % 5 + 1                                 # 月曜=1
            r = ri % 5
            n = _cal.monthrange(yy, mo)[1]
            day = r * 7 + w - first + 1
            if not 1 <= day <= n:
                raise ValueError(f"カレンダー{i}番地区.pdf：{mo}月の {r + 1}行目・{WD[w - 1]}曜のマスの日付が {day} 日になります")
            ds = [day] + ([day + 7] if r == 4 and day + 7 <= n else [])
            for k in ds:
                key = dt.date(yy, mo, k).isoformat()
                if c in days.get(key, []):
                    raise ValueError(f"カレンダー{i}番地区.pdf：{key} の {c} が2つあります")
                days.setdefault(key, []).append(c)
        out[i] = days
    return out


def describe(days):
    """日付の一覧 → 決まりの文（毎週○曜日／毎月第○○曜日／月○回）"""
    out = {}
    for c in CATS:
        ds = [dt.date.fromisoformat(k) for k, v in days.items() if c in v]
        wds = sorted({d.weekday() for d in ds})
        per_week = len(ds) / 52
        if per_week > 1.5:
            out[c] = f"毎週{'・'.join(WD[k] for k in wds)}曜日"
        elif per_week > 0.8:
            out[c] = f"毎週{'・'.join(WD[k] for k in wds)}曜日"
        else:
            nth = sorted({(d.day - 1) // 7 + 1 for d in ds})
            if len(wds) == 1 and len(nth) <= 2:
                out[c] = f"毎月第{'・'.join(map(str, nth))}{WD[wds[0]]}曜日"
            else:
                out[c] = f"月{round(len(ds) / 12)}回（{'・'.join(WD[k] for k in wds)}曜日。カレンダーを見てください）"
    return out


def districts(path):
    """カレンダーのページ → {番号: [町名]}"""
    t = Path(path).read_text(encoding="utf-8")
    t = nfkc(H.unescape(re.sub(r"<[^>]+>", " ", t)))
    t = re.sub(r"\s+", " ", t)
    out = {}
    for m in re.finditer(r"(\d)番地区 (\S+?)地区 ", t):
        out.setdefault(int(m[1]), m[2].split("・"))
    if sorted(out) != list(range(1, 9)):
        raise ValueError(f"カレンダー.html の地区の町名が読めません（{sorted(out)}）")
    return out


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14207" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[nfkc(t).replace("ヶ", "ケ")] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    idx = web.text(web.get(INDEX))
    nendo = f"R{year - 2018}({year})年度版"
    pages = [u for u, label in web.links(idx, INDEX) if nendo in nfkc(label).replace(" ", "") and "カレンダー" in label]
    if not pages:
        plan.problem(f"{INDEX} に「{nendo}ごみと資源物の収集カレンダー」のページが見つかりません")
        return
    page = web.text(web.get(pages[0]))
    plan.add(pages[0], dest / "カレンダー.html", page.encode("utf-8"))
    # ○番地区の見出しのあとの、月別表示でない PDF
    t = page
    for i in range(1, 9):
        m = re.search(rf"{i}番地区(.*?)(?:{i + 1}番地区|外国語版)", t, re.S)
        hits = [u for u, label in web.links(m[0] if m else "", pages[0]) if u.endswith(".pdf") and "月別" not in label] if m else []
        if not hits:
            plan.problem(f"{pages[0]} に {i}番地区のカレンダー（月別表示でないもの）が見つかりません")
            continue
        plan.add(hits[0], dest / f"カレンダー{i}番地区.pdf")


def make_calendar(folder, year):
    folder = Path(folder)
    page = nfkc((folder / "カレンダー.html").read_text(encoding="utf-8"))
    if f"R{year - 2018}({year})年度版" not in page.replace(" ", ""):
        raise ValueError(f"カレンダー.html が R{year - 2018}({year})年度版のページではありません")
    towns = districts(folder / "カレンダー.html")
    data = read_pdfs(folder, year)
    zy = zip_yomi()
    schedules, areas, names = {}, [], set()
    for i in range(1, 9):
        s = f"{i}番地区"
        days = data[i]
        schedules[s] = {"rules": describe(days), "days": {k: [c for c in CATS if c in v] for k, v in sorted(days.items())}, "moved": {}}
        for t in towns[i]:
            if t in names:
                raise ValueError(f"同じ町名が2回：{t}")
            names.add(t)
            areas.append({"n": t, "s": s, "y": zy.get(t.replace("ヶ", "ケ")) or kana.yomi(t)})
        print(f"  {s}：{len(days)} 日・{schedules[s]['rules']}")
    print(f"茅ヶ崎市：地区 {len(areas)}（町名）・日程 {len(schedules)}")
    empty = lambda d: all(not schedules[n]["days"].get(d.isoformat()) for n in schedules)
    a = b = dt.date(year + 1, 1, 1)
    while empty(a - dt.timedelta(days=1)):
        a -= dt.timedelta(days=1)
    while empty(b + dt.timedelta(days=1)):
        b += dt.timedelta(days=1)
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [a.isoformat(), b.isoformat()], "tentative": False}}
