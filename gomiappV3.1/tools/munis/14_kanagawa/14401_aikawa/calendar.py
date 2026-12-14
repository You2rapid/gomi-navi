"""神奈川県 愛川町（14401）：「令和8年度 ごみ・資源物収集カレンダー」（収集ブロック別）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

愛川町は4つの収集ブロック（半原・田代、春日台、高峰・中津①、中津②）。ブロックごとの PDF（4ページ、1ページに3か月。文字で読める）の
日付のマスの「もやす」「資源A」「資源B」「プラ」「枝」を1日ずつ読む（「収集は ありません」は何もない日）。
  ・日付の数字（大きな字）と、その下の区分の字（同じ列で、すぐ上の数字の日）を組にする。月はページの「4 月」などの見出し（左右と上下）。
  ・ブロックの PDF の右下の表（もやすごみ 月・木、資源A 隔週火 など）の曜日と、読んだ日の曜日が合うことを確かめる。
  ・祝日も収集。年末年始（12/31〜1/3 など）は PDF のとおり。
"""
import datetime as dt
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.town.aikawa.kanagawa.jp"
PAGE = SITE + "/kurashi/gomi_kankyou/gomi/kateigomi/6895.html"
PDF = SITE + "/material/files/group/15/"
BLOCKS = {"半原・田代": "hanbara", "春日台": "kasuga", "高峰・中津①": "takami", "中津②": "naka2"}
YOMI = {"半原・田代": "はんばら・たしろ", "春日台": "かすがだい", "高峰・中津①": "たかみね・なかつ1", "中津②": "なかつ2"}
# 地区の説明（総合カレンダーの「収集ブロック・収集地区」の表のとおり）。中津は県道65号線などで分かれる
DESC = {"半原・田代": "半原・田代の全域",
        "春日台": "春日台の全域と、中津の一部（大塚・六倉（上段）・上熊坂（菅原地区））",
        "高峰・中津①": "角田・三増の全域と、中津の一部（大塚下・下六倉）。中津①は県道65号線から内陸工業団地側",
        "中津②": "中津の、県道65号線から中津川側"}
NEED = [f"2026_{s}.pdf" for s in BLOCKS.values()]
LABEL = {"もやす": "もやす", "資源A": "資源A", "資源B": "資源B", "プラ": "プラ", "枝": "枝"}
CATS = ["もやす", "資源A", "資源B", "プラ", "枝"]
WD = "月火水木金土日"
PAGE_MONTHS = [(4, 5, 6), (7, 8, 9), (10, 11, 12), (1, 2, 3)]


def spans(page):
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                yield sp


def read_pdf(path, year):
    out = {}
    doc = pymupdf.open(path)
    for pi, page in enumerate(doc):
        heads, nums, labels = [], [], []
        for sp in spans(page):
            text = unicodedata.normalize("NFKC", "".join(c["c"] for c in sp["chars"]))
            size = sp["size"]
            if size > 30 and re.fullmatch(r"\d{1,2}", text.strip()):
                heads.append((sp["bbox"][0], sp["bbox"][1], int(text)))
            elif 18 < size < 22:
                # 「11 12」のように1つの span に2つの日があることがあるので、字ごとにつなぎなおす
                cur = []
                for c in sp["chars"] + [{"c": " ", "bbox": (0, 0, 0, 0)}]:
                    if c["c"].isdigit():
                        cur.append(c)
                    elif cur:
                        x0, y0 = cur[0]["bbox"][0], cur[0]["bbox"][1]
                        nums.append((x0, y0, cur[-1]["bbox"][2], int("".join(q["c"] for q in cur))))
                        cur = []
            elif 12.9 < size < 14 and text.strip() in LABEL:
                x0, y0, x1, y1 = sp["bbox"]
                labels.append(((x0 + x1) / 2, y0, LABEL[text.strip()]))
        if len(heads) != 3:
            raise ValueError(f"{path.name} {pi + 1}ページ：月の見出しが {len(heads)}（3のはず）")
        months = PAGE_MONTHS[pi]
        if sorted(h[2] for h in heads) != sorted(months):
            raise ValueError(f"{path.name} {pi + 1}ページ：月の見出し {[h[2] for h in heads]}")
        mid = page.rect.width / 2

        def month_of(x, y):
            cand = [h for h in heads if (h[0] < mid) == (x < mid) and h[1] < y]
            h = max(cand, key=lambda h: h[1])
            return h[2]

        cells = {}
        for x0, y0, x1, n in nums:
            m = month_of(x0, y0)
            y = year if m >= 4 else year + 1
            d = dt.date(y, m, n)
            cells[((x0 + x1) / 2, y0)] = d
            out.setdefault(d.isoformat(), set())
        for lx, ly, cat in labels:
            # マスの幅は約62。区分の字の中心にいちばん近い（左右30以内）、すぐ上の日付
            cand = [(ly - y0 + abs(lx - cx) / 100, d) for (cx, y0), d in cells.items() if abs(lx - cx) < 31 and 0 < ly - y0 < 45]
            if not cand:
                raise ValueError(f"{path.name} {pi + 1}ページ：「{cat}」（{lx:.0f},{ly:.0f}）の日付が見つかりません")
            out[min(cand, key=lambda q: q[0])[1].isoformat()].add(cat)
    return out


def download(year, dest, web, plan):
    plan.add(PAGE, dest / "ブロック別カレンダー.html")
    for f in NEED:
        plan.add(PDF + f.replace("2026", str(year)), dest / f)


def make_calendar(folder, year):
    folder = Path(folder)
    if year != 2026:
        raise ValueError("ファイル名（2026_<ブロック>.pdf）は2026年度用。新しい年度にあわせて直す")
    schedules, areas = {}, []
    for name, slug in BLOCKS.items():
        cal = read_pdf(folder / f"2026_{slug}.pdf", year)
        n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
        if len(cal) != n:
            raise ValueError(f"{name}：日付が {len(cal)} 日分（{n} のはず）")
        # 区分ごとの曜日（年末年始のほかは1つか2つの曜日だけのはず）
        rules = {}
        for c in CATS:
            ws = sorted({dt.date.fromisoformat(k).weekday() for k, v in cal.items() if c in v and not ("12-29" <= k[5:] or k[5:] <= "01-04")})
            cnt = sum(1 for v in cal.values() if c in v)
            if not ws or len(ws) > 2:
                raise ValueError(f"{name}：{c} の曜日が {ws}")
            w = "・".join(WD[i] for i in ws)
            rules[c] = (f"毎週{w}曜日" if cnt > 60 * len(ws) / 1.5 else f"隔週{w}曜日")
        days = {k: sorted(v, key=CATS.index) for k, v in sorted(cal.items()) if v}
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": YOMI[name], "d": DESC[name]})
        print(f"愛川町 {name}：{len(days)}日 {rules}")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-30", f"{year + 1}-01-03"], "tentative": False}}
