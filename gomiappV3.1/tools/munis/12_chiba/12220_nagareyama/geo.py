"""千葉県 流山市（12220）：e-Stat の町丁 → アプリの地区（オープンデータ「ごみの収集曜日」の地域名）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12220_流山市/地図/r2ka12220.kml

地域名はオープンデータの書き方「青田」「江戸川台西1丁目」「おおたかの森北一丁目」「東深井A（東深井B以外の地域）」。
  ・e-Stat の「大字」はとって同じ町とみる（「大字流山」＝「流山」）。丁目は漢数字も算用数字も同じとみる。
  ・丁目のある地域はその丁目だけ。丁目のない地域は e-Stat の丁目のない町丁だけ（同じ町に丁目のない地域がないときは、丁目のある地域の候補。
    例：e-Stat の「大字木」は「木一丁目」〜「木三丁目」の候補。「西松ケ丘」は「西松ケ丘1丁目」の候補）。
  ・東深井A・B（団地などで分かれる）は、どこかが市の資料からはわからないので、東深井の町丁は A と B の候補2つ。
  ・町名は「ヶ」と「ケ」のちがいだけは同じとみる。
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
    m = re.fullmatch(r"東深井[AB]", s)
    if m:
        return "東深井", None, True
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+|\d+)丁目", s)
    if not m:
        return s, None, sub
    return m[1], [kan2int(m[2])], sub


def kan2int(k):
    if k.isdigit():
        return int(k)
    return KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)。「大字」はとる"""
    s = re.sub(r"^大字", "", loose(t))
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", s)
    if not m:
        return s, None
    return m[1], kan2int(m[2])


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
    print(f"  流山市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（「おおたかの森北一丁目」でも「おおたかの森北1丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs, _ = area_key(a["n"])
        out.setdefault(town, set()).add(i)
        for k in chs or []:
            out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
