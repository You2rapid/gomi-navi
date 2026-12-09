"""神奈川県 海老名市（14215）：「資源とごみの収集曜日」（6つの地区）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

海老名市の収集日は6つの地区（町名のまとまり）ごとに**曜日**で決まる（月〜土。祝日も収集）。
  ・ふだんの曜日：冊子「資源とごみの分別ガイド」（`../品目/分別ガイド.pdf`）の2ページの表（文字）を読む（read_guide）。
    地区別の収集曜日 PDF（`chikubetsu2〜5.pdf`）は画像なので、目で見て同じことを確かめた。
  ・モデル事業（令和8年10月5日から1年間）：北部（東柏ケ谷・柏ケ谷・望地）と南部（杉久保・社家・…・本郷）は、
    燃やせないごみ・資源物各種が隔週（「第2、4、5火曜」など）、空いた週に落ち葉・雑草（集積所）。
    モデル事業用の収集曜日 PDF（`modelhokubuyoko.pdf`・`modelnanbuyoko.pdf`。文字で読める）の見出しと品目を読む（read_model）。
    「第1、3火曜」は、その月の1回目・3回目の火曜日。10月4日までは、ふだんの曜日。
  ・年末年始（YEAR_END）：市のページ「令和8年度 年末年始のごみ収集日程」と地区ごとの PDF（`年末年始_<番号>.pdf`）。
    12月29日まで通常、12月30日は燃やせるごみのある地区（5・6）だけ収集、12月31日〜1月3日は休み、1月4日から通常。
    （注意）地区1・6の年末年始の PDF は、モデル事業の前の曜日（毎週の燃やせないごみ）で書かれている。ここではモデル事業の曜日にした（README の「人がやること」）。
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.ebina.kanagawa.jp"
DAY_PAGE = SITE + "/guide/kurashi/wakekata/1012417.html"
YE_PAGE = SITE + "/guide/kurashi/1014998.html"
GUIDE = "分別ガイド.pdf"   # 元データ/…/14215_海老名市/品目/
MODELS = {"modelhokubuyoko.pdf": "東柏ケ谷・柏ケ谷・望地", "modelnanbuyoko.pdf": "杉久保・社家・中野・門沢橋・上河内・中河内・本郷"}
MODEL_START = {2026: "2026-10-05"}
NEED = ["収集曜日.html", "modelhokubuyoko.pdf", "modelnanbuyoko.pdf", "年末年始.html"]
WD = "月火水木金土日"
CATS = ["もえる", "もえない", "資源", "落ち葉", "紙布", "ペット", "容器プラ", "油"]
WORD = {"燃やせるごみ": ["もえる"], "燃やせないごみ": ["もえない"], "資源物各種": ["資源"], "ペットボトル": ["ペット"], "紙・布": ["紙布"],
        "容プラ": ["容器プラ"], "使用済み食用油": ["油"], "缶・びん": ["資源"], "家庭用金物類": ["資源"], "その他プラスチック": ["資源"],
        "蛍光管・電球・乾電池": ["資源"], "小型電気製品": ["資源"], "落ち葉": ["落ち葉"], "雑草": ["落ち葉"], "紙": ["紙布"], "布": ["紙布"],
        "容器包装プラスチック": ["容器プラ"]}
# 年末年始：休みの日と、12/30 に収集する地区（燃やせるごみだけ）
YEAR_END = {2026: {"off": ("2026-12-31", "2027-01-03"), "partial": {"2026-12-30": (["河原口・さつき町・中新田・今里", "杉久保・社家・中野・門沢橋・上河内・中河内・本郷"], ["もえる"])}}}


def lines(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = re.sub(r"[\x00-\x1f]", "", "".join(s["text"] for s in ln["spans"])).strip()
            if t:
                x0, y0, x1, y1 = ln["bbox"]
                out.append((t, (x0 + x1) / 2, (y0 + y1) / 2, x0))
    return out


def read_guide(folder):
    """冊子2ページの表 → {地区名: {曜日: [区分]}}"""
    import pymupdf
    page = pymupdf.open(Path(folder).parent / "品目" / GUIDE)[1]
    ls = lines(page)
    head = {t: x for t, x, y, _ in ls if t in tuple(WD[:6]) and 140 < y < 165}
    if len(head) != 6:
        raise ValueError(f"分別ガイドの表の見出しが読めません：{head}")
    left = min(head.values()) - 30
    names = sorted((y, t) for t, x, y, x0 in ls if x0 < left and 165 < y < 510)
    groups = []
    for y, t in names:
        if groups and y - groups[-1][-1][0] < 15:
            groups[-1].append((y, t))
        else:
            groups.append([(y, t)])
    cent = [sum(y for y, _ in g) / len(g) for g in groups]
    out = {"".join(t for _, t in g).rstrip("・"): {} for g in groups}
    keys = list(out)
    for t, x, y, x0 in ls:
        if x0 < left or not 165 < y < 510:
            continue
        if t not in WORD:
            raise ValueError(f"分別ガイドの表の「{t}」がわかりません")
        d = min(head, key=lambda k: abs(head[k] - x))
        i = min(range(len(cent)), key=lambda k: abs(cent[k] - y))
        out[keys[i]].setdefault(d, []).extend(WORD[t])
    return out


def read_model(folder, fname):
    """モデル事業の PDF → [(曜日, 回目の集合 / None, [区分])]"""
    import pymupdf
    page = pymupdf.open(Path(folder) / fname)[0]
    ls = lines(page)
    heads = sorted((x, t) for t, x, y, _ in ls if 60 < y < 80 and re.fullmatch(r"[月火水木金土]|第.+曜", t))
    # 列のはば：見出しの色の四角（1つの四角に見出しが2つあるときは、見出しのあいだで分ける）
    boxes = sorted((g["rect"].x0, g["rect"].x1) for g in page.get_drawings()
                   if g.get("fill") and 55 < g["rect"].y0 < 70 and g["rect"].height > 30)
    bounds = []
    for i, (x, t) in enumerate(heads):
        b0, b1 = next((a, b) for a, b in boxes if a <= x <= b)
        same = [hx for hx, _ in heads if b0 <= hx <= b1]
        if len(same) == 2:
            mid = sum(same) / 2
            b0, b1 = (b0, mid) if x < mid else (mid, b1)
        bounds.append((b0, b1))
    cols = [[] for _ in heads]
    for t, x, y, x0 in ls:
        if 118 < y < 170 and t.startswith("・") and len(t) > 1:
            i = next(k for k, (b0, b1) in enumerate(bounds) if b0 <= x0 + 2 < b1)
            cols[i] += WORD[t[1:]]
    out = []
    for (x, t), cs in zip(heads, cols):
        m = re.fullmatch(r"第(.+)(.)曜", t)
        if m:
            nth = {int(n) for n in re.findall(r"\d", t.translate(str.maketrans("１２３４５", "12345")))}
            out.append((m[2], nth, sorted(set(cs), key=CATS.index)))
        else:
            out.append((t, None, sorted(set(cs), key=CATS.index)))
    return out


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"zips": {}}
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14215" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"]).replace("ヶ", "ケ")
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ン" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    raw = web.get(DAY_PAGE)
    plan.add(DAY_PAGE, dest / "収集曜日.html", raw)
    base = SITE + "/_res/projects/default_project/_page_/001/012/417/"
    for f in ("modelhokubuyoko.pdf", "modelnanbuyoko.pdf", "chikubetsu2.pdf", "chikubetsu3.pdf", "chikubetsu4.pdf", "chikubetsu5.pdf"):
        plan.add(base + f, dest / f)
    plan.add(YE_PAGE, dest / "年末年始.html")


def make_calendar(folder, year):
    folder = Path(folder)
    ye = YEAR_END.get(year)
    if ye is None:
        raise ValueError(f"{year}年度の年末年始が calendar.py の YEAR_END にありません")
    guide = read_guide(folder)
    if len(guide) != 6:
        raise ValueError(f"分別ガイドの地区が6つではありません：{list(guide)}")
    models = {MODELS[f]: read_model(folder, f) for f in MODELS}
    start = MODEL_START.get(year, f"{year}-04-01")
    zy = zip_yomi()
    schedules, areas = {}, []
    d0, d1 = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    for name, week in guide.items():
        model = models.get(name)
        days, d = {}, d0
        while d <= d1:
            k, w = d.isoformat(), WD[d.weekday()]
            if model and k >= start:
                nth = (d.day - 1) // 7 + 1
                cs = [c for wd, n, cl in model if wd == w and (n is None or nth in n) for c in cl]
            else:
                cs = list(week.get(w, []))
            if ye["off"][0] <= k <= ye["off"][1]:
                cs = []
            for pk, (who, keep) in ye["partial"].items():
                if k == pk:
                    cs = [c for c in cs if name in who and c in keep]
            if cs:
                days[k] = sorted(set(cs), key=CATS.index)
            d += dt.timedelta(days=1)
        rules = {}
        for c in CATS:
            ws = [w for w in WD if c in week.get(w, [])]
            old = f"毎週{'・'.join(ws)}曜日" if ws else ""
            if model:
                wds = [wd for wd, n, cl in model if c in cl and n is None]
                ms = ([f"毎週{'・'.join(wds)}曜日"] if wds else []) +                      [f"第{'・'.join(map(str, sorted(n)))}{wd}曜日" for wd, n, cl in model if c in cl and n]
                new = "・".join(ms)
                if new != old:
                    new += "（10月5日から" + (f"。それまでは{old}" if old else "") + "）"
                rules[c] = new
            elif old:
                rules[c] = old
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        for t in name.split("・"):
            y = zy.get(t.replace("ヶ", "ケ")) or kana.yomi(t)
            areas.append({"n": t, "s": name, "y": y})
    print(f"海老名市：地区 {len(areas)}・日程 {len(schedules)}・モデル事業 {start} から・年末年始 {ye['off'][0]}〜{ye['off'][1]}")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": list(ye["off"]), "tentative": False}}
