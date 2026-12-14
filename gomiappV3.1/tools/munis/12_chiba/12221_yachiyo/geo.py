"""千葉県 八千代市（12221）：e-Stat の町丁 → アプリの地区（収集日検索の結果の行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12221_八千代市/地図/r2ka12221.kml

地区名は市の収集日検索の書き方「勝田台」「ゆりのき台1丁目」「大和田（成田街道南側）」「村上（881～885番地）」。
  ・（ ）のある地区は、道（成田街道・東葉高速線・県道幕張八千代線・新川）や番地で分かれていて、どこが境目かは市の資料の文だけでは
    町丁の形に当てはめられないので、その町の町丁はどれも、同じ町のすべての（ ）の地区の候補にする（推しはからない）。
  ・丁目のある地区はその丁目だけ。丁目のない地区は、その町のすべての町丁（八千代台東一丁目〜は「八千代台東」の地区）。
  ・e-Stat の「村上団地」「米本団地」「高津団地」は市の地区の「村上団地」などと同じ（e-Stat にも別の町丁としてある）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def kan2int(k):
    if k.isdigit():
        return int(k)
    return KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))


def area_key(n):
    """地区名 → (町名, 丁目 / None)"""
    s = re.sub(r"\(.*", "", loose(n))
    m = re.fullmatch(r"(.+?)(\d+)丁目", s)
    return (m[1], int(m[2])) if m else (s, None)


def estat(t):
    s = re.sub(r"^大字", "", loose(t))
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", s)
    return (m[1], kan2int(m[2])) if m else (s, None)


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, k) in enumerate(keys) if tw == town and (k is None or k == ch)]
        if not c and t["name"]:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  八千代市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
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
