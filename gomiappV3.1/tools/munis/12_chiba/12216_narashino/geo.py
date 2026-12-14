"""千葉県 習志野市（12216）：e-Stat の町丁 → アプリの地区（地区別収集日カレンダーの地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/12_千葉県/12216_習志野市/地図/r2ka12216.kml

地区名はカレンダーの書き方「秋津」「大久保1・2丁目」「谷津1・2・3・4・7丁目」。
  ・丁目のある地区はその丁目だけ。丁目のない地区は、その町のすべての町丁（「秋津」は秋津一丁目〜五丁目）。
  ・「谷津」と「谷津町」、「大久保」と「本大久保」、「実籾」と「実籾本郷」は別の町（町名がまったく同じものだけを合わせる）。
  ・芝園・茜浜（工業地・埋立地）は市のカレンダーに地区がないので候補なし。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def area_key(n):
    s = unicodedata.normalize("NFKC", n).replace("ヶ", "ケ")
    m = re.fullmatch(r"(.+?)(\d+(?:・\d+)*)丁目", s)
    return (m[1], {int(x) for x in m[2].split("・")}) if m else (s, None)


def estat(t):
    s = re.sub(r"^大字", "", unicodedata.normalize("NFKC", t).replace("ヶ", "ケ"))
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", s)
    return (m[1], KANJI[m[2]]) if m else (s, None)


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, chs) in enumerate(keys) if tw == town and (chs is None or ch in chs)]
        if not c and t["name"]:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  習志野市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs = area_key(a["n"])
        out.setdefault(town, set()).add(i)
        for k in sorted(chs or []):
            out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
