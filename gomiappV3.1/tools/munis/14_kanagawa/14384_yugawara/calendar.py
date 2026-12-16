"""神奈川県 湯河原町（14384）：「湯河原町ごみ収集カレンダー」（令和8年度の年間カレンダー。PDF 1ページ。文字）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

湯河原町のカレンダーは町で1つ（地区の分けはない）。1ページに12か月（3か月ずつ4段）。日付の数字の下に区分の字
（「可燃」「不燃」「びん」「カン」「新聞 雑かみ」「ダンボール 紙パック ペットボトル ペットボトルキャップ」「粗大(有料)」「休」）がある。
  ・月の箱は曜日の見出し（日〜土）の位置で決める。日付の数字の行でマスの上下を決め、マスの中の区分の字を読む（read_pdf）。
  ・「24/31」のマスは1つのマスに2つの日（同じ曜日。区分は両方の日に同じ）。
  ・月の初めの空いたマスなどにある「食用油・蓄電池 布類・古着拠点回収」（地域会館などの拠点回収の日）は、ごみ置場の収集ではないので読まない。
  ・ページ「ごみカレンダー」の表（可燃 月・水・金、不燃 第1木、びん・カン 火（交互）、ダンボールなど 第2・4木、新聞・雑かみ 第3・5木）と
    読んだ日をくらべる（make_calendar）。
"""
import collections
import datetime as dt
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.town.yugawara.kanagawa.jp"
PAGE = SITE + "/life/gomi/calendar.html"
NAME = "湯河原町（全域）"
CATS = ["可燃", "不燃", "びん", "カン", "資源", "新聞", "粗大"]
WORD = {"可燃": "可燃", "不燃": "不燃", "びん": "びん", "カン": "カン", "粗大(有料)": "粗大",
        "ダンボール": "資源", "紙パック": "資源", "ペットボトルキャップ": "資源", "ペットボトル": "資源",
        "新聞": "新聞", "雑かみ": "新聞", "休": None}
HEAD = "日月火水木金土"
WD = "月火水木金土日"
# 年度 → 年間カレンダーの PDF（町のページ「ごみカレンダー」のリンク。番号は毎年かわる）
PDFS = {2026: "16944.pdf"}
NEED = [PDFS[2026]]


def spans_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                t = re.sub(r"\s+", "", unicodedata.normalize("NFKC", sp["text"]))
                if t:
                    x0, y0, x1, y1 = sp["bbox"]
                    out.append((t, (x0 + x1) / 2, (y0 + y1) / 2, sp["size"], x0, x1))
    return out


def read_pdf(path, year):
    """→ {日付: set(区分)}（1年分すべての日）"""
    page = pymupdf.open(path)[0]
    sp = spans_of(page)
    titles = [s for s in sp if re.fullmatch(r"(\d+)月(\(\d+\))?", s[0]) and s[3] > 11]
    heads = [s for s in sp if s[0] == "日" and 9 < s[3] < 10]
    if len(heads) != 12 or len(titles) != 12:
        raise ValueError(f"{path.name}：月の見出しが {len(titles)}・曜日の見出しが {len(heads)}（12 のはず）")
    out = {}
    for h in heads:
        cols = [h]
        for ch in HEAD[1:]:
            cand = [s for s in sp if s[0] == ch and abs(s[2] - h[2]) < 2 and s[1] > cols[-1][1] and s[1] - cols[-1][1] < 60]
            if not cand:
                raise ValueError(f"{path.name}：曜日の見出し「{ch}」が見つかりません")
            cols.append(min(cand, key=lambda s: s[1]))
        cx = [c[1] for c in cols]
        w = cx[2] - cx[1]
        lo_x, hi_x = cx[0] - 15, cx[6] + 15
        t = min([s for s in titles if s[2] < h[2] and lo_x < s[1] < hi_x], key=lambda s: h[2] - s[2])
        m = int(re.match(r"\d+", t[0])[0])
        y = year if m >= 4 else year + 1
        below = [s[2] for s in titles if s[2] > h[2] + 50 and lo_x < s[1] < hi_x]
        bot = min(below) - 20 if below else h[2] + 270
        nums = [s for s in sp if re.fullmatch(r"\d+(?:/\d+)?", s[0]) and 5.5 < s[3] < 8.5
                and lo_x < s[1] < hi_x and h[2] + 5 < s[2] < bot]
        rows = []
        for r in sorted({round(s[2]) for s in nums}):
            if not rows or r - rows[-1] > 25:
                rows.append(r)
        cells = {}
        for s in nums:
            ci = sum(1 for i in range(1, 7) if s[1] >= cx[i] - w / 2)
            ri = max(i for i, r in enumerate(rows) if r <= s[2] + 3)
            for v in s[0].split("/"):
                d = dt.date(y, m, int(v))
                if (d.weekday() + 1) % 7 != ci:
                    raise ValueError(f"{path.name} {m}月{v}日：曜日の列が合いません（列 {ci}）")
                cells.setdefault((ri, ci), []).append(d)
        got = sorted(d for ds in cells.values() for d in ds)
        n_days = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
        if [d.day for d in got] != list(range(1, n_days + 1)):
            raise ValueError(f"{path.name} {m}月：日付が {[d.day for d in got]}")
        for (ri, ci), ds in cells.items():
            top = rows[ri]
            btm = rows[ri + 1] - 3 if ri + 1 < len(rows) else top + 45
            lo = cx[ci] - w / 2 if ci else lo_x
            hi = cx[1] - w / 2 if ci == 0 else (cx[ci] + w / 2 if ci < 6 else hi_x)
            words = [s for s in sp if lo < s[1] < hi and top + 4 < s[2] < btm and s[3] < 11.5
                     and not re.fullmatch(r"[\d/]+", s[0])]
            txt = "".join(s[0] for s in sorted(words, key=lambda s: (round(s[2]), s[1])))
            cs, rest = set(), txt
            for wd, c in sorted(WORD.items(), key=lambda kv: -len(kv[0])):
                if wd in rest:
                    if c:
                        cs.add(c)
                    rest = rest.replace(wd, "")
            if rest:
                raise ValueError(f"{path.name} {ds[0]}：区分の字「{rest}」がわかりません（{txt}）")
            if not txt:
                raise ValueError(f"{path.name} {ds[0]}：マスに字がありません")
            for d in ds:
                out[d.isoformat()] = cs
    return out


def nth(d):
    return (d.day - 1) // 7 + 1


# 町のページの表の曜日（区分 → その日か）
def by_page(c, d):
    w = d.weekday()
    return {"可燃": w in (0, 2, 4), "不燃": w == 3 and nth(d) == 1, "資源": w == 3 and nth(d) in (2, 4),
            "新聞": w == 3 and nth(d) in (3, 5), "びんカン": w == 1}[c]


def download(year, dest, web, plan):
    if year not in PDFS:
        raise ValueError(f"{year}年度の年間カレンダーの PDF の番号を PDFS に足す（町のページ {PAGE} のリンク）")
    plan.add(PAGE, dest / "ごみカレンダー.html")
    plan.add(SITE + "/uploaded/attachment/" + PDFS[year], dest / PDFS[year])


def make_calendar(folder, year):
    folder = Path(folder)
    cal = read_pdf(folder / PDFS[year], year)
    n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
    if len(cal) != n:
        raise ValueError(f"日付が {len(cal)} 日分（{n} のはず）")
    # 町のページの表とくらべる（ちがう日は年末年始だけのはず）
    diff = []
    for k, v in sorted(cal.items()):
        d = dt.date.fromisoformat(k)
        for c in ["可燃", "不燃", "資源", "新聞"]:
            if (c in v) != by_page(c, d):
                diff.append((k, c, c in v))
        if bool({"びん", "カン"} & v) != by_page("びんカン", d):
            diff.append((k, "びん・カン", bool({"びん", "カン"} & v)))
    bad = [x for x in diff if not (f"{year}-12-28" <= x[0] <= f"{year + 1}-01-08")]
    if bad:
        raise ValueError(f"町のページの曜日と合わない日 {bad}")
    for x in diff:
        print(f"  年末年始：{x[0]} {x[1]} {'あり' if x[2] else 'なし'}（町のページの曜日とちがう）")
    # びんとカンは火曜日に交互
    tue = [(k, v & {"びん", "カン"}) for k, v in sorted(cal.items()) if dt.date.fromisoformat(k).weekday() == 1 and v & {"びん", "カン"}]
    alt = sum(1 for a, b in zip(tue, tue[1:]) if a[1] == b[1])
    if alt > 1 or any(len(v) != 1 for k, v in tue):
        raise ValueError(f"びんとカンが交互になっていない {tue}")
    sod = [dt.date.fromisoformat(k) for k, v in cal.items() if "粗大" in v]
    ws = collections.Counter(d.weekday() for d in sod)
    if list(ws) != [2]:
        raise ValueError(f"粗大の曜日 {ws}")
    rules = {"可燃": "毎週月・水・金曜日", "不燃": "第1木曜日", "びん": "火曜日（カンと交互）", "カン": "火曜日（びんと交互）",
             "資源": "第2・4木曜日", "新聞": "第3・5木曜日", "粗大": "水曜日（月2回。予約制）"}
    days = {k: sorted(v, key=CATS.index) for k, v in sorted(cal.items()) if v}
    print(f"湯河原町：{len(days)}日。粗大 {sorted(collections.Counter(nth(d) for d in sod).items())}")
    return {"year": year, "schedules": {NAME: {"rules": rules, "days": days, "moved": {}}},
            "areas": [{"n": NAME, "s": NAME, "y": "ゆがわらまち", "d": "町内はすべて同じ日（カレンダーは町で1つ）"}],
            "yearEnd": {"off": [f"{year}-12-29", f"{year + 1}-01-03"], "tentative": False}}
