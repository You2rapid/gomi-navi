"""神奈川県 大磯町（14341）：e-Stat の町丁・字 → アプリの地区（ごみ収集カレンダーの8地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14341_大磯町/地図/r2ka14341.kml（21の町丁・字）

カレンダーの地区の名前（「長者町・山王町・神明町」「馬場・生沢・寺坂」など）は、町名と地域の呼び名がまざっている。
町の資料（カレンダーのページ・ガイドブック）に、住所（大字・丁目）と地区の対応表はない。そこで（決まり A1）：
  ・地区の名前に e-Stat の町名がそのまま入っているものだけ決める（高麗・東町・西小磯・国府新宿・月京・虫窪・黒岩・西久保・生沢・寺坂・石神台）。
  ・大磯・東小磯・国府本郷は、地区の名前に町名がなく（長者町・裡道・馬場・中丸などの地域の呼び名だけ）、どの地区か資料で決められないので候補なし。
  ・地区の名前の中の呼び名（長者町・裡道・馬場・中丸など）は検索用の呼び名にする（search_words）。
"""
import re

TOWN_SEARCH = True
KAN = "一二三四五六七八九"
# e-Stat の町名（丁目を取ったもの）→ カレンダーの地区
MAP = {
    "高麗": "高麗・東町", "東町": "高麗・東町",
    "西小磯": "西小磯東・西小磯西",
    "国府新宿": "国府新宿・月京・虫窪・黒岩・西久保", "月京": "国府新宿・月京・虫窪・黒岩・西久保",
    "虫窪": "国府新宿・月京・虫窪・黒岩・西久保", "黒岩": "国府新宿・月京・虫窪・黒岩・西久保",
    "西久保": "国府新宿・月京・虫窪・黒岩・西久保",
    "生沢": "馬場・生沢・寺坂", "寺坂": "馬場・生沢・寺坂",
    "石神台": "中丸・石神台",
}
NONE = {"大磯", "東小磯", "国府本郷"}   # 資料で地区が決まらない


def town_info(towns, cal):
    idx = {a["n"]: i for i, a in enumerate(cal["areas"])}
    out, miss = [], []
    for t in towns:
        base = re.sub(r"[一二三四五六七八九]丁目$", "", t["name"])
        if base in MAP:
            out.append({"c": [idx[MAP[base]]]})
        else:
            if base not in NONE:
                miss.append(t["name"])
            out.append({"c": []})
    if miss:
        raise ValueError(f"大磯町：地区が決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    words = {}
    for i, a in enumerate(cal["areas"]):
        for w in a["n"].split("・"):
            words.setdefault(w, []).append(i)
    return words
