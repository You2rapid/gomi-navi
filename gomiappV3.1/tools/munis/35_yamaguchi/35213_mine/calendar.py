"""山口県 美祢市（35213）：「美祢市ごみ収集カレンダー」（令和8年度、地域ごとの PDF 3件）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「家庭ごみの出し方一覧」 https://www2.city.mine.lg.jp/useful/gomidashi/4770.html
  に「令和8年度 美祢市ごみ収集カレンダー（美祢地域版・美東地域版・秋芳地域版）」の PDF がある。

PDF の形（A3 たて。文字が取り出せる）:
  1ページ目の下半分に 12か月のカレンダー（4か月×3段）。マスに日付の数字と、札（文字の入った色の四角）がある。
  - 美祢地域版：札は地区の名前だけ（「A地区」「B-1」「A-1・A-2」…）。区分は札の色で分かる
    （凡例：固形燃料化できるごみ＝うすいだいだい、衣類＝ピンク、びん類・プラ類・その他＝黄緑、缶類・金属類＝黄、申し込んで収集する粗大ごみ＝こい黄土色）。
    「A地区」は A-1〜A-4 のみな、「A-1・A-2」はその2つ。粗大ごみの札（「粗大ごみ(可燃)」「粗大ごみ(不燃)」）は美祢地域のみな。
    2ページ目は「美祢地域家庭ごみ収集地区割表」（地区 A-1〜C-3 と、その町・自治会の名前、区分ごとの第○曜日）。
  - 美東地域版：札は「地区の名前（全地区・赤郷・真長田・大田・綾木）」の行と「区分の名前（透明びん・缶類…）」の行。
  - 秋芳地域版：札は区分の名前だけ（地域で1つの日程）。
  右上の「申し込んで収集する粗大ごみ」の表（収集日・受付期間）は文字で読める。美東地域版はカレンダーのマスに粗大ごみの札がないので、
  この表の収集日を入れる（美祢・秋芳はマスの札とこの表が同じか確かめる）。
  祝日も、カレンダーのマスに札がある日は収集する（4/29・5/4 など）。年末年始は「12/31～1/3（美祢は 1/1～1/3）は、収集はありません」。

読み方：文字を1字ずつ取り出し、月のかたまり（「2026年 4月」の見出し）と曜日の見出しの位置で、どのマス（日付）の字かを決める。
  1つのマスの字を行ごとにつないで札の文字にし、札の色は、字の下にある塗りの四角の色。
  読んだ日は、地区割表・凡例の「第○曜日」から作った日とくらべ、ちがう日を表示する（止めない。1月の振替など）。

フォルダ（元データ/35_山口県/35213_美祢市/<年度>年度/）に置くもの:
  ごみのページ.html・カレンダー_美祢.pdf・カレンダー_美東.pdf・カレンダー_秋芳.pdf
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

SITE = "https://www2.city.mine.lg.jp"
PAGE = SITE + "/useful/gomidashi/4770.html"
WD = "月火水木金土日"
REGIONS = ["美祢", "美東", "秋芳"]
NEED = ["ごみのページ.html"] + [f"カレンダー_{r}.pdf" for r in REGIONS]

# 区分（calendar.js の区分の名前）
ORDER = ["可燃", "衣類", "びんプラ", "缶金属", "粗大可燃", "粗大不燃",
         "東布団", "東透明", "東茶色", "東その他", "東缶", "東硬質", "東不燃", "東金属", "東衣類", "東雑誌", "東新聞", "東段ボール", "東ペット", "東粗大",
         "秋透明", "秋茶色", "秋その他", "秋缶", "秋不燃", "秋粗大"]

# 美祢地域版：札の色（0〜255）→ 区分（凡例と、マスの札の色）
MINE_COLORS = {(245, 209, 197): "可燃", (243, 139, 181): "衣類", (201, 222, 169): "びんプラ", (250, 237, 93): "缶金属", (126, 120, 44): "粗大"}
# 美東・秋芳：札の文字 → 区分
TOU_LABELS = {"固形燃料化できるごみ": "可燃", "布団・革製品": "東布団", "透明びん": "東透明", "茶色びん": "東茶色", "その他びん": "東その他",
              "缶類": "東缶", "硬質プラ": "東硬質", "固形燃料化できないごみ": "東不燃", "金属類": "東金属", "衣類・毛布類": "東衣類",
              "雑誌・紙類": "東雑誌", "新聞・広告": "東新聞", "段ボール": "東段ボール", "ペットボトル": "東ペット"}
TOU_AREAS = ["全地区", "赤郷・真長田", "大田・綾木"]
AKI_LABELS = {"固形燃料化できるごみ": "可燃", "透明びん": "秋透明", "茶色びん": "秋茶色", "その他びん": "秋その他", "缶類": "秋缶",
              "固形燃料化できないごみ": "秋不燃", "申し込み粗大ごみ": "秋粗大"}

# 美祢地域の地区（地区割表を書き写したもの。毎年見なおす）：
# (地区, 見出し, 対象（地区割表の書き方）, びん類・プラ類・その他, 缶類・金属類, 衣類（偶数月・奇数月, 第○月曜日）)
# 第○曜日は、読んだ日とくらべるため（ちがう日は表示するだけ）。「※1月は…」は J1 に書く
MINE_AREAS = [
    ("A-1", "伊佐町東部", "枴田、二神、上・下上野、矢口、空河内、上・下杉谷、椎木畑、上・下内川、内川団地、上・下曽原、広下、権坊、江藤区、東・中・西丸山、野崎、興産社宅、北川、北川荘、牛明、徳定、桜ヶ丘、小林、通り山、河原町、河本、古町、奥河原、正法寺、畜産試験場公舎", "3金", "1金", (0, 1)),
    ("A-2", "伊佐町西部", "上・中・下万倉地、万倉地団地、第1・2万倉地、上・下南横町、上町社宅、上町、東町、日の出町、恵比須町、北横町、本町、新町、中市、西本町、稲荷町、上・下田町、森時住宅、促進住宅、下村上・下、南原、東中峠、岩奥、広信、引塚、上・下堀越、堂下、根越", "3水", "1水", (0, 1)),
    ("A-3", "大嶺町西分", "大嶺町西分", "2土", "4土", (1, 1)),
    ("A-4", "東厚保町・西厚保町", "東厚保町・西厚保町", "4火", "2火", (1, 1)),
    ("B-1", "大嶺町東分 東部", "国行町・東・西、坪美、長ヶ坪、向原、向原団地、曽根住宅、曽根上・中・下、堤、工業高校住宅、上領、下領東・西、上領住宅、中村原団地、池尻台、池尻台1区、サンコーポラス大嶺、吉則台", "1木", "3木", (0, 2)),
    ("B-2", "大嶺町東分西部", "中村住宅、宗高、中村上・下、駅前通、前川通、吉則町上1～3区、吉則町中・下、吉則上・下、日永、日永住宅、東渋倉、東渋倉団地", "1土", "3土", (1, 2)),
    ("B-3", "大嶺町東分", "下領住宅1～5区、来福台1～8丁目", "2水", "4水", (1, 2)),
    ("C-1", "於福町", "於福町", "1火", "3火", (0, 3)),
    ("C-2", "大嶺町北分・大嶺町奥分", "大嶺町北分・大嶺町奥分", "2木", "4木", (1, 3)),
    ("C-3", "豊田前町", "豊田前町", "4金", "2金", (1, 3)),
]
MINE_BURN = {"A": "月・木", "B": "火・金", "C": "水・土"}
# 地区割表の「※1月は…」（1月だけ曜日がかわる）。区分 → 1月の第○曜日（None は1月の収集なし）
J1 = {("A-1", "びんプラ"): "4金", ("A-1", "缶金属"): "2金", ("A-3", "びんプラ"): "3土", ("A-3", "缶金属"): "5土",
      ("A-4", "びんプラ"): None, ("B-2", "びんプラ"): "2土", ("B-2", "缶金属"): "4土",
      ("C-3", "びんプラ"): "5金", ("C-3", "缶金属"): "3金"}
# 美東の地区（カレンダーの札の名前）
TOU_AREA_LIST = [("赤郷・真長田", "あかごう・まながた"), ("大田・綾木", "おおた・あやぎ")]


def nf(t):
    return unicodedata.normalize("NFKC", t)


def fiscal_days(year):
    d = dt.date(year, 4, 1)
    while d <= dt.date(year + 1, 3, 31):
        yield d
        d += dt.timedelta(days=1)


def nth(d):
    return (d.day - 1) // 7 + 1


def near(c, colors, tol=12):
    best = min(colors, key=lambda k: sum((a - b) ** 2 for a, b in zip(k, c)))
    return colors[best] if sum((a - b) ** 2 for a, b in zip(best, c)) ** 0.5 <= tol else None


# ---------- PDF のカレンダーを読む ----------

def read_cells(path, year):
    """日付 → [(札の文字, 札の色)]（マスの上から順）"""
    page = pymupdf.open(path)[0]
    chars = []
    spans = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                t = "".join(c["c"] for c in s["chars"])
                spans.append((s, t))
                if "収集" in t or t.lstrip().startswith(("※", "「", "振り替え", "正月")):
                    continue          # カレンダーの中の注意書き（「1/1～1/3は、収集はありません。」など）は札ではない
                for c in s["chars"]:
                    x0, y0, x1, y1 = c["bbox"]
                    chars.append({"c": c["c"], "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "size": s["size"], "bbox": c["bbox"]})
    # 月の見出し：「2026」（12pt）の右の数字（20pt）と「月」
    heads = []
    for s, t in spans:
        if round(s["size"]) == 20 and t.strip().isdigit():
            m = int(t)
            yr = [u for v, u in spans if round(v["size"]) == 12 and u.strip() in (str(year), str(year + 1))
                  and abs(v["bbox"][3] - s["bbox"][3]) < 6 and 0 < s["bbox"][0] - v["bbox"][2] < 25]
            if yr:
                y = int(yr[0])
                left = [v["bbox"][0] for v, u in spans if u.strip() == yr[0].strip() and abs(v["bbox"][3] - s["bbox"][3]) < 6 and 0 < s["bbox"][0] - v["bbox"][2] < 25][0]
                heads.append({"y": y, "m": m, "x0": left - 4, "top": s["bbox"][3]})
    if len(heads) != 12:
        raise SystemExit(f"{path.name}：月の見出しが {len(heads)}（12のはず）")
    heads.sort(key=lambda h: (round(h["top"]), h["x0"]))
    for h in heads:
        same = sorted(o["x0"] for o in heads if abs(o["top"] - h["top"]) < 5)
        i = same.index(h["x0"])
        h["x1"] = same[i + 1] if i + 1 < len(same) else page.rect.width
        below = sorted({round(o["top"]) for o in heads if o["top"] > h["top"] + 20})
        h["bottom"] = below[0] - 25 if below else page.rect.height - 20
    # 塗りの四角（札）
    fills = [(d["rect"], tuple(round(v * 255) for v in d["fill"])) for d in page.get_drawings()
             if d.get("fill") and 6 < d["rect"].height < 30 and d["rect"].width < 70]

    def fill_at(x, y):
        hit = [(r.width * r.height, c) for r, c in fills if r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1]
        return min(hit)[1] if hit else None

    out = {}
    for h in heads:
        inb = [c for c in chars if h["x0"] <= c["x"] < h["x1"] and h["top"] < c["y"] < h["bottom"]]
        # 曜日の見出し
        wds = [c for c in inb if c["c"] in WD and c["y"] < h["top"] + 22 and abs(c["size"] - 10) < 0.6]
        cols = sorted(wds, key=lambda c: c["x"])
        if [c["c"] for c in cols] not in (list("月火水木金"), list("月火水木金土")):
            raise SystemExit(f"{path.name} {h['m']}月：曜日の見出しが読めません {[c['c'] for c in cols]}")
        xs = [c["x"] for c in cols]
        w = xs[1] - xs[0]
        bounds = [xs[0] - w / 2] + [(a + b) / 2 for a, b in zip(xs, xs[1:])] + [xs[-1] + w / 2]
        wy = max(c["y"] for c in cols)

        def col_of(x):
            for i in range(len(xs)):
                if bounds[i] <= x < bounds[i + 1]:
                    return i
            return None

        body = [c for c in inb if c["y"] > wy + 5]
        # 同じ行で、すぐ右どうしの数字をつなぐ
        # 日付の数字の大きさ＝いちばん上の数字の大きさ（札の「A-2」などの数字は大きさがちがう）
        top = min((c for c in body if c["c"].isdigit()), key=lambda c: c["y"])
        isday = lambda c: c["c"].isdigit() and abs(c["size"] - top["size"]) < 0.1  # noqa: E731
        digits = sorted([c for c in body if isday(c)], key=lambda c: (round(c["y"]), c["x"]))
        nums = []
        for c in digits:
            if nums and abs(nums[-1]["y"] - c["y"]) < 2 and -1.5 < c["bbox"][0] - nums[-1]["x1"] < 2 and col_of(c["x"]) == nums[-1]["col"]:
                nums[-1]["t"] += c["c"]
                nums[-1]["x1"] = c["bbox"][2]
            else:
                nums.append({"t": c["c"], "y": c["y"], "top": c["bbox"][1], "x1": c["bbox"][2], "col": col_of(c["x"])})
        used = set()
        rows = sorted({round(n["top"]) for n in nums})
        for n in nums:
            d = dt.date(h["y"], h["m"], int(n["t"]))
            if WD[d.weekday()] != cols[n["col"]]["c"]:
                raise SystemExit(f"{path.name} {d}：曜日の列が合いません（{cols[n['col']]['c']}）")
            r = rows.index(round(n["top"]))
            y_end = rows[r + 1] if r + 1 < len(rows) else h["bottom"]
            n["box"] = (bounds[n["col"]], bounds[n["col"] + 1], n["top"] - 1, y_end - 1)
            n["date"] = d
        if len({n["date"] for n in nums}) != len(nums):
            raise SystemExit(f"{path.name} {h['m']}月：同じ日付が2つあります")
        for n in nums:
            x0, x1, y0, y1 = n["box"]
            inside = [c for c in body if x0 <= c["x"] < x1 and y0 < c["y"] < y1 and not (isday(c) and c["y"] < n["y"] + 3)]
            lines = []
            for c in sorted(inside, key=lambda c: (c["y"], c["x"])):
                if lines and abs(lines[-1][0] - c["y"]) < 4:
                    lines[-1][1].append(c)
                else:
                    lines.append([c["y"], [c]])
            labels = []
            for y, cs in lines:
                cs.sort(key=lambda c: c["x"])
                t = nf("".join(c["c"] for c in cs)).replace(" ", "").replace("　", "")
                if t:
                    labels.append((t, fill_at(cs[len(cs) // 2]["x"], y)))
            out[n["date"]] = labels
    return out


def read_big_table(path):
    """右上の「申し込んで収集する粗大ごみ」の表の収集日（文字で読む）：見出し（なければ ""）→ [(月, 日)]"""
    page = pymupdf.open(path)[0]
    out = {}
    blocks = [b for b in page.get_text("blocks") if b[0] > 940 and b[1] < 340]
    titles = sorted([(b[1], nf(b[4]).strip().split("\n")[0]) for b in blocks if "粗大ごみ" in b[4] and "申し込んで" not in b[4]])
    for b in blocks:
        t = nf(b[4])
        ds = re.findall(r"(\d+)月\s*(\d+)日", t)
        if len(ds) == 4 and b[0] < 1022:          # いちばん左の列が収集日
            title = ""
            for ty, tt in titles:
                if ty < b[1]:
                    title = tt
            out.setdefault(title, []).extend((int(m), int(d)) for m, d in ds)
    return out


def md(year, m, d):
    return dt.date(year if m >= 4 else year + 1, m, d)


# ---------- 収集日の決まりの文（地区割表・凡例の書き方）と、読んだ日とのくらべ ----------

def spec_hit(spec, d):
    if spec[0].isdigit():
        return WD[d.weekday()] == spec[-1] and str(nth(d)) in spec[:-1].split("・")
    return WD[d.weekday()] in spec.split("・")


def spec_say(spec):
    return f"毎月第{spec[:-1]}{spec[-1]}曜日" if spec[0].isdigit() else f"毎週{spec}曜日"


def describe(days):
    """読んだ日の並びから、決まりの文を作る（美東・秋芳。凡例に曜日が書いていない区分）"""
    ds = sorted(days)
    if not ds:
        return ""
    wds = sorted({d.weekday() for d in ds})
    # 毎週（年末年始の振替などで、ほかの曜日が少しあってもよい）
    main = [w for w in wds if sum(1 for d in ds if d.weekday() == w) >= 40]
    if main:
        other = any(d.weekday() not in main for d in ds)
        return "毎週" + "・".join(WD[w] for w in main) + "曜日" + ("（年末年始などで変わる日はカレンダーのとおり）" if other else "")
    # 毎月第○曜日（10回以上その日。変わる月はカレンダーのとおり）
    pairs = collections.Counter((nth(d), d.weekday()) for d in ds)
    common = sorted([k for k, n in pairs.items() if n >= 10], key=lambda k: (k[1], k[0]))
    if common and len({w for _, w in common}) == 1:
        txt = "毎月第" + "・".join(str(n) for n, _ in common) + WD[common[0][1]] + "曜日"
        if any((nth(d), d.weekday()) not in common for d in ds) or len(ds) != sum(pairs[k] for k in common):
            txt += "（月により変わる日はカレンダーのとおり）"
        return txt
    # 月に1回で、日が月ごとにちがう（硬質プラ・ペットボトルなど）
    months = collections.Counter((d.year, d.month) for d in ds)
    if len(months) == 12 and set(months.values()) == {1}:
        return "月1回（日はカレンダーのとおり）"
    # それ以外は日付を並べる
    return f"年{len(ds)}回（" + "・".join(f"{d.month}月{d.day}日" for d in ds) + "）"


def make_calendar(folder, year):
    folder = Path(folder)
    cells = {r: read_cells(folder / f"カレンダー_{r}.pdf", year) for r in REGIONS}
    bigs = {r: read_big_table(folder / f"カレンダー_{r}.pdf") for r in REGIONS}
    schedules, areas = {}, []

    # ----- 美祢地域 -----
    names = [a[0] for a in MINE_AREAS]
    got = {n: collections.defaultdict(set) for n in names}
    for d, labels in cells["美祢"].items():
        for t, col in labels:
            cat = near(col, MINE_COLORS) if col else None
            if cat is None:
                raise SystemExit(f"美祢 {d}：札「{t}」の色 {col} が凡例にありません")
            if cat == "粗大":
                m = re.fullmatch(r"粗大ごみ\((可燃|不燃)\)", t)
                if not m:
                    raise SystemExit(f"美祢 {d}：粗大ごみの札が読めません「{t}」")
                for n in names:
                    got[n][d].add("粗大可燃" if m.group(1) == "可燃" else "粗大不燃")
                continue
            m = re.fullmatch(r"([ABC])地区", t)
            if m:
                if cat != "可燃":
                    raise SystemExit(f"美祢 {d}：「{t}」の色が固形燃料化できるごみではありません")
                for n in names:
                    if n[0] == m.group(1):
                        got[n][d].add(cat)
                continue
            parts = t.split("・")
            if not all(p in names for p in parts):
                raise SystemExit(f"美祢 {d}：札「{t}」が地区の名前ではありません")
            for p in parts:
                got[p][d].add(cat)
    # 粗大ごみ：マスの札と右上の表が同じか
    tbl = bigs["美祢"]
    for kind, key in (("可燃", "粗大可燃"), ("不燃", "粗大不燃")):
        tk = [k for k in tbl if f"燃料化でき{'る' if kind == '可燃' else 'ない'}" in k]
        want = sorted(md(year, m, d) for m, d in tbl[tk[0]]) if tk else None
        have = sorted(d for d, cs in got["A-1"].items() if key in cs)
        if want != have:
            raise SystemExit(f"美祢：粗大ごみ({kind})の日がマス {have} と表 {want} でちがいます")
    for name, head, desc, bin_, can, (odd, cn) in MINE_AREAS:
        legend = {"可燃": MINE_BURN[name[0]], "びんプラ": bin_, "缶金属": can}
        diff = []
        for d in fiscal_days(year):
            want = set()
            for c, spec in legend.items():
                if d.month == 1 and (name, c) in J1:
                    s = J1[(name, c)]
                    if s and spec_hit(s, d):
                        want.add(c)
                elif spec_hit(spec, d):
                    want.add(c)
            if d.month % 2 == (1 if odd else 0) and d.weekday() == 0 and nth(d) == cn:
                want.add("衣類")
            have = got[name].get(d, set()) - {"粗大可燃", "粗大不燃"}
            if have != want:
                diff.append(f"{d.month}/{d.day}({WD[d.weekday()]}) " + " ".join([f"-{c}" for c in sorted(want - have)] + [f"+{c}" for c in sorted(have - want)]))
        print(f"美祢 {name}：地区割表とちがう日 {len(diff)}：" + "、".join(diff))
        rules = {"可燃": spec_say(MINE_BURN[name[0]])}
        for c, spec in (("びんプラ", bin_), ("缶金属", can)):
            r = spec_say(spec)
            if (name, c) in J1:
                s = J1[(name, c)]
                r += f"（1月は第{s[:-1]}{s[-1]}曜日）" if s else "（1月の収集はありません）"
            rules[c] = r
        rules["衣類"] = f"{'奇数' if odd else '偶数'}月の第{cn}月曜日"
        for key, kind in (("粗大可燃", "る"), ("粗大不燃", "ない")):
            ds = sorted(d for d, cs in got[name].items() if key in cs)
            rules[key] = "申し込み制。年4回（" + "・".join(f"{d.month}月{d.day}日" for d in ds) + "）"
        skey = f"美祢地域：{name}"
        schedules[skey] = {"rules": {c: rules[c] for c in ORDER if c in rules},
                           "days": {d.isoformat(): [c for c in ORDER if c in cs] for d, cs in sorted(got[name].items()) if cs},
                           "moved": {}, "cut": [8, 0]}
        areas.append({"r": "美祢地域", "n": f"{name}地区（{head}）", "s": skey,
                      "y": kana.yomi(head.replace(" ", "")), "d": desc})

    # ----- 美東地域 -----
    tgot = {n: collections.defaultdict(set) for n, _ in TOU_AREA_LIST}
    for d, labels in cells["美東"].items():
        text = "".join(t for t, _ in labels)
        toks = re.findall("|".join(map(re.escape, sorted(TOU_AREAS + list(TOU_LABELS) + ["固形燃料化", "できるごみ", "できないごみ", "茶色びん"], key=len, reverse=True))), text)
        rest = re.sub("|".join(map(re.escape, sorted(TOU_AREAS + list(TOU_LABELS), key=len, reverse=True))), "", text)
        if rest:
            raise SystemExit(f"美東 {d}：読めない札「{rest}」（{text}）")
        who = None
        toks = re.findall("|".join(map(re.escape, sorted(TOU_AREAS + list(TOU_LABELS), key=len, reverse=True))), text)
        for t in toks:
            if t in TOU_AREAS:
                who = t
                continue
            if who is None:
                raise SystemExit(f"美東 {d}：地区のない札「{t}」")
            for n, _ in TOU_AREA_LIST:
                if who == "全地区" or who == n:
                    tgot[n][d].add(TOU_LABELS[t])
            who = who  # 次の地区の札まで同じ地区
    # 粗大ごみ：右上の表の収集日（マスに札がない）
    tb = [v for v in bigs["美東"].values()]
    if len(tb) != 1 or len(tb[0]) != 4:
        raise SystemExit(f"美東：粗大ごみの表が読めません {bigs['美東']}")
    tou_big = [md(year, m, d) for m, d in tb[0]]
    for n, _ in TOU_AREA_LIST:
        for d in tou_big:
            tgot[n][d].add("東粗大")
    for n, y in TOU_AREA_LIST:
        days = tgot[n]
        rules = {}
        for c in ORDER:
            ds = [d for d, cs in days.items() if c in cs]
            if ds:
                rules[c] = ("申し込み制。" if c == "東粗大" else "") + describe(ds)
        skey = f"美東地域：{n}"
        schedules[skey] = {"rules": rules, "days": {d.isoformat(): [c for c in ORDER if c in cs] for d, cs in sorted(days.items()) if cs},
                           "moved": {}, "cut": [7, 30]}
        areas.append({"r": "美東地域", "n": n, "s": skey, "y": y, "d": f"美東地域の「{n}」（カレンダーの札の地区の名前）"})
        print(f"美東 {n}：" + "、".join(f"{c} {len([1 for cs in days.values() if c in cs])}回" for c in ORDER if c in rules))

    # ----- 秋芳地域 -----
    agot = collections.defaultdict(set)
    for d, labels in cells["秋芳"].items():
        text = "".join(t for t, _ in labels)
        keys = sorted(AKI_LABELS, key=len, reverse=True)
        rest = re.sub("|".join(map(re.escape, keys)), "", text)
        if rest:
            raise SystemExit(f"秋芳 {d}：読めない札「{rest}」（{text}）")
        for t in re.findall("|".join(map(re.escape, keys)), text):
            agot[d].add(AKI_LABELS[t])
    tb = list(bigs["秋芳"].values())
    want = sorted(md(year, m, d) for m, d in tb[0]) if len(tb) == 1 else None
    have = sorted(d for d, cs in agot.items() if "秋粗大" in cs)
    if want != have:
        raise SystemExit(f"秋芳：粗大ごみの日がマス {have} と表 {want} でちがいます")
    aleg = {"可燃": "月・木", "秋透明": "1火", "秋茶色": "2火", "秋その他": "3火", "秋缶": "1金", "秋不燃": "4火"}
    diff = []
    for d in fiscal_days(year):
        w = {c for c, s in aleg.items() if spec_hit(s, d)}
        if d.month == 1 and "秋缶" in w:
            w.discard("秋缶")
        if d.month == 1 and spec_hit("2金", d):
            w.add("秋缶")
        h = agot.get(d, set()) - {"秋粗大"}
        if h != w:
            diff.append(f"{d.month}/{d.day}({WD[d.weekday()]}) " + " ".join([f"-{c}" for c in sorted(w - h)] + [f"+{c}" for c in sorted(h - w)]))
    print(f"秋芳：凡例とちがう日 {len(diff)}：" + "、".join(diff))
    rules = {c: spec_say(s) for c, s in aleg.items()}
    rules["秋缶"] += "（1月は第2金曜日に振替）"
    rules["秋粗大"] = "申し込み制。年4回（" + "・".join(f"{d.month}月{d.day}日" for d in have) + "）"
    schedules["秋芳地域"] = {"rules": {c: rules[c] for c in ORDER if c in rules},
                         "days": {d.isoformat(): [c for c in ORDER if c in cs] for d, cs in sorted(agot.items()) if cs},
                         "moved": {}, "cut": [7, 30]}
    areas.append({"r": "秋芳地域", "n": "秋芳地域（全域）", "s": "秋芳地域", "y": "しゅうほうちいき",
                  "d": "秋芳地域は1つのカレンダー（地区の分けなし）"})
    print(f"美祢市：地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}


def download(year, dest, web, plan):
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "ごみのページ.html", raw)
    links = web.links(page, PAGE)
    for r in REGIONS:
        head = f"令和{year - 2018}年度美祢市ごみ収集カレンダー({r}地域版)"
        found = [u for u, label in links if u.endswith(".pdf") and nf(label).replace(" ", "").startswith(head)]
        if found:
            plan.add(found[0], dest / f"カレンダー_{r}.pdf")
        else:
            plan.problem(f"{PAGE} に「{head}」の PDF が見つかりません（まだ出ていないか、ページが変わった）")
