"""神奈川県 横須賀市（14201）：市の「ごみと資源物の分別収集カレンダー」（地区ごとの4枚のPDF）と「ごみの収集日」のページから収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

横須賀市の収集日は、4つの地区（追浜・田浦・逸見地区／本庁地区／衣笠・大津・浦賀地区／久里浜・北下浦・西地区）ごとに曜日で決まっている。
  燃せるごみ 週2回、缶・びん・ペットボトル 週1回、プラスチック資源 週1回、不燃ごみ 月2回（第1・3か第2・4の曜日）。
  祝日でも収集する。年末年始はカレンダーのとおり（令和8年度は 12月31日〜1月3日が休みで、12月29日・30日は特別に収集）。
  ・収集日：地区ごとのカレンダーのPDF（1枚の表に4〜9月、裏に10〜3月。日付のますに区分の札）。PDF の文字の位置で読む。
  ・曜日の決まり：「ごみの収集日」のページ（l100000706）の地域別の曜日。PDF から読んだ日が、この曜日と年末年始のほかで合うかを見る。
  ・町名：同じページの「町名別収集区域」。1つの町名を1つの地区にする（山中町は衣笠・大津・浦賀地区、舟倉2丁目は衣笠・大津・浦賀地区、
    ほかの舟倉は久里浜・北下浦・西地区）。

フォルダ（元データ/14_神奈川県/14201_横須賀市/<年度>年度/）に置くもの:
  収集日.html … https://www.city.yokosuka.kanagawa.jp/4150/g_info/l100000706.html
  分別収集カレンダー.html … https://www.city.yokosuka.kanagawa.jp/4150/kurashi/gomi-bunbetsu.html（PDF へのリンク）
  oppamataurahemi<年>.pdf・honcho<年>.pdf・kinugasaotsuuraga<年>.pdf・kurihamakitashitauranishi<年>.pdf（市の名前のまま。_1 などがつくこともある）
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

SITE = "https://www.city.yokosuka.kanagawa.jp"
DAYS_PAGE = SITE + "/4150/g_info/l100000706.html"
CAL_PAGE = SITE + "/4150/kurashi/gomi-bunbetsu.html"
NEED = ["収集日.html", "分別収集カレンダー.html"]
PERENNIAL = True
DISTRICTS = {"oppamataurahemi": "追浜・田浦・逸見地区", "honcho": "本庁地区",
             "kinugasaotsuuraga": "衣笠・大津・浦賀地区", "kurihamakitashitauranishi": "久里浜・北下浦・西地区"}
# 町名別収集区域の見出し → 地区
OFFICE = {"追浜・田浦・逸見各行政センター管内": "追浜・田浦・逸見地区", "本庁管内": "本庁地区",
          "衣笠・大津・浦賀各行政センター管内": "衣笠・大津・浦賀地区", "久里浜・北下浦・西各行政センター管内": "久里浜・北下浦・西地区"}
CATS = ["燃せる", "缶", "プラ", "不燃"]
LABEL = {"燃せる": "燃せる", "缶・びん・ペット": "缶", "プラ資源": "プラ", "不燃": "不燃"}
PAGE_CAT = {"燃せるごみ": "燃せる", "缶・びん・ペットボトル": "缶", "容器包装プラスチック": "プラ", "プラスチック資源": "プラ", "不燃ごみ": "不燃"}
WD = "月火水木金土日"
RENAME = {"舟倉": "舟倉（2丁目をのぞく）"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def page_text(path):
    t = Path(path).read_text(encoding="utf-8")
    i = t.find("tmp_contents")
    j = t.find("<div id=", i + 20)
    s = re.sub(r"<(br|p|h\d|li|tr|div)[^>]*>", "\n", t[i:j if j > i else None])
    return [nfkc(x) for x in H.unescape(re.sub(r"<[^>]+>", "", s)).split("\n") if nfkc(x)]


def read_page(path):
    """「ごみの収集日」のページ → ({地区: {区分: 決まり}}, [(地区, 町名)])"""
    lines = page_text(path)
    rules, towns, cur, office = {}, [], None, None
    for x in lines:
        if x in DISTRICTS.values():
            cur, office = x, None
            rules[cur] = {}
            continue
        if x in OFFICE:
            office, cur = OFFICE[x], None
            continue
        m = re.fullmatch(r"(.+?)[:：](.+)", x)
        if cur and m and m[1] in PAGE_CAT:
            rules[cur][PAGE_CAT[m[1]]] = parse_rule(m[2])
        elif office and x != "関連ホームページ" and "分別収集カレンダー" not in x:
            s = re.sub(r"\([^()]*\)", "", x)
            for t in s.split("・"):
                if t:
                    towns.append((office, t))
            office = None
    if set(rules) != set(DISTRICTS.values()) or any(set(v) != set(CATS) for v in rules.values()):
        raise ValueError(f"収集日.html の地域別の曜日が読めません：{rules}")
    return rules, towns


def parse_rule(s):
    """「月・木」→ {"w": [0, 3]}、「第1・3金」→ {"w": [4], "n": [1, 3]}"""
    s = re.sub(r"\s", "", s)
    m = re.fullmatch(r"第([1-5](?:・[1-5])*)([月火水木金土])", s)
    if m:
        return {"w": [WD.index(m[2])], "n": [int(k) for k in m[1].split("・")]}
    if re.fullmatch(r"[月火水木金土](・[月火水木金土])*", s):
        return {"w": [WD.index(k) for k in s.split("・")]}
    raise ValueError(f"曜日が読めません：「{s}」")


def say(r):
    w = "・".join(WD[k] for k in r["w"])
    return f"毎月第{'・'.join(map(str, r['n']))}{w}曜日" if "n" in r else f"毎週{w}曜日"


def spans(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                t = nfkc(s["text"])
                if t:
                    x0, y0, x1, y1 = s["bbox"]
                    out.append({"x": x0, "y": y0, "x1": x1, "t": t, "sz": round(s["size"], 1)})
    return out


def read_pdf(path, year):
    """カレンダーのPDF → {日付: [区分]}（全部の日）"""
    doc = pymupdf.open(path)
    days, seen = {}, set()
    for page in doc:
        sp = spans(page)
        heads = [s for s in sp if s["t"] == "日" and 11 <= s["sz"] <= 12]        # 曜日の見出しの「日」（ひとつの月の表の上）
        sats = [s for s in sp if s["t"] == "土" and 11 <= s["sz"] <= 12]
        months = [s for s in sp if re.fullmatch(r"\d{1,2}", s["t"]) and s["sz"] >= 14 and 1 <= int(s["t"]) <= 12]
        blocks = []
        for h in heads:
            sat = min((s for s in sats if abs(s["y"] - h["y"]) < 2 and s["x"] > h["x"]), key=lambda s: s["x"] - h["x"])
            blocks.append({"x0": h["x"] - 30, "x1": sat["x"] + 45, "y": h["y"]})
        for bl in blocks:
            nxt = min([b["y"] for b in blocks if b["y"] > bl["y"] and abs(b["x0"] - bl["x0"]) < 50], default=1e9)
            bl["y1"] = nxt
            ms = [m for m in months if bl["x0"] - 40 <= m["x"] < bl["x0"] + 20 and bl["y"] - 20 < m["y"] < nxt - 20]
            if len({m["t"] for m in ms}) != 1:
                raise ValueError(f"{Path(path).name}：月の表の月が読めません（{[m['t'] for m in ms]}）")
            bl["m"] = int(ms[0]["t"])
        for bl in blocks:
            m = bl["m"]
            y = year if m >= 4 else year + 1
            inside = [s for s in sp if bl["x0"] <= s["x"] < bl["x1"] and bl["y"] + 5 < s["y"] < bl["y1"] - 5]
            dates = [s for s in inside if re.fullmatch(r"\d{1,2}(/\d{1,2})?", s["t"]) and 10 <= s["sz"] <= 11]
            for s in dates:
                for k in s["t"].split("/"):
                    d = dt.date(y, m, int(k)).isoformat()
                    if d in seen:
                        raise ValueError(f"{Path(path).name}：{d} が2回あります")
                    seen.add(d)
                    days.setdefault(d, [])
            for s in inside:
                if s["t"] not in LABEL:
                    continue
                cand = [(s["y"] - d["y"], d) for d in dates if 0 < s["y"] - d["y"] < 30 and abs(s["x"] - d["x"]) < 15]
                if not cand:
                    raise ValueError(f"{Path(path).name} {m}月：札「{s['t']}」の日付が見つかりません")
                d = min(cand, key=lambda c: c[0])[1]
                for k in d["t"].split("/"):
                    days[dt.date(y, m, int(k)).isoformat()].append(LABEL[s["t"]])
    want = (dt.date(year + 1, 3, 31) - dt.date(year, 4, 1)).days + 1
    if len(seen) != want:
        raise ValueError(f"{Path(path).name}：日付が {len(seen)} 日しかありません（{want} 日のはず）")
    return days


def expected(rules, d):
    out = []
    for c in CATS:
        r = rules[c]
        if d.weekday() in r["w"] and ("n" not in r or (d.day - 1) // 7 + 1 in r["n"]):
            out.append(c)
    return out


def pdf_of(folder, slug):
    fs = sorted(Path(folder).glob(f"{slug}*.pdf"))
    if not fs:
        raise ValueError(f"{slug}….pdf がありません")
    return fs[-1]


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14201" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(DAYS_PAGE))
    if "町名別収集区域" not in page:
        plan.problem(f"{DAYS_PAGE} の町名別収集区域が見つかりません（ページがかわった？）")
    plan.add(DAYS_PAGE, dest / "収集日.html", page.encode("utf-8"))
    page = web.text(web.get(CAL_PAGE))
    plan.add(CAL_PAGE, dest / "分別収集カレンダー.html", page.encode("utf-8"))
    for slug in DISTRICTS:
        hits = [u for u, label in web.links(page, CAL_PAGE) if re.search(rf"/{slug}{year}[^/]*\.pdf$", u)]
        if not hits:
            plan.problem(f"{CAL_PAGE} に {slug}{year}….pdf（{DISTRICTS[slug]}の {year}年度のカレンダー）が見つかりません")
            continue
        plan.add(hits[0], dest / hits[0].rsplit("/", 1)[1])


def make_calendar(folder, year):
    folder = Path(folder)
    rules, towns = read_page(folder / "収集日.html")
    problems, schedules = [], {}
    for slug, name in DISTRICTS.items():
        days = read_pdf(pdf_of(folder, slug), year)
        moved, odd = {}, []
        for k in sorted(days):
            d = dt.date.fromisoformat(k)
            got, want = sorted(days[k]), sorted(expected(rules[name], d))
            if got != want:
                odd.append(f"{k}（{WD[d.weekday()]}）PDF {got or 'なし'}・曜日 {want or 'なし'}")
                if not (k[5:] >= "12-25" or k[5:] <= "01-05"):
                    problems.append(f"{name}：{odd[-1]}")
        print(f"  {name}：曜日の決まりとちがう日 {len(odd)}（{'、'.join(odd)}）")
        schedules[name] = {"rules": {c: say(rules[name][c]) for c in CATS},
                           "days": {k: [c for c in CATS if c in v] for k, v in sorted(days.items()) if v}, "moved": moved}
    zy = zip_yomi()
    areas, names = [], set()
    for district, t in towns:
        base = re.sub(r"\d+丁目$", "", t)
        n = RENAME.get(t, t)
        if n in names:
            problems.append(f"同じ町名が2回：{n}")
        names.add(n)
        areas.append({"n": n, "s": district, "y": zy.get(base) or kana.yomi(base)})
    print(f"横須賀市：地区 {len(areas)}（町名）・収集日の組み合わせ {len(schedules)}")
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"カレンダーと曜日の決まりが合わないところが {len(problems)} あります")
    # 年末年始の休み：1月1日をはさんで、どの地区にも収集のない日が続くところ
    empty = lambda d: all(not schedules[n]["days"].get(d.isoformat()) for n in schedules)
    a = b = dt.date(year + 1, 1, 1)
    while empty(a - dt.timedelta(days=1)):
        a -= dt.timedelta(days=1)
    while empty(b + dt.timedelta(days=1)):
        b += dt.timedelta(days=1)
    off = [a.isoformat(), b.isoformat()]
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": off, "tentative": False}}
