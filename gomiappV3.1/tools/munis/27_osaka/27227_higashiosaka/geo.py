"""大阪府 東大阪市（27227）：e-Stat の町丁 → アプリの地区（ごみの地区別収集日程表の1行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/27_大阪府/27227_東大阪市/地図/r2ka27227.kml

地区は表の1行（「荒川1・2丁目」「稲田本町1丁目1～30」「足代北（新町）」「永和（上記以外）」）。
  ・行の町名（数字・かっこの前）が e-Stat の町名と同じ行を候補にする。
  ・かっこの中の名前は、同じ行にまとめて書いてある町（表の書き方）：「足代北（新町）」＝足代北・足代新町、
    「新家（中町・西町・東町）」＝新家・新家中町・新家西町・新家東町。下の PAREN の作り方で、町名の前の部分（「足代」「新家」）に
    かっこの中の名前をつなげる。つないだ名前は e-Stat にあるものだけ使う（ないものは作らない）。
  ・行に「N丁目」があるときは、その丁目だけ（「荒川1・2丁目」＝1・2丁目、「小阪1丁目6～15，2・3丁目」＝1〜3丁目。
    丁目のあとの番（「1丁目1～30」「3丁目2～13，15，16」）は町丁より細かいので見ない）。
    丁目がない行（「荒本新町1～6，9」は番、「新喜多 上記以外」）は、その町のすべての町丁の候補にする。
  ・番で分かれる町丁は、候補が2つ以上になる（使う人が地区の名前の番でえらぶ）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
# かっこの中の名前をつなげる前の部分（行の町名 → 前の部分）。表の行の書き方から：
#   足代北（新町）・稲田上町（新町）・岸田堂北町（西・南町）・柏田西（本町）・鴻池本町（元町）・新家（中町・西町・東町）・
#   新庄（西・東・南）・玉串町西（東）・西堤（学園町・楠町・西）・花園西町（東町・本町）・本庄（中・西・東）・若江本町（南町）
PAREN = {"足代北": "足代", "稲田上町": "稲田", "岸田堂北町": "岸田堂", "柏田西": "柏田", "鴻池本町": "鴻池",
         "新家": "新家", "新庄": "新庄", "玉串町西": "玉串町", "西堤": "西堤", "花園西町": "花園", "本庄": "本庄",
         "若江本町": "若江"}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def town_of(s):
    return re.split(r"[（(0-9 ]", unicodedata.normalize("NFKC", s))[0]


def towns_of(name, known):
    """行の名前 → その行の町名の集まり（かっこの中の町もふくむ。e-Stat にあるものだけ）"""
    t = town_of(name)
    out = {loose(t)}
    m = re.match(r"[^（(]+[（(]([^）)]*)[）)]", unicodedata.normalize("NFKC", name))
    if m and t in PAREN and "以外" not in m[1]:
        for x in re.split(r"[・･]", m[1]):
            cand = loose(PAREN[t] + x)
            if cand not in known:
                raise ValueError(f"東大阪市：{name} のかっこの中の町「{cand}」が e-Stat の町名にありません")
            out.add(cand)
    return out


def chome_set(name):
    """行の名前 → 丁目の集まり（丁目がなければ None）"""
    s = re.sub(r"[（(][^）)]*[）)]", "", loose(name))
    got, pending = set(), []
    for tok in re.split(r"[・･，,]", s):
        nums = re.match(r"^\D*?(\d+)(?:[～~](\d+))?(丁目)?", tok)
        if not nums:
            pending = []
            continue
        rng = list(range(int(nums[1]), int(nums[2] or nums[1]) + 1))
        if nums[3]:
            got.update(pending)
            got.update(rng)
            pending = []
        else:
            pending += rng
    return got or None


def kan2int(k):
    return KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))


def estat(t):
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", loose(t))
    return (m[1], kan2int(m[2])) if m else (loose(t), None)


def town_info(towns, cal):
    known = {estat(t["name"])[0] for t in towns}
    keys = [(towns_of(a["n"], known), chome_set(a["n"])) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, cs) in enumerate(keys) if town in tw and (cs is None or ch is None or ch in cs)]
        if not c and t["name"]:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  東大阪市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名（「荒川」）→ その町の行。丁目のある行は「荒川1丁目」も。かっこの中の町（「足代新町」）も"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        name = a["n"]
        t = town_of(name)
        names = {t}
        m = re.match(r"[^（(]+[（(]([^）)]*)[）)]", unicodedata.normalize("NFKC", name))
        if m and t in PAREN and "以外" not in m[1]:
            names |= {PAREN[t] + x for x in re.split(r"[・･]", m[1])}
        for tw in names:
            out.setdefault(tw, set()).add(i)
            for k in sorted(chome_set(name) or ()):
                out.setdefault(f"{tw}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
