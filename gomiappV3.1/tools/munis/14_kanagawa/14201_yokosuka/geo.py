"""神奈川県 横須賀市（14201）：e-Stat の町丁 → アプリの地区（「ごみの収集日」のページの町名。1つの町名が1つの地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14201_横須賀市/地図/r2ka14201.kml

  ・e-Stat の町名から「○丁目」をとった名前が、市のページの町名と同じ地区にする。
  ・市のページの「東浦賀町」は e-Stat では「東浦賀」（冊子も「東浦賀」）なので、最後の「町」をのぞいても見る。
  ・舟倉は2丁目だけ衣笠・大津・浦賀地区（地区「舟倉2丁目」）、ほかは久里浜・北下浦・西地区（地区「舟倉（2丁目をのぞく）」）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+|\(.*?\)", "", s)


def estat(t):
    t = loose(t)
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t)
    if not m:
        return t, None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def key(n):
    """地区名 → (町名, 丁目 / None)"""
    n = loose(re.sub(r"（.*?）", "", n))
    m = re.fullmatch(r"(.+?)(\d+)丁目", n)
    return (m[1], int(m[2])) if m else (n, None)


def town_info(towns, cal):
    keys = [key(a["n"]) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, k) in enumerate(keys) if tw == town and k is not None and k == ch]
        if not c:
            c = [i for i, (tw, k) in enumerate(keys) if tw == town and k is None]
        if not c:   # 市のページの「東浦賀町」は e-Stat・冊子では「東浦賀」
            c = [i for i, (tw, k) in enumerate(keys) if k is None and tw.removesuffix("町") == town.removesuffix("町")]
        if not c:
            miss.append(t["name"])
        out.append({"c": c})
    print(f"  横須賀市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
