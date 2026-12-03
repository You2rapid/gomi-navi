"""山口県 平生町（35344）：「ごみ収集日程表」（令和8年度、Cコース・Dコースの PDF 2件）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

町のサイトのつくり（令和8年度）:
  「ごみ収集日程表」 https://www.town.hirao.lg.jp/soshiki/kankyo/gomi/seikatsu/teiki_shushu/1485234595373.html に、
  「R8-Cコース（主に平生地区）」「R8-Dコース（主に大野・曽根・佐賀地区）」の PDF がある。ステーション・自治会とコースの一覧はない。
  「4月から10月までの祝日に燃えるごみの回収日があった場合は回収、11月から3月までの祝日は回収しない」（日程表のとおり）。

PDF の形（田布施町の日程表と同じ形で、A4 横 841.9×595.3 に縮めたもの。35343_tabuse/calendar.py のまね）:
  右下に 4月〜3月のカレンダー（3列×4段）。月の見出しの帯（横長の塗り4本）の位置から、かたまりの位置と大きさ（田布施町の何倍か）を決める。
  文字も数字も図形（取り出せない）。収集日は数字の下の色の図形（マーク）で、凡例は
    ピンクの四角＝燃えるごみ、オレンジの丸＝缶・金属、緑の五角形＝古紙・古着、黒の台形＝びん（ガラスびん）、
    赤紫の三角＝ペットボトル、青の四角＝ガレキ・ガラス・陶器
  ピンク・青の四角は、いくつかの四角を1つの図形にまとめてあることがある → 図形の中の四角を1つずつ読む。
  6週目の日は5段目に「23/30」「24/31」のように2つ入る。マークがまん中なら2日とも、左上によっていれば上の日、右下によっていれば下の日。
  知らない色のマーク・日付のないマスのマークがあれば止める。

フォルダ（元データ/35_山口県/35344_平生町/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー_C.pdf・カレンダー_D.pdf
"""
import collections
import datetime as dt
import html
import re
import unicodedata
from pathlib import Path

import pymupdf

PAGE = "https://www.town.hirao.lg.jp/soshiki/kankyo/gomi/seikatsu/teiki_shushu/1485234595373.html"
WD = "月火水木金土日"
COURSES = ["C", "D"]
NEED = ["カレンダーのページ.html"] + [f"カレンダー_{c}.pdf" for c in COURSES]

# マークの色（0〜255）→ 区分
MARKS_AB = {(244, 180, 208): "可燃", (237, 108, 0): "缶金属", (0, 136, 66): "古紙", (0, 0, 0): "ビン",
            (191, 0, 108): "ペット", (0, 104, 183): "ガレキ"}
ORDER = ["可燃", "ガレキ", "ビン", "缶金属", "ペット", "古紙"]
# かたまりの中の位置（田布施町の日程表 1323.8×929.8 の大きさで。かたまりの幅 209.4 に対する割合で縮める）
BW0 = 209.4
COL0, CW = 3.0, 29.4          # かたまりの左から 3.0 で日曜のマス、マスの幅 29.4
ROW0, RH = 40.0, 22.8         # かたまりの上から 40.0 で1段目、段の高さ 22.8


def nf(t):
    return unicodedata.normalize("NFKC", t)


def nth(d):
    return (d.day - 1) // 7 + 1


def blocks(page):
    """月の見出しの帯（横長の塗り4本）→ かたまりの左上 (X0, Y0)、幅 BW、高さ BH、田布施町の日程表の何倍か"""
    W = page.rect.width
    by = collections.defaultdict(set)
    for d in page.get_drawings():
        r = d["rect"]
        if d.get("fill") and r.x0 > W * 0.45 and r.width > W * 0.4 and 8 < r.height < 30:
            by[tuple(round(v * 255) for v in d["fill"])].add((round(r.x0, 0), round(r.y0, 1), round(r.x1, 0)))
    groups = [sorted(v, key=lambda b: b[1]) for v in by.values() if len(v) == 4]     # 同じ色の帯が4本
    if len(groups) != 1:
        raise SystemExit(f"月の見出しの帯（同じ色の4本）が見つかりません：{dict(by)}")
    bands = groups[0]
    x0, x1 = bands[0][0], bands[0][2]
    bw = (x1 - x0) / 3
    bh = (bands[3][1] - bands[0][1]) / 3
    return x0, bands[0][1], bw, bh, bw / BW0


def shapes(page):
    """塗りの図形：(四角, 色)。四角だけの図形は、中の四角を1つずつ"""
    for d in page.get_drawings():
        if not d.get("fill"):
            continue
        c = tuple(round(v * 255) for v in d["fill"])
        if d["items"] and all(it[0] == "re" for it in d["items"]):
            for it in d["items"]:
                yield it[1], c
        else:
            yield d["rect"], c


def marks(page, colors, geo):
    """カレンダーの中のマーク（色の図形）：(中心 x, 中心 y, 区分)"""
    X0, Y0, BW, BH, s = geo
    out = []
    for r, c in shapes(page):
        if r.x0 < X0 - 2 or r.y0 < Y0 or r.y1 > Y0 + 4 * BH + 2:
            continue
        if not (12 * s < r.width < 30 * s and 8 * s < r.height < 26 * s):   # 2つ入ったマスのマークは小さい
            continue
        if c == (0, 0, 0) and not (r.width > 14 * s and r.height < 17.5 * s):
            continue                      # 黒い図形は台形（びん）だけ。「月」の字などは除く
        cat = colors.get(c)
        if cat is None:
            if c == (255, 255, 255):
                continue
            raise SystemExit(f"マークの色 {c} が区分の表にありません（{r}）")
        out.append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, cat))
    return out


def read_pdf(path, year, colors, log):
    doc = pymupdf.open(path)
    if len(doc) != 1:
        raise SystemExit(f"{path.name}：ページが {len(doc)}（1のはず）")
    geo = blocks(doc[0])
    X0, Y0, BW, BH, s = geo
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    out = collections.defaultdict(set)
    for cx, cy, cat in marks(doc[0], colors, geo):
        bc, br = int((cx - X0) // BW), int((cy - Y0) // BH)
        if not (0 <= bc < 3 and 0 <= br < 4):
            continue
        y0m, m = months[br * 3 + bc]
        lx, ly = (cx - X0 - bc * BW) / s, (cy - Y0 - br * BH) / s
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


AREA_D = {"C": "主に平生地区", "D": "主に大野・曽根・佐賀地区"}
YOMI = {"C": "しー", "D": "でぃー"}


def read_courses(path):
    """町のページの「R8-Cコース（主に平生地区）」などのリンクの文字 → コース → 説明"""
    t = nf(html.unescape(re.sub(r"<[^>]+>", " ", Path(path).read_text(encoding="utf-8"))))
    out = {}
    for c in COURSES:
        m = re.search(rf"{c}コース[（(]([^）)]+)[）)]", t)
        if not m:
            raise SystemExit(f"カレンダーのページに「{c}コース（…）」がありません")
        out[c] = m.group(1).strip()
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    desc = read_courses(folder / "カレンダーのページ.html")
    schedules, areas, log = {}, [], []
    for c in COURSES:
        days = read_pdf(folder / f"カレンダー_{c}.pdf", year, MARKS_AB, log)
        rules = {k: describe([d for d, cs in days.items() if k in cs]) for k in ORDER if any(k in cs for cs in days.values())}
        if "可燃" in rules:
            rules["可燃"] += "（11月〜3月の祝日は収集しない）"
        schedules[c] = {"rules": rules, "days": {d.isoformat(): [k for k in ORDER if k in cs] for d, cs in sorted(days.items()) if cs},
                        "moved": {}}
        areas.append({"n": f"{c}コース", "s": c, "y": YOMI[c], "d": desc[c] + "（境目のあたりは町に確かめる）"})
        print(f"{c}コース：" + "、".join(f"{k} {sum(1 for cs in days.values() if k in cs)}回" for k in ORDER if k in rules))
    for x in log:
        print("  " + x)
    print(f"平生町：地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}


def download(year, dest, web, plan):
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    links = web.links(page, PAGE)
    for c in COURSES:
        head = f"R{year - 2018}-{c}コース"
        found = [u for u, label in links if u.endswith(".pdf") and nf(label).replace(" ", "").startswith(head)]
        if found:
            plan.add(found[0], dest / f"カレンダー_{c}.pdf")
        else:
            plan.problem(f"{PAGE} に「{head}」の PDF が見つかりません（まだ出ていないか、ページが変わった）")
