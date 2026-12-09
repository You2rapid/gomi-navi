"""神奈川県 寒川町（14321）：e-Stat の町丁 → アプリの地区（区域1〜4）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14321_寒川町/地図/r2ka14321.kml

町のページ「ごみ分別収集日程表」の区域の説明（TOWNS）のとおり。
  ・宮山は目久尻川の北と南、岡田・大曲は県道45号（丸子中山茅ヶ崎線）の東と西、一之宮9丁目は一部で区域が分かれる。
    町の説明は川や道で分けていて丁目と合わないので、これらは候補2つ（e-Stat の境界は丁目まで）。
"""
import re

TOWN_SEARCH = True
KAN = "一二三四五六七八九"
TOWNS = {"倉見": [1], "宮山": [1, 2], "小動": [2], "小谷": [2], "岡田": [2, 3], "大蔵": [3], "中瀬": [3],
         "大曲": [3, 4], "一之宮": [4], "一之宮9": [3, 4], "田端": [4]}


def town_info(towns, cal):
    names = [a["n"] for a in cal["areas"]]
    idx = {int(re.match(r"区域(\d)", n)[1]): i for i, n in enumerate(names)}
    out, miss = [], []
    for t in towns:
        m = re.fullmatch(r"(.+?)([一二三四五六七八九])丁目", t["name"])
        base, ch = (m[1], KAN.index(m[2]) + 1) if m else (t["name"], None)
        hit = TOWNS.get(f"{base}{ch}") or TOWNS.get(base) or []
        if not hit:
            miss.append(t["name"])
        out.append({"c": [idx[k] for k in hit]})
    if miss:
        raise ValueError(f"寒川町：区域が決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
