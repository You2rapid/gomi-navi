"""千葉県 市川市（12203）：e-Stat の町丁 → アプリの地区（市のページの「地区名」の表の町名）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12203_市川市/地図/r2ka12203.kml

地区名は市の表の町名「八幡」「新田1・5丁目」「北方町4丁目」の形。
  ・丁目が書いてない町名は、e-Stat のその町のすべての町丁（丁目のあるものも）の候補にする。
  ・「新田1・5丁目」のように丁目が書いてあるものは、その丁目の町丁だけ。
  ・e-Stat に丁目がない町丁（「北方町」）は、丁目を見ない（市の表の「北方町4丁目」の候補にする。船橋市と同じ）。
  ・町名は書き方まで同じもの（「ヶ」と「ケ」のちがいだけは同じとみる）。「北方」と「北方町」はべつの町。
    e-Stat の「稲越町」は、市の表と郵便番号一覧では「稲越」なので、同じ町とみる（ALIAS）。近くの町から「たぶん」で決めない（決まり A1）。
"""
import re
import unicodedata

TOWN_SEARCH = True
# e-Stat の町名 → 市の表（と郵便番号一覧）の町名
ALIAS = {"稲越町": "稲越"}
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def area_key(n):
    """地区名 → (町名, 丁目の一覧 / None)"""
    m = re.fullmatch(r"(\D+?)([\d・]+)丁目", loose(n))
    if not m:
        return loose(n), None
    return m[1], [int(k) for k in m[2].split("・")]


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", loose(t))
    if not m:
        return loose(t), None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        town = ALIAS.get(town, town)
        c = [i for i, (tw, chs) in enumerate(keys) if tw == town and (chs is None or ch is None or ch in chs)]
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  市川市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（「新田1・5丁目」でも「新田5丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs = area_key(a["n"])
        out.setdefault(town, set()).add(i)
        for k in chs or []:
            out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
