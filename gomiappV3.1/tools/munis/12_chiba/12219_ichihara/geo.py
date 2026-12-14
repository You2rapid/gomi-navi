"""千葉県 市原市（12219）：e-Stat の町丁 → アプリの地区（市のページ「ごみ収集日検索」の地区名）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12219_市原市/地図/r2ka12219.kml

地区名は市の表の書き方「青柳」「青柳1丁目～3丁目」「姉崎（ダイアパレス千葉青葉台）」「八幡の一部（村田川右岸の一部）」。
  ・（ ）のついた地区（町会・マンション・川の右岸など）は、その町のどこかは市の資料からはわからないので、
    その町のすべての町丁の候補に足す（「姉崎」の町丁は「姉崎」と「姉崎（ダイアパレス千葉青葉台）」の候補2つ）。
  ・丁目の書いてある地区（「青柳1丁目～3丁目」）は、その丁目の町丁だけ。丁目のない地区（「青柳」）は、e-Stat の丁目のない町丁だけ
    （同じ町に丁目の地区がないときは、丁目のある町丁にも）。
  ・e-Stat に丁目がない町丁（「松ケ島西」）は、丁目を見ない（「松ヶ島西1丁目」の候補）。
  ・「山谷町会」（町名がない）は地図とつながない。町名は「ヶ」と「ケ」のちがいだけは同じとみる。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def area_key(n):
    """地区名 → (町名, 丁目の一覧 / None, 町会などの（ ）があるか)"""
    s = loose(n)
    sub = "(" in s
    s = re.sub(r"\(.*", "", s)
    s = re.sub(r"の一部$", "", s)
    m = re.fullmatch(r"(\D+?)(\d+)(?:丁目)?(?:[~～](\d+))?丁目", s)
    if not m:
        return s, None, sub
    a, b = int(m[2]), int(m[3] or m[2])
    return m[1], list(range(a, b + 1)), sub


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", loose(t))
    if not m:
        return loose(t), None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def candidates(keys, town, ch):
    same = [(i, chs, sub) for i, (tw, chs, sub) in enumerate(keys) if tw == town]
    if not same:
        return []
    has_ch = any(chs for _, chs, _ in same)
    has_none = any(chs is None for _, chs, sub in same if not sub)
    out = []
    for i, chs, sub in same:
        if sub and chs is None:
            out.append(i)                       # 町会などで分かれる地区は、その町のどこにもありうる
        elif ch is None:
            if chs is None or not has_none:
                out.append(i)
        elif chs is None:
            if not has_ch:
                out.append(i)
        elif ch in chs:
            out.append(i)
    return out


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = candidates(keys, town, ch)
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  市原市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（「青柳1丁目～3丁目」でも「青柳2丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs, _ = area_key(a["n"])
        if not re.search(r"町会$", town):
            out.setdefault(town, set()).add(i)
        for k in chs or []:
            out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
