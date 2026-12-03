"""山口県 田布施町（35343）：「ごみ収集日程表」（令和8年度、Aコース・Bコース・小行司コースの PDF 3件）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

町のサイトのつくり（令和8年度）:
  「収集日程表（田布施）」 https://www.town.tabuse.lg.jp/soshiki/35/1281.html （熊南総合事務組合のページ）に、
  コース（Aコース・Bコース・小行司コース）ごとの、地区（城南・東田布施・西田布施・麻郷・麻里府）とごみステーションの名前の一覧と、
  コースごとの PDF（「令和8年度Aコースごみ収集日程表」など）がある。

PDF の形（3件とも同じ形。1ページ、横 1323.8×929.8）:
  右下に 4月〜3月のカレンダー（3列×4段）。月のかたまりは 幅209.4×高さ154.7、左上が (666.2, 251.6)。
  文字も数字も図形（取り出せない）。収集日は数字の下の色の図形（マーク）で、凡例は
    Aコース・Bコース：ピンクの四角＝燃えるごみ、オレンジの丸＝缶・金属、緑の五角形＝古紙・古着、黒の台形＝びん（ガラスびん）、
                      赤紫の三角＝ペットボトル、青の四角＝ガレキ・ガラス・陶器
    小行司コース：ピンクの四角＝燃えるごみ、オレンジの丸＝ガレキ・ガラス・陶器／びん／缶・金属、緑の五角形＝ペットボトル／古紙・古着
  マークの色とマスの位置（日曜はじまり、5段。6週目の日は5段目に「23/30」「24/31」のように2つ入る）で読む。
  2つ入ったマスのマークは、まん中なら2日とも、左上によっていれば上の日、右下によっていれば下の日（画像で見くらべた）。
  知らない色のマーク・日付のないマスのマークがあれば止める。

フォルダ（元データ/35_山口県/35343_田布施町/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー_A.pdf・カレンダー_B.pdf・カレンダー_小行司.pdf
"""
import collections
import datetime as dt
import html
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.town.tabuse.lg.jp"
PAGE = SITE + "/soshiki/35/1281.html"
WD = "月火水木金土日"
COURSES = ["A", "B", "小行司"]
NEED = ["カレンダーのページ.html"] + [f"カレンダー_{c}.pdf" for c in COURSES]
REGIONS = ["城南", "東田布施", "西田布施", "麻郷", "麻里府", "小行司"]
YOMI = {"城南": "じょうなん", "東田布施": "ひがしたぶせ", "西田布施": "にしたぶせ", "麻郷": "おごう", "麻里府": "まりふ", "小行司": "こぎょうじ"}

# マークの色（0〜255）→ 区分
MARKS_AB = {(244, 180, 208): "可燃", (237, 108, 0): "缶金属", (0, 136, 66): "古紙", (0, 0, 0): "ビン",
            (191, 0, 108): "ペット", (0, 104, 183): "ガレキ"}
MARKS_KO = {(244, 180, 208): "可燃", (237, 108, 0): "小不燃", (0, 136, 66): "小資源"}
ORDER = ["可燃", "ガレキ", "ビン", "缶金属", "ペット", "古紙", "小不燃", "小資源"]
X0, Y0, BW, BH = 666.2, 251.6, 209.4, 154.7
COL0, CW = 3.0, 29.4          # かたまりの左から 3.0 で日曜のマス、マスの幅 29.4
ROW0, RH = 40.0, 22.8         # かたまりの上から 40.0 で1段目、段の高さ 22.8


def nf(t):
    return unicodedata.normalize("NFKC", t)


def nth(d):
    return (d.day - 1) // 7 + 1


def marks(page, colors):
    """カレンダーの中のマーク（色の図形）：(中心 x, 中心 y, 区分, 幅, 高さ)"""
    out = []
    for d in page.get_drawings():
        if not d.get("fill"):
            continue
        r = d["rect"]
        if r.x0 < X0 - 2 or r.y0 < Y0 or r.y1 > Y0 + 4 * BH + 2:
            continue
        c = tuple(round(v * 255) for v in d["fill"])
        if not (12 < r.width < 30 and 8 < r.height < 26):      # 2つ入ったマスのマークは小さい（B の 8/24 のびん 16.5×9.6）
            continue
        if c == (0, 0, 0) and not (r.width > 14 and r.height < 17.5):
            continue                      # 黒い図形は台形（びん）だけ。「月」の字などは除く
        cat = colors.get(c)
        if cat is None:
            if c in ((255, 255, 255),):
                continue
            raise SystemExit(f"マークの色 {c} が区分の表にありません（{r}）")
        out.append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, cat, r.width, r.height))
    return out


def read_pdf(path, year, colors, log):
    doc = pymupdf.open(path)
    if len(doc) != 1:
        raise SystemExit(f"{path.name}：ページが {len(doc)}（1のはず）")
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    out = collections.defaultdict(set)
    for cx, cy, cat, w, h in marks(doc[0], colors):
        bc, br = int((cx - X0) // BW), int((cy - Y0) // BH)
        if not (0 <= bc < 3 and 0 <= br < 4):
            continue
        y0m, m = months[br * 3 + bc]
        lx, ly = cx - X0 - bc * BW, cy - Y0 - br * BH
        col = int((lx - COL0) // CW)
        row = int((ly - ROW0) // RH)
        if not (0 <= col < 7 and 0 <= row < 5):
            raise SystemExit(f"{path.name} {m}月：マスの外のマーク（{lx:.1f}, {ly:.1f}）")
        first = dt.date(y0m, m, 1)
        ndays = (dt.date(y0m + (m == 12), m % 12 + 1, 1) - first).days
        day = row * 7 + col - (first.weekday() + 1) % 7 + 1
        days = [day] if 1 <= day <= ndays else []
        if row == 4 and day + 7 <= ndays:          # 6週目の日が入ったマス（23/30 など）
            ox = lx - COL0 - (col + 0.5) * CW
            oy = ly - ROW0 - (row + 0.5) * RH
            if ox < -2 and oy < -2:
                days = [day]
            elif ox > 2 and oy > 2:
                days = [day + 7]
            else:
                days = [day, day + 7]
            log.append(f"{path.name} {m}/{day}・{day + 7} のマス：{cat}（ずれ {ox:.1f}, {oy:.1f}）→ " + "・".join(f"{m}/{x}" for x in days))
        if not days:
            raise SystemExit(f"{path.name} {m}月：日付のないマス（{row}段目・{col}列目）にマークがあります")
        for x in days:
            out[dt.date(y0m, m, x)].add(cat)
    return out


def describe(days):
    """読んだ日の並びから、決まりの文を作る"""
    ds = sorted(days)
    if not ds:
        return ""
    wds = sorted({d.weekday() for d in ds})
    main = [w for w in wds if sum(1 for d in ds if d.weekday() == w) >= 40]
    if main:
        other = any(d.weekday() not in main for d in ds)
        return "毎週" + "・".join(WD[w] for w in main) + "曜日" + ("（年末年始などで変わる日はカレンダーのとおり）" if other else "")
    pairs = collections.Counter((nth(d), d.weekday()) for d in ds)
    common = sorted([k for k, n in pairs.items() if n >= 9], key=lambda k: (k[1], k[0]))
    if common and len({w for _, w in common}) == 1:
        txt = "毎月第" + "・".join(str(n) for n, _ in common) + WD[common[0][1]] + "曜日"
        if len(ds) != sum(pairs[k] for k in common):
            txt += "（月により変わる日はカレンダーのとおり）"
        return txt
    months = collections.Counter((d.year, d.month) for d in ds)
    if len(months) == 12 and set(months.values()) == {1}:
        return "月1回（日はカレンダーのとおり）"
    if len(months) == 12 and max(months.values()) <= 2:
        return "月1回（月により2回。日はカレンダーのとおり）"
    return f"年{len(ds)}回（" + "・".join(f"{d.month}月{d.day}日" for d in ds) + "）"


def read_members(path):
    """町のページ：コース → [(地区, [ごみステーションの名前…])]"""
    t = Path(path).read_text(encoding="utf-8")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    text = nf(html.unescape(re.sub(r"<[^>]+>", "\n", t)))
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    out, cur = {}, None
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^(A|B|小行司)コース", ln)
        if m:
            cur = m.group(1)
            out[cur] = []
            if cur == "小行司":
                out[cur].append(("小行司", [w for w in lines[i + 1].split(",") if w]))
                i += 2
                continue
        elif cur and ln.endswith("地区") and ln[:-2] in REGIONS and i + 1 < len(lines):
            out[cur].append((ln[:-2], [w for w in lines[i + 1].split(",") if w]))
            i += 2
            continue
        elif ln == "ダウンロード":
            break
        i += 1
    if set(out) != set(COURSES) or not all(out.values()):
        raise SystemExit(f"カレンダーのページのコースの一覧が読めません：{out}")
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    members = read_members(folder / "カレンダーのページ.html")
    schedules, areas, log = {}, [], []
    for c in COURSES:
        days = read_pdf(folder / f"カレンダー_{c}.pdf", year, MARKS_KO if c == "小行司" else MARKS_AB, log)
        rules = {k: describe([d for d, cs in days.items() if k in cs]) for k in ORDER if any(k in cs for cs in days.values())}
        schedules[c] = {"rules": rules, "days": {d.isoformat(): [k for k in ORDER if k in cs] for d, cs in sorted(days.items()) if cs},
                        "moved": {}}
        for region, names in members[c]:
            areas.append({"r": region, "n": f"{c}コース", "s": c, "y": YOMI[region], "d": "・".join(names)})
        print(f"{c}コース：" + "、".join(f"{k} {sum(1 for cs in days.values() if k in cs)}回" for k in ORDER if k in rules))
    for x in log:
        print("  " + x)
    print(f"田布施町：地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}


def download(year, dest, web, plan):
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    links = web.links(page, PAGE)
    for c in COURSES:
        head = f"令和{year - 2018}年度{c}コースごみ収集日程表"
        found = [u for u, label in links if u.endswith(".pdf") and nf(label).replace(" ", "").startswith(head)]
        if found:
            plan.add(found[0], dest / f"カレンダー_{c}.pdf")
        else:
            plan.problem(f"{PAGE} に「{head}」の PDF が見つかりません（まだ出ていないか、ページが変わった）")
