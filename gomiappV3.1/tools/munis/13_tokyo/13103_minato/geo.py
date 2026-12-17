"""東京都 港区（13103）：e-Stat の町丁 → アプリの地区（区の「ごみ・資源収集日カレンダー」のページの町名・丁目）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/13_東京都/13103_港区/地図/r2ka13103.kml

地区名は「赤坂2・6・9丁目」「麻布十番1〜4丁目」「麻布永坂町」「新橋2丁目1〜5番、10〜14番、18〜21番」の形（区のページの書き方）。
  ・e-Stat の「赤坂二丁目」は、地区名の丁目に 2 がある地区。丁目のない町（麻布永坂町・麻布狸穴町）は町名で。
  ・新橋2〜4丁目・六本木3・4・5・7丁目は、番地で地区が分かれる（e-Stat の町丁は丁目まで）ので、その丁目の地区がみな候補（アプリでえらぶ）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def area_keys(n):
    """地区名 → (町名, 丁目の集合 / None)"""
    n = re.sub(r"\(.*\)$", "", unicodedata.normalize("NFKC", n)).strip()
    m = re.match(r"(\D+?)([\d・〜]+)丁目", n)
    if not m:
        return n, None
    chs = set()
    for p in m[2].split("・"):
        a, _, b = p.partition("〜")
        chs |= set(range(int(a), int(b or a) + 1))
    return m[1], chs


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
    print(f"  港区：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(sorted(set(miss)))}）、"
          f"カレンダーの候補が2つ以上 {len(multi)}（{'・'.join(sorted(set(multi)))}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """丁目ごとの名前（「赤坂2丁目」「赤坂二丁目」で探せる）と町名"""
    kan = {v: k for k, v in KANJI.items()}
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs = area_keys(a["n"])
        for k in sorted(chs or []):
            out.setdefault(f"{town}{k}丁目", set()).add(i)
            out.setdefault(f"{town}{kan[k]}丁目", set()).add(i)
        out.setdefault(town, set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
