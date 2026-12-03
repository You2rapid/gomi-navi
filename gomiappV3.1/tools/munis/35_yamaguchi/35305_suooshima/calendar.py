"""山口県 周防大島町（35305）：「周防大島町ごみ収集カレンダー」（令和8年度、地区 A〜J の PDF 10件）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

町のサイトのつくり（令和8年度）:
  「ごみ収集カレンダー」 https://www.town.suo-oshima.lg.jp/garbage-item/search/garbage-day.php
  に、地区（A久賀・B久賀・C大島・D大島・E大島・F東和・G東和・H橘・I橘・J浮島）ごとに、自治会の名前の一覧とカレンダー PDF
  （/img/garbage/pdf/a_kuka.pdf など）がある。

PDF の形（10件とも同じ形。A4 横12ページ、ページは90度まわしてある）:
  1ページ目が表紙（地区の自治会の名前）、2〜5ページ目が出し方の説明、6〜11ページ目が 4月〜3月のカレンダー（1ページに2か月）、12ページ目が裏表紙。
  文字は図形（取り出せない。浮島だけ一部文字）だが、日付のマスが区分の色の四角（ベクトルの塗り）でぬってある。
  マスの位置：月のかたまりは左 x=45.5・右 x=455.7、曜日の見出しの行（日曜＝うすいだいだい）の下から、マスは 幅48.6×高さ72.75、日曜はじまり。
  1つのマスが上下2色・3色のこと（燃やせるごみと金属類と粗大ごみの日が同じ日など）がある → マスの中の四角をみな読む。
  区分の色（マスの色と、マスの中の文字を画像で見くらべた）：
    燃やせるごみ＝ピンク、容プラ（容器包装プラスチック）＝水色、空ビン＝うすい緑、空カン＝うすい青、他プラ（その他プラスチック）＝黄土色、
    ペットボトル＝うすい黄、埋立ごみ＝灰色、金属類＝ベージュ、粗大ごみ（有料）＝灰緑、有害ごみ＝うすい紫。
    浮島（J）だけは区分がちがい、うすい緑が「燃やせないごみ」（空カン・空ビン・ペットボトル・金属類・粗大ごみ（有料）・埋立ごみ。ページの下の用語）。
  月の名前も図形なので、6〜11ページ目を 4・5月、6・7月…2・3月 とし、色のマスがその月の日付のないマスにあれば止める。

フォルダ（元データ/35_山口県/35305_周防大島町/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー_<a_kuka など>.pdf（10件。名前は下の AREAS）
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

SITE = "https://www.town.suo-oshima.lg.jp"
PAGE = SITE + "/garbage-item/search/garbage-day.php"
WD = "月火水木金土日"

# 地区：(記号, 地域, PDF の名前, 出す時刻)。自治会の名前は町のページ（カレンダーのページ.html）から読む
AREAS = [("A", "久賀", "a_kuka", [8, 0]), ("B", "久賀", "b_kuka", [8, 0]), ("C", "大島", "c_oshima", [8, 0]),
         ("D", "大島", "d_oshima", [8, 0]), ("E", "大島", "e_oshima", [8, 0]), ("F", "東和", "f_towa", [8, 0]),
         ("G", "東和", "g_towa", [8, 0]), ("H", "橘", "h_tachibana", [8, 0]), ("I", "橘", "i_tachibana", [8, 0]),
         ("J", "浮島", "j_ukashima", [17, 0])]          # 浮島の表紙は「収集日の午後5時までに」
NEED = ["カレンダーのページ.html"] + [f"カレンダー_{a[2]}.pdf" for a in AREAS]
REGIONS = ["久賀", "大島", "東和", "橘", "浮島"]
YOMI = {"久賀": "くか", "大島": "おおしま", "東和": "とうわ", "橘": "たちばな", "浮島": "うかしま"}

# マスの色（0〜255）→ 区分
COLORS = {(250, 213, 229): "可燃", (188, 230, 251): "容プラ", (194, 227, 204): "ビン", (189, 207, 235): "カン",
          (216, 202, 148): "他プラ", (255, 249, 184): "ペット", (226, 227, 228): "埋立", (223, 215, 200): "金属",
          (189, 211, 204): "粗大", (190, 186, 221): "有害"}
# 浮島だけは、うすい緑のマスが「燃やせないごみ」（用語：燃やせないごみ＝空カン、空ビン、ペットボトル、金属類、粗大ごみ（有料）、埋立ごみ）
COLORS_J = {**COLORS, (194, 227, 204): "不燃"}
ORDER = ["可燃", "容プラ", "他プラ", "ビン", "カン", "ペット", "金属", "埋立", "不燃", "有害", "粗大"]
SUN = (251, 190, 168)                     # 曜日の見出しの「日」のマスの色
BLOCK_X = [45.5, 455.7]
CW, CH = 48.6, 72.75
PAGES = range(5, 11)                      # 4・5月 … 2・3月


def nf(t):
    return unicodedata.normalize("NFKC", t)


def nth(d):
    return (d.day - 1) // 7 + 1


def read_pdf(path, year, colors=COLORS):
    doc = pymupdf.open(path)
    if len(doc) != 12:
        raise SystemExit(f"{path.name}：ページが {len(doc)}（12のはず）")
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    out = collections.defaultdict(set)
    for k, pno in enumerate(PAGES):
        page = doc[pno]
        M = page.rotation_matrix
        fills = [(d["rect"] * M, tuple(round(v * 255) for v in d["fill"])) for d in page.get_drawings() if d.get("fill")]
        heads = sorted((r for r, c in fills if c == SUN and 40 < r.width < 60 and 10 < r.height < 25), key=lambda r: r.x0)
        if len(heads) != 2 or any(abs(h.x0 - bx) > 1.5 for h, bx in zip(heads, BLOCK_X)):
            raise SystemExit(f"{path.name} {pno + 1}ページ：曜日の見出しの位置がちがいます {heads}")
        for side, h in enumerate(heads):
            y0m, m = months[k * 2 + side]
            first = dt.date(y0m, m, 1)
            col0 = (first.weekday() + 1) % 7      # 日曜はじまり
            ndays = (dt.date(y0m + (m == 12), m % 12 + 1, 1) - first).days
            top = h.y1
            for r, c in fills:
                cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
                if not (h.x0 <= cx < h.x0 + 7 * CW and top < cy < top + 6 * CH) or r.width > CW + 1 or r.width < CW - 6 or r.height < 15:
                    continue
                cat = colors.get(c)
                if cat is None:
                    if c == (255, 255, 255) or sum(c) < 200:
                        continue          # 白・文字（黒い図形）
                    raise SystemExit(f"{path.name} {m}月：マスの色 {c} が区分の表にありません（{r}）")
                col = int((cx - h.x0) // CW)
                row = int((cy - top) // CH)
                day = row * 7 + col - col0 + 1
                if not 1 <= day <= ndays:
                    raise SystemExit(f"{path.name} {m}月：日付のないマス（{row}段目・{col}列目）に色があります（月がずれている？）")
                out[dt.date(y0m, m, day)].add(cat)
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
    common = sorted([k for k, n in pairs.items() if n >= 10], key=lambda k: (k[1], k[0]))
    if common and len({w for _, w in common}) == 1:
        txt = "毎月第" + "・".join(str(n) for n, _ in common) + WD[common[0][1]] + "曜日"
        if len(ds) != sum(pairs[k] for k in common):
            txt += "（月により変わる日はカレンダーのとおり）"
        return txt
    months = collections.Counter((d.year, d.month) for d in ds)
    if len(months) == 12 and set(months.values()) == {1}:
        return "月1回（日はカレンダーのとおり）"
    if len(months) == 12 and set(months.values()) == {2}:
        return "月2回（日はカレンダーのとおり）"
    return f"年{len(ds)}回（" + "・".join(f"{d.month}月{d.day}日" for d in ds) + "）"


def read_members(path):
    """町のページの「地区でさがす」：記号 → 自治会の名前の一覧"""
    t = Path(path).read_text(encoding="utf-8")
    t = re.sub(r"<script.*?</script>", "", t, flags=re.S)
    text = nf(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)))
    out = {}
    for key, region, _, _ in AREAS:
        m = re.search(rf"{key}{region} (.*?) {key}{region}のカレンダーはこちら", text)
        if not m:
            raise SystemExit(f"カレンダーのページに「{key}{region}」の自治会の一覧がありません")
        out[key] = [w for w in m.group(1).strip().split("・") if w]
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    members = read_members(folder / "カレンダーのページ.html")
    schedules, areas = {}, []
    for key, region, name, cut in AREAS:
        days = read_pdf(folder / f"カレンダー_{name}.pdf", year, COLORS_J if key == "J" else COLORS)
        rules = {c: describe([d for d, cs in days.items() if c in cs]) for c in ORDER if any(c in cs for cs in days.values())}
        if "粗大" in rules:
            rules["粗大"] = "有料ステッカーを貼る。" + rules["粗大"]
        skey = f"{key}{region}"
        schedules[skey] = {"rules": rules, "days": {d.isoformat(): [c for c in ORDER if c in cs] for d, cs in sorted(days.items()) if cs},
                           "moved": {}, "cut": cut}
        areas.append({"r": region, "n": f"{key}{region}", "s": skey, "y": YOMI[region],
                      "d": "・".join(members[key])})
        print(f"{skey}：" + "、".join(f"{c} {sum(1 for cs in days.values() if c in cs)}回" for c in ORDER if c in rules))
    print(f"周防大島町：地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}


def download(year, dest, web, plan):
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    links = web.links(page, PAGE)
    for key, region, name, _ in AREAS:
        found = [u for u, _ in links if u.endswith(f"/{name}.pdf")]
        if found:
            plan.add(found[0], dest / f"カレンダー_{name}.pdf")
        else:
            plan.problem(f"{PAGE} に「{key}{region}」のカレンダー PDF（{name}.pdf）が見つかりません")
