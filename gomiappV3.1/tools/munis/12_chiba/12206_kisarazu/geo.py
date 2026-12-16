"""千葉県 木更津市（12206）：e-Stat の町丁 → アプリの地区（「ごみ出しカレンダー」のページの収集地区ごとの町名）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12206_木更津市/地図/r2ka12206.kml

地区名は市のページの書き方：
  ・「祇園1・2・3・4丁目」… その丁目の町丁だけ
  ・「祇園住居表示外」「高柳住居表示外（西山含む）」… 丁目のない町丁（e-Stat の「祇園」）だけ
  ・「下郡（八万台）」「下郡（八万台を除く）」… どちらも e-Stat の「下郡」（町丁の中の分け方は地図にないので、候補を2つ出す）
  ・「伊豆島」「かずさ鎌足」など丁目の書いていない町 … その町のすべての町丁
収集地区は、ごみステーションの場所が基準（市のページ）なので、町の境目に近い家は、ちがう地区のこともある。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def area_key(n):
    """地区名 → (町名, 丁目の集合 / "none"（丁目のない町丁だけ） / None（すべて）)"""
    s = unicodedata.normalize("NFKC", n)
    s = re.sub(r"[（(].*?[）)]", "", s)
    m = re.fullmatch(r"(.+?)住居表示外", s)
    if m:
        return m[1], "none"
    m = re.fullmatch(r"(.+?)((?:\d+・?)+)丁目", s)
    if m:
        return m[1], {int(x) for x in m[2].split("・") if x}
    return s, None


def estat(t):
    s = unicodedata.normalize("NFKC", t)
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", s)
    return (m[1], KANJI[m[2]]) if m else (s, None)


def match(key, town, ch):
    tw, chs = key
    if tw != town:
        return False
    if chs is None:
        return True
    if chs == "none":
        return ch is None
    return ch in chs


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, k in enumerate(keys) if match(k, town, ch)]
        if not c and t["name"]:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  木更津市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs = area_key(a["n"])
        out.setdefault(town, set()).add(i)
        if isinstance(chs, set):
            for k in sorted(chs):
                out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
