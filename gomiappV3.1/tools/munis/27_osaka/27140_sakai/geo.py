"""大阪府 堺市（27140）：e-Stat の町丁 → アプリの地区（町名別収集曜日一覧の1行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は区ごとに 元データ/27_大阪府/27140_堺市/地図/r2ka27141.kml〜r2ka27147.kml

地区は表の1行（「浅香山町1から3丁」「旭通1から2街区」「小阪（ただし、136の1を除く）」、長い行は「陶器北（缶・びん 第2・4木）」で説明に行の名前）。
  ・同じ区の中で、町名が e-Stat の町丁と合う行を候補にする。
  ・e-Stat の町丁に丁目がある（「土師町一丁」）ときは、行に書いてある丁（「1から3丁」「3丁3から12街区」「2から5丁」）にその丁がある行だけ。
    行に丁が書いていない（「小阪」「旭通1から2街区」「北野田1から12、14番地」）行は、その町のすべての丁の候補にする。
    かっこの中で丁ごと除いている（「1丁から5丁（ただし、1丁3から6街区、2丁を除く）」の2丁）ときは、その丁を候補から外す。
  ・番地・街区で分かれる行は、候補が2つ以上になる（使う人が地区の説明の番地でえらぶ）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ").replace("曽", "曾")
    return re.sub(r"\s+", "", s)


def row_name(a):
    """地区 → 表の行の名前（長い行は説明 d に入っている）"""
    return a.get("d") or a["n"]


def town_of(s):
    return re.split(r"[（(0-9]", s)[0]


def chome_set(s):
    """行の名前 → 丁の集まり（丁が書いていなければ None）"""
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    body = re.sub(r"（[^）]*）", "", s)
    paren = "".join(re.findall(r"（([^）]*)）", s))
    got = set()
    for a, b in re.findall(r"(\d+)丁?から(\d+)丁", body):
        got.update(range(int(a), int(b) + 1))
    for a in re.findall(r"(?<![\dから])(\d+)丁", body):
        got.add(int(a))
    if not got:
        return None
    # かっこの中で丁ごと除いているもの（「2丁を除く」「、2丁を除く」）。「1丁3から6街区」のように細かいものは除かない
    for a in re.findall(r"(?:^|ただし、?|、)(\d+)丁(?=を除く|、|$)", paren):
        got.discard(int(a))
    return got


def estat(t):
    """e-Stat の町名 → (町名, 丁 / None)"""
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十〇]+)丁(目)?", loose(t))
    if not m:
        return loose(t), None
    k = m[2]
    if "〇" in k:      # 「鳳北町一〇丁」＝10丁
        return m[1], int("".join(str(KANJI.get(x, 0)) for x in k))
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def town_info(towns, cal):
    keys = [(a["r"], loose(town_of(row_name(a))), chome_set(row_name(a))) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        ward = t.get("city", "").replace("堺市", "")
        town, ch = estat(t["name"])
        c = [i for i, (r, tw, cs) in enumerate(keys) if r == ward and tw == town and (cs is None or ch is None or ch in cs)]
        if not c:
            miss.append(f"{ward}{t['name']}")
        elif len(c) > 1:
            multi += 1
        out.append({"c": c, "r": ward})
    print(f"  堺市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名（「浅香山町」）→ その町の行。丁のある行は「浅香山町1丁」も"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        name = row_name(a)
        town = town_of(name)
        out.setdefault(town, set()).add(i)
        for k in sorted(chome_set(name) or ()):
            out.setdefault(f"{town}{k}丁", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
