"""千葉県 松戸市（12207）：e-Stat の町丁 → アプリの地区（市のページ「ごみ出しカレンダー」の区分ごとの1行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12207_松戸市/地図/r2ka12207.kml

地区名は「上本郷1344から1481、3372から4670」「日暮3から8丁目（日暮8丁目41の1を除く）」「三矢小台3、5丁目」「八ケ崎6丁目の一部（1の2、1の4、5から8）」
「松戸新田（京成松戸線北側）」「牧の原(丁目なし）」のような形（市のページのまま）。かっこの中は見ない。
  ・地区名の中の町名と「○丁目」が e-Stat の町丁と合うものを候補にする。
  ・丁目が書いてない地区（番地で分かれる「上本郷1344から1481」も）は、その町の丁目のない町丁の候補にする。
    その町に「○丁目」と書いた地区がないときは、その町の丁目のある町丁の候補にもする。
  ・番地・線路の東西などで分かれる町は、同じ町丁に候補が2つ以上になる（使う人が集積所の住所でえらぶ。市の資料より細かくしない：決まり A1）。
  ・「小金原団地6の13」「常盤平団地1街区」などの団地の名前は、e-Stat の町名にないので、町丁の候補にはならない（地区の検索では出る）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("～", "〜").replace("~", "〜").replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def nums(spec):
    """「1・3〜5」→ [1, 3, 4, 5]"""
    out = []
    for part in re.split(r"[・、,]", spec):
        a, _, b = part.partition("〜")
        if a.isdigit():
            out += list(range(int(a), int(b if b.isdigit() else a) + 1))
    return out


def area_keys(n):
    """地区名 → [(町名, 丁目の一覧 / None（丁目なし・番地で分かれる）), …]"""
    s = loose(n).replace("から", "〜")
    while True:   # かっこの中を消す
        t = re.sub(r"\([^()]*\)|【[^【】]*】", "", s)
        if t == s:
            break
        s = t
    s = s.replace("(", "").replace(")", "")
    segs = []
    for part in s.split("、"):
        if segs and (part[:1].isdigit() or not part):
            segs[-1] += "、" + part
        else:
            segs.append(part)
    out = []
    for seg in segs:
        m = re.match(r"(\D+?)(\d.*)?$", seg)
        if not m:
            continue
        town = re.sub(r"(の一部|無番地付近)$", "", m[1])
        rest = m[2] or ""
        ch = None
        if "丁目" in rest:
            ch = sorted({k for x in re.findall(r"(\d+(?:[、〜]\d+)*)丁目", rest) for k in nums(x.replace("、", "・"))})
        if town:
            out.append((town, ch or None))
    return out


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", loose(t))
    if not m:
        return loose(t), None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def town_info(towns, cal):
    keys = [area_keys(a["n"]) for a in cal["areas"]]
    has_ch = {tw for ks in keys for tw, chs in ks if chs}
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, ks in enumerate(keys)
             if any(tw == town and ((chs is None and (ch is None or tw not in has_ch)) or (chs and ch in chs)) for tw, chs in ks)]
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  松戸市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（「日暮3から8丁目」でも「日暮5丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        for town, chs in area_keys(a["n"]):
            out.setdefault(town, set()).add(i)
            for k in chs or []:
                out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
