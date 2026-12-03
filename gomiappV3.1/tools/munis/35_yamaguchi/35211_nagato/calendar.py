"""山口県 長門市（35211）：地区ごとの「ごみ収集カレンダー」（令和8年度、PDF 11件）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「ごみ収集カレンダー（令和8年度版）/ ごみの分け方・出し方」 https://www.city.nagato.yamaguchi.jp/soshiki/8/66178.html
  に、地区ごとのカレンダー PDF（長門地区 A-1・A-2・B-1・B-2・C-1・C-2、三隅地区、日置地区-1・-2、油谷 第1・第2ブロック）がある。

PDF の形（11件とも同じ形。A3 横2ページ、1ページに3か月×2段）:
  文字は取り出せない（数字も図形）。日付のマスが区分の色でぬってある（周南市と同じ「色のマス」）。
  マスの位置（GRID）は11件とも同じなので、ページを画像にして、マスのすみの色を読む。
  - 6週ある月は、5段目のマスが斜めに2つに分かれている（「24/31」）。左上が上の日、右下が下の日。
  - 油谷は、1つのマスが上下2色のことがある（ビン・缶・ペットボトルと燃えないごみの日が同じ日、
    燃えるごみと粗大ごみの日が同じ日）。マスの右上と右下の色を読む。
  - 区分の色は PDF ごとに凡例がちがう（三隅地区だけ、ほかと区分の分け方と色がちがう）：下の PDFS の colors。
  - 油谷の粗大ごみは、ブロックの中で3つ（①②③）に分かれて日がちがう。マスの色では①〜③が分からないので、
    カレンダーの下の「粗大ごみ収集日」の表を書き写して YUYA_BIG に持たせ、マスの色の日とくらべる（ちがえば止める）。
    三隅地区の粗大ごみは、上地区（赤）・下地区（灰色）でマスの色がちがうので、色で読む。
  読んだ日は、凡例の「毎週○曜日」「第○○曜日」から作った日とくらべ、ちがう日を表示する（祝日・年末年始の休み。止めない）。

フォルダ（元データ/35_山口県/35211_長門市/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー_<名前>.pdf（11件。名前は下の PDFS）
"""
import collections
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.nagato.yamaguchi.jp"
PAGE = SITE + "/soshiki/8/66178.html"
WD = "月火水木金土日"          # Python の weekday() の順

# マスの色（PDF の塗りの色を 0〜255 にしたもの）
YELLOW, GREEN, PINK, BLUE = (255, 241, 0), (195, 217, 78), (246, 191, 215), (126, 206, 244)
PEACH, RED, GRAY = (252, 226, 186), (236, 109, 101), (211, 211, 212)
WHITE = (255, 255, 255)

# 長門・日置・油谷の凡例：燃えるごみ・古紙・衣類・プラスチック袋・紙製容器包装類＝黄、燃えないごみ・電池類＝ピンク、
#                        ビン・缶・ペットボトル＝黄緑、粗大ごみ＝水色
STD = {YELLOW: "可燃資源", PINK: "不燃電池", GREEN: "びん缶ペット", BLUE: "粗大"}
# 三隅地区の凡例：燃えるごみ（生ごみ等）・プラスチック製容器包装類＝うすだいだい、紙製容器包装類・古紙・衣類＝黄、
#                ペットボトル・缶＝黄緑、ビン＝ピンク、燃えないごみ＝水色、粗大ごみ 上地区＝赤・下地区＝灰色
MISUMI = {PEACH: "可燃プラ", YELLOW: "紙古紙", GREEN: "ペット缶", PINK: "ビン", BLUE: "不燃M", RED: "粗大上", GRAY: "粗大下"}

# (ファイルの名前, 地域, 凡例のルール（区分 → 曜日の書き方。粗大は日付の一覧）, 色, 出す時刻)
# 凡例のルールは PDF の右上の表を書き写したもの（読んだ日とくらべるため。毎年見なおす）
PDFS = {
    "長門A-1": ("長門地区", {"可燃資源": "月・木", "不燃電池": "2金", "びん缶ペット": "1・3火", "粗大": ["4/4", "7/4", "10/3", "1/9"]}, STD, [7, 0]),
    "長門A-2": ("長門地区", {"可燃資源": "月・木", "不燃電池": "3金", "びん缶ペット": "2・4火", "粗大": ["6/6", "9/5", "12/5", "3/6"]}, STD, [7, 0]),
    "長門B-1": ("長門地区", {"可燃資源": "火・金", "不燃電池": "2月", "びん缶ペット": "1・3水", "粗大": ["4/11", "7/11", "10/10", "1/16"]}, STD, [7, 0]),
    "長門B-2": ("長門地区", {"可燃資源": "火・金", "不燃電池": "1月", "びん缶ペット": "2・4水", "粗大": ["6/13", "9/12", "12/12", "3/13"]}, STD, [7, 0]),
    "長門C-1": ("長門地区", {"可燃資源": "水・土", "不燃電池": "3月", "びん缶ペット": "2・4木", "粗大": ["6/26", "9/25", "12/25", "3/26"]}, STD, [7, 0]),
    "長門C-2": ("長門地区", {"可燃資源": "水・土", "不燃電池": "4月", "びん缶ペット": "1・3木", "粗大": ["4/24", "7/24", "10/23", "1/22"]}, STD, [7, 0]),
    "三隅": ("三隅地区", {"可燃プラ": "月・金", "紙古紙": "水", "ペット缶": "1・3木", "ビン": "2・4木", "不燃M": "1火", "粗大上": "2火", "粗大下": "3火"}, MISUMI, [8, 0]),
    "日置-1": ("日置地区", {"可燃資源": "月・木", "不燃電池": "3土", "びん缶ペット": "1・3水", "粗大": ["5/2", "8/1", "11/7", "2/6"]}, STD, [8, 30]),
    "日置-2": ("日置地区", {"可燃資源": "火・金", "不燃電池": "4土", "びん缶ペット": "2・4水", "粗大": ["5/9", "8/8", "11/14", "2/13"]}, STD, [8, 30]),
    "油谷1": ("油谷地区", {"可燃資源": "月・木", "不燃電池": "3水", "びん缶ペット": "1・3水"}, STD, [7, 0]),
    "油谷2": ("油谷地区", {"可燃資源": "火・金", "不燃電池": "4水", "びん缶ペット": "2・4水"}, STD, [7, 0]),
}
NEED = ["カレンダーのページ.html"] + [f"カレンダー_{k}.pdf" for k in PDFS]
# 市のページのリンクの文字の頭 → ファイルの名前
LINK = {"長門地区A-1": "長門A-1", "長門地区A-2": "長門A-2", "長門地区B-1": "長門B-1", "長門地区B-2": "長門B-2",
        "長門地区C-1": "長門C-1", "長門地区C-2": "長門C-2", "三隅地区": "三隅", "日置地区-1": "日置-1", "日置地区-2": "日置-2",
        "油谷第1ブロック": "油谷1", "油谷第2ブロック": "油谷2"}

# 油谷の粗大ごみ（カレンダーの下の「粗大ごみ収集日」の表を書き写したもの。令和8年度）
YUYA_BIG = {
    "油谷1": [("①", "久富・新別名地区", ["5/11", "8/6", "11/5", "2/1"]),
              ("②", "河原・蔵小田地区", ["5/14", "8/10", "11/9", "2/4"]),
              ("③", "伊上地区", ["5/18", "8/13", "11/12", "2/8"])],
    "油谷2": [("①", "宇津賀（小田を除く）・田久道・白木・久津地区", ["5/21", "8/17", "11/16", "2/18"]),
              ("②", "小田・中ノ森・川尻東西地区", ["5/25", "8/20", "11/19", "2/22"]),
              ("③", "大和・大浦東西・油谷・南方・本郷・山崎・水岬・上野東西地区", ["5/28", "8/24", "11/30", "2/25"])],
}

# 地区（アプリの地区）：(地域, 地区名, PDF, 説明（市のページ・カレンダーの対象の書き方）, 粗大の分け方)
AREAS = [
    ("長門地区", "A-1", "長門A-1", "上郷区、下郷区、下川西区、後ヶ迫区、上ノ原区、開作区、境川区、上川西全区、板持全区、河原区", None),
    ("長門地区", "A-2", "長門A-2", "俵山全区、渋木全区、真木区、門前区、湯本区、三ノ瀬区、殿台区、小河内区、大河内区", None),
    ("長門地区", "B-1", "長門B-1", "江良区、中山区、藤中区、緑ヶ丘区、正明市1区・2区", None),
    ("長門地区", "B-2", "長門B-2", "田屋区、駅前区、湊全区、正明市3・4・5区", None),
    ("長門地区", "C-1", "長門C-1", "白潟全区、祇園町、南町、栄町、本町、北本町、洲崎町、今浦町、鍛冶屋町、中新町、新町、幸町、旭町、錦町、新屋敷町、新開町、鳥越1・2区", None),
    ("長門地区", "C-2", "長門C-2", "通全区、大泊区、青海区、大日比区", None),
    ("三隅地区", "上地区（中村・土手・久原以東）", "三隅", "粗大ごみは上地区の日（第2火曜日）", "粗大上"),
    ("三隅地区", "下地区（野波瀬・向山・豊原以西）", "三隅", "粗大ごみは下地区の日（第3火曜日）", "粗大下"),
    ("日置地区", "日置地区-1", "日置-1", "長崎、黄波戸、矢ヶ浦、茅刈、黄波戸口、堀田、亀山、亀山団地、川原（峠山地区を除く）、日置中村、東坂本、西坂本、炭床、北山、野田北、野田南、長行、雨乞", None),
    ("日置地区", "日置地区-2", "日置-2", "古市、上城、大内山上、大内山下、畑、国広、真口、新市、農士園、小野地、狩宿、一円、向田、川原（峠山地区）", None),
] + [("油谷地区", f"第{k[-1]}ブロック{no}（{who}）", k, ("菱海、蔵小田地区" if k == "油谷1" else "宇津賀、川尻、向津具地区") + f"のうち{who}（粗大ごみ{no}）", no)
     for k in ("油谷1", "油谷2") for no, who, _ in YUYA_BIG[k]]

# よみ（kana.yomi で読めないもの）
YOMI = {"A-1": "えーいち", "A-2": "えーに", "B-1": "びーいち", "B-2": "びーに", "C-1": "しーいち", "C-2": "しーに",
        "上地区（中村・土手・久原以東）": "かみちく", "下地区（野波瀬・向山・豊原以西）": "しもちく",
        "日置地区-1": "へきちく1", "日置地区-2": "へきちく2"}

# マスの位置（ポイント）。月のかたまりの左はし（3列）と、日付の1段目の上（2段）。マスは 52.91 × 35.72
BLOCK_X = [24.19, 415.61, 809.00]
BLOCK_Y = [144.77, 369.96]
CW, CH = 52.91, 35.72
ZOOM = 3


def nf(t):
    return unicodedata.normalize("NFKC", t)


def fiscal_days(year):
    d = dt.date(year, 4, 1)
    while d <= dt.date(year + 1, 3, 31):
        yield d
        d += dt.timedelta(days=1)


def md(year, s):
    m, d = map(int, s.split("/"))
    return dt.date(year if m >= 4 else year + 1, m, d)


def hit(spec, d):
    """spec：「月・木」（毎週）か「1・3火」（第1・3火曜日）"""
    if spec[0].isdigit():
        return WD[d.weekday()] == spec[-1] and str((d.day - 1) // 7 + 1) in spec[:-1].split("・")
    return WD[d.weekday()] in spec.split("・")


def say(spec):
    if isinstance(spec, list):
        return "年4回（" + "・".join(f"{s.split('/')[0]}月{s.split('/')[1]}日" for s in spec) + "）"
    return f"毎月第{spec[:-1]}{spec[-1]}曜日" if spec[0].isdigit() else f"毎週{spec}曜日"


def color_of(px, colors):
    best, dist = None, 1e9
    for c in list(colors) + [WHITE]:
        dd = sum((a - b) ** 2 for a, b in zip(c, px)) ** 0.5
        if dd < dist:
            best, dist = c, dd
    if dist > 40:
        return "?"
    return colors.get(best)


def read_pdf(path, year, colors):
    """日付 → 区分の集合"""
    doc = pymupdf.open(path)
    if len(doc) != 2:
        raise SystemExit(f"{path.name}：ページが {len(doc)} です（2ページのはず）")
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    out = {}
    for pno, page in enumerate(doc):
        pix = page.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM))

        def at(x, y):
            return color_of(pix.pixel(int(x * ZOOM), int(y * ZOOM)), colors)

        for bi in range(6):
            y0m, m = months[pno * 6 + bi]
            bx, by = BLOCK_X[bi % 3], BLOCK_Y[bi // 3]
            first = dt.date(y0m, m, 1)
            col0 = (first.weekday() + 1) % 7      # 日曜はじまり
            ndays = ((dt.date(y0m + (m == 12), m % 12 + 1, 1)) - first).days
            for day in range(1, ndays + 1):
                idx = col0 + day - 1
                row, col = idx // 7, idx % 7
                # 6段目の日は5段目のマスの右下。そのマスの5段目の日は左上
                split = row == 5 or (row == 4 and idx + 7 < col0 + ndays)
                r = min(row, 4)
                x0, y0 = bx + col * CW, by + r * CH
                x1, y1 = x0 + CW, y0 + CH
                if split:
                    pts = [(x0 + 2.5, y0 + 2.5)] if row == 4 else [(x1 - 2.5, y1 - 2.5)]
                else:
                    pts = [(x1 - 3, y0 + 3), (x1 - 3, y1 - 3)]
                cats = set()
                for x, y in pts:
                    c = at(x, y)
                    if c == "?":
                        raise SystemExit(f"{path.name} {y0m}/{m}/{day}：マスの色が凡例にありません（{pix.pixel(int(x * ZOOM), int(y * ZOOM))}）")
                    if c:
                        cats.add(c)
                out[dt.date(y0m, m, day)] = cats
    return out


def expected(year, legend):
    exp = collections.defaultdict(set)
    for d in fiscal_days(year):
        for c, spec in legend.items():
            if isinstance(spec, list):
                if d in {md(year, s) for s in spec}:
                    exp[d].add(c)
            elif hit(spec, d):
                exp[d].add(c)
    return exp


def make_calendar(folder, year):
    folder = Path(folder)
    read = {}
    for key, (region, legend, colors, cut) in PDFS.items():
        days = read_pdf(folder / f"カレンダー_{key}.pdf", year, colors)
        exp = expected(year, legend)
        diff = []
        for d in fiscal_days(year):
            got, want = days.get(d, set()), exp.get(d, set())
            if got != want:
                diff.append(f"{d.month}/{d.day}({WD[d.weekday()]}) " + " ".join(
                    [f"-{c}" for c in sorted(want - got)] + [f"+{c}" for c in sorted(got - want)]))
        print(f"{key}：凡例とちがう日 {len(diff)}：" + "、".join(diff))
        read[key] = days
    # 油谷の粗大ごみ：マスの水色の日と、書き写した表の日が同じか
    for key, rows in YUYA_BIG.items():
        blue = sorted(d for d, cs in read[key].items() if "粗大" in cs)
        table = sorted(md(year, s) for _, _, ds in rows for s in ds)
        if blue != table:
            raise SystemExit(f"{key}：粗大ごみの日（マス {blue}）が、書き写した表（{table}）と合いません")

    schedules, areas = {}, []
    for region, name, key, desc, big in AREAS:
        _, legend, colors, cut = PDFS[key]
        days, rules = {}, {}
        yuya = {no: [md(year, s) for s in ds] for no, _, ds in YUYA_BIG.get(key, [])}
        for d, cs in sorted(read[key].items()):
            cs = set(cs)
            if key in YUYA_BIG and "粗大" in cs and d not in yuya[big]:
                cs.discard("粗大")
            if key == "三隅":
                cs -= {"粗大上", "粗大下"} - {big}
            if cs:
                days[d.isoformat()] = [c for c in ORDER if c in cs]
        for c, spec in legend.items():
            if key == "三隅" and c in ("粗大上", "粗大下") and c != big:
                continue
            rules[c] = say(spec)
        if key in YUYA_BIG:
            rules["粗大"] = "年4回（" + "・".join(f"{d.month}月{d.day}日" for d in yuya[big]) + "）"
        skey = f"{region}：{name}"
        schedules[skey] = {"rules": {c: rules[c] for c in ORDER if c in rules}, "days": days, "moved": {}, "cut": cut}
        a = {"r": region, "n": name, "s": skey, "y": YOMI.get(name) or kana.yomi(re.sub(r"（.*?）", "", name)), "d": desc}
        areas.append(a)
    print(f"長門市：地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}


ORDER = ["可燃資源", "可燃プラ", "紙古紙", "びん缶ペット", "ペット缶", "ビン", "不燃電池", "不燃M", "粗大", "粗大上", "粗大下"]


def download(year, dest, web, plan):
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    if f"令和{year - 2018}年度" not in nf(page):
        plan.problem(f"{PAGE} が令和{year - 2018}年度のページではありません（新しい年度のページを探す）")
        return
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    links = web.links(page, PAGE)
    for head, key in LINK.items():
        found = [u for u, label in links if u.endswith(".pdf") and nf(label).replace(" ", "").lstrip("〇○").startswith(head)]
        if found:
            plan.add(found[0], dest / f"カレンダー_{key}.pdf")
        else:
            plan.problem(f"{PAGE} に「{head}」のカレンダー PDF が見つかりません")
