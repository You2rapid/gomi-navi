"""東京都 府中市（13206）：e-Stat の町丁 → アプリの地区（市の「ごみ・資源物の出し方カレンダー」のページの対象地域の町名）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/13_東京都/13206_府中市/地図/r2ka13206.kml

地区名は「府中町1・2丁目」「宮西町」「白糸台4丁目(車返団地は除く)」「車返団地」の形（市のページの書き方）。
  ・e-Stat の「府中町二丁目」は、地区名の丁目に 2 がある地区。なければ、丁目のない同じ町の地区（「宮西町」など）。
  ・車返団地は、市のページの「白糸台4丁目（車返団地は除く）」から白糸台4丁目にある団地なので、
    e-Stat の白糸台四丁目は「白糸台4丁目(車返団地は除く)」と「車返団地」の2つが候補（アプリで、どちらかをえらぶ）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
DANCHI = {"車返団地": ("白糸台", 4)}       # 団地の地区 → ある町丁（市のページの書き方から）


def area_keys(n):
    """地区名 → (町名, 丁目の集合 / None)"""
    n = re.sub(r"\(.*\)$", "", unicodedata.normalize("NFKC", n)).strip()
    if n in DANCHI:
        t, ch = DANCHI[n]
        return t, {ch}
    m = re.match(r"(\D+?)([\d・]+)丁目$", n)
    return (m[1], {int(x) for x in m[2].split("・")}) if m else (n, None)


def estat(t):
    t = unicodedata.normalize("NFKC", t).strip()
    m = re.fullmatch(r"(.+?)([一二三四五六七八九])丁目", t)
    return (m[1], KANJI[m[2]]) if m else (t, None)


def town_info(towns, cal):
    keys = [area_keys(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], []
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, chs) in enumerate(keys) if tw == town and chs is not None and ch in chs] if ch else []
        if not c:
            c = [i for i, (tw, chs) in enumerate(keys) if tw == town and chs is None]
        if not c:
            miss.append(t["name"])
        elif len({cal["areas"][i]["s"] for i in c}) > 1:
            multi.append(t["name"])
        out.append({"c": c})
    print(f"  府中市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(sorted(set(miss)))}）、"
          f"地域の候補が2つ以上 {len(multi)}（{'・'.join(sorted(set(multi)))}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """丁目ごとの名前（「府中町2丁目」「府中町二丁目」で探せる）と町名"""
    kan = {v: k for k, v in KANJI.items()}
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs = area_keys(a["n"])
        for k in sorted(chs or []):
            out.setdefault(f"{town}{k}丁目", set()).add(i)
            out.setdefault(f"{town}{kan[k]}丁目", set()).add(i)
        out.setdefault(town, set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
