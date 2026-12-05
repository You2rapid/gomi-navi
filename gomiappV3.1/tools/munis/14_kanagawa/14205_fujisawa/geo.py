"""神奈川県 藤沢市（14205）：e-Stat の町丁 → アプリの地区（検索システムの住所の行。ブロックごと）。相模原市の geo.py と同じ考え方。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（ブロック））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14205_藤沢市/地図/r2ka14205.kml

地区名は検索システムのとおり「朝日町」（全域）「石川1～4丁目」「石川5丁目1番～27番」「石川5番地～397番地」「大庭5041～5082」のような形。
  ・町名と「○丁目」が e-Stat の町丁と合う行を候補にする。かっこ（）の中は見ない。
  ・番地や号で分かれる町丁（大庭・湘南台7丁目・鵠沼松が岡4丁目…）は、e-Stat では分けられないので候補が2つ以上になる（使う人が選ぶ。決まり A1）。
  ・e-Stat に丁目があって、その丁目の行がない町（丁目のない番地の行だけの町）は、その町の番地の行を候補にする。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("～", "〜").replace("~", "〜").replace("ヶ", "ケ").replace("ヵ", "カ").replace("ノ", "の")
    return re.sub(r"\s+", "", s)


def nums(spec):
    """「1,2,4,5」「1〜3」→ [1, 2, 4, 5]"""
    out = []
    for part in re.split(r"[・、,]", spec):
        a, _, b = part.partition("〜")
        if a.isdigit():
            out += list(range(int(a), int(b if b.isdigit() else a) + 1))
    return out


def area_key(n):
    """地区名 → (町名, 丁目の一覧 / None（丁目のない行）, 町ぜんぶか)"""
    s = loose(n)
    while True:
        t = re.sub(r"\([^()]*\)", "", s)
        if t == s:
            break
        s = t
    m = re.match(r"(\D+?)(\d.*)?$", s)
    town, rest = m[1], m[2] or ""
    whole = town.endswith("全域") or not rest
    town = re.sub(r"全域$", "", town)
    m2 = re.match(r"(\d+(?:[・、,〜]\d+)*)丁目", rest)
    ch = nums(m2[1]) if m2 else None
    return town, ch, whole


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    t = re.sub(r"\(.*?\)", "", loose(t))
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t)
    if not m:
        return t, None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        same = [i for i, k in enumerate(keys) if k[0] == town]
        if ch is not None:
            c = [i for i in same if keys[i][1] and ch in keys[i][1]] or [i for i in same if keys[i][1] is None]
        else:
            c = [i for i in same if keys[i][1] is None] or same
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c, "r": cal["areas"][c[0]]["r"] if c else ""})
    print(f"  藤沢市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（「辻堂1，2，4，5丁目」でも「辻堂4丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs, _ = area_key(a["n"])
        out.setdefault(town, set()).add(i)
        for k in chs or []:
            out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
