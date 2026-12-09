"""神奈川県 逗子市（14208）：e-Stat の町丁 → アプリの地区（北・東地区／南・西地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14208_逗子市/地図/r2ka14208.kml

市のページ「ごみと資源物の収集日(カレンダー)」の地区割り（TOWNS）のとおり。
  ・桜山4丁目・5丁目は番地で2つの地区に分かれるので、候補は2つ（e-Stat の境界は丁目まで）。
  ・丁目のない「桜山」（e-Stat にある小さな区域）も、どちらか決められないので候補2つ。
"""
import re

TOWN_SEARCH = True
KAN = "一二三四五六七八九"
N, S = "北・東地区", "南・西地区"
TOWNS = {
    "久木": {1: [N], 2: [N], 3: [N], 4: [S], 5: [N], 6: [N], 7: [N], 8: [N], 9: [N]},
    "桜山": {1: [S], 2: [S], 3: [S], 4: [N, S], 5: [N, S], 6: [S], 7: [S], 8: [S], 9: [S], None: [N, S]},
    "沼間": N, "池子": N, "山の根": N, "逗子": S, "小坪": S, "新宿": S,
}


def town_info(towns, cal):
    names = [a["n"] for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        m = re.fullmatch(r"(.+?)([一二三四五六七八九])丁目", t["name"])
        base, ch = (m[1], KAN.index(m[2]) + 1) if m else (t["name"], None)
        v = TOWNS.get(base)
        hit = [v] if isinstance(v, str) else (v or {}).get(ch, [])
        if not hit:
            miss.append(t["name"])
        out.append({"c": [names.index(h) for h in hit]})
    if miss:
        raise ValueError(f"逗子市：地区が決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
