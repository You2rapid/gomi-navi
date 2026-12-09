"""神奈川県 伊勢原市（14214）：e-Stat の町丁 → アプリの地区（市のページの表の住所 48）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14214_伊勢原市/地図/r2ka14214.kml

  ・地区の名前は「町名」「町名1～4丁目」「町名1・2丁目」「町名5丁目（東高森団地）」「町名（小田急線以北。丁目を除く）」の形。
    e-Stat の「町名＋丁目」は、同じ町名で丁目が入る地区（なければ丁目のない地区）、丁目のない町丁は、同じ町名で丁目のない地区を候補にする。
  ・線路・高速道路の北と南、団地かどうかで分かれる所（東大竹・三ノ宮・高森・高森五丁目・沼目の飛び地）は、市の資料より細かくしないため、
    候補を2つにしてアプリで選んでもらう。
"""
import re
import unicodedata

TOWN_SEARCH = True
KAN = "一二三四五六七八九十"


def parse(name):
    """地区の名前 → (町名, 丁目の集合 or None)"""
    n = unicodedata.normalize("NFKC", name)
    m = re.match(r"([^\d（(]+)(?:(\d+)(?:[~～](\d+)|((?:・\d+)+))?丁目)?", n)
    base = m[1]
    if not m[2]:
        return base, None
    if m[3]:
        return base, set(range(int(m[2]), int(m[3]) + 1))
    return base, {int(m[2])} | {int(x) for x in (m[4] or "").split("・") if x}


def town_info(towns, cal):
    areas = [parse(a["n"]) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t["name"])
        base, ch = (m[1], KAN.index(m[2]) + 1) if m else (t["name"], None)
        hit = [i for i, (b, cs) in enumerate(areas) if b == base and ch is not None and cs and ch in cs]
        if not hit:
            hit = [i for i, (b, cs) in enumerate(areas) if b == base and cs is None]
        if not hit:
            miss.append(t["name"])
        out.append({"c": hit})
    print(f"  伊勢原市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
