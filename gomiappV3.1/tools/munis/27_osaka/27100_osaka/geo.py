"""大阪府 大阪市（27100）：e-Stat の町丁 → アプリの地区（収集マップの「町名＋丁目」）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は区ごとに 元データ/27_大阪府/27100_大阪市/地図/r2ka27102.kml〜r2ka27128.kml

地区名は「相生通1丁目」「網島町」のような形（同じ丁目の中で曜日がちがう所は「友渕町2丁目（古紙・衣類 火）」のようにかっこが付く）。
  ・同じ区の中で、町名と丁目が e-Stat の町丁と合う地区を候補にする（かっこ付きの地区は同じ丁目の候補がいくつかになる。使う人が番・号でえらぶ）。
  ・丁目のない地区（「網島町」）は、e-Stat のその町のすべての町丁の候補にする。
  ・e-Stat に丁目がない町（「網島町」）は、同じ町名のすべての地区を候補にする。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ").replace("靭", "靱")
    return re.sub(r"\s+", "", s)


def area_key(n):
    """地区名 → (町名, 丁目 / None)"""
    s = loose(re.sub(r"（.*）$", "", n))
    m = re.fullmatch(r"(.+?)(\d+)丁目", s)
    return (m[1], int(m[2])) if m else (s, None)


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", loose(t))
    if not m:
        return loose(t), None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def town_info(towns, cal):
    keys = [(a["r"], area_key(a["n"])) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        ward = t.get("city", "").replace("大阪市", "")
        town, ch = estat(t["name"])
        c = [i for i, (r, (tw, k)) in enumerate(keys) if r == ward and tw == town and (k is None or ch is None or k == ch)]
        if not c:
            miss.append(f"{ward}{t['name']}")
        elif len(c) > 1:
            multi += 1
        out.append({"c": c, "r": ward})
    print(f"  大阪市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, ch = area_key(a["n"])
        out.setdefault(town, set()).add(i)
        if ch:
            out.setdefault(f"{town}{ch}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
