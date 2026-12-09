"""神奈川県 厚木市（14212）：e-Stat の町丁 → アプリの地区（市の「お住まいの収集日程一覧」の町名）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14212_厚木市/地図/r2ka14212.kml

  ・市の町名（「中町」「王子2～3丁目」「温水の一部（ひばり自治会）」「温水（ひばり自治会を除く）」など）の町名の部分が
    e-Stat の町丁の町名と同じ地区を候補にする。丁目が書いてある地区（王子）は、その丁目だけ。
  ・自治会などで分かれる町（温水・船子・岡田・恩名・関口・三田南）は、両方の地区を候補にする（e-Stat の町丁より細かくは分けない）。
  ・「森の里紅葉台」「飯山南」は e-Stat（令和2年）の町丁にない（あとからできた町名）。地図では選べないが、町名の検索では出る。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def estat(t):
    t = loose(t)
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t)
    if not m:
        return t, None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def key(a):
    """地区 → (町名, 丁目の集合 / None)"""
    n = loose(a["n"])
    m = re.search(r"(\d+)(?:[～~〜](\d+))?丁目", n)
    town = re.sub(r"\(.*?\)|の一部|\d.*", "", n)
    if not m:
        return town, None
    return town, set(range(int(m[1]), int(m[2] or m[1]) + 1))


def town_info(towns, cal):
    keys = [key(a) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, k) in enumerate(keys) if tw == town and (k is None or ch in k)]
        if not c:
            miss.append(t["name"])
        out.append({"c": c})
    print(f"  厚木市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
