"""神奈川県 座間市（14216）：e-Stat の町丁 → アプリの地区（5つの地区の町名 19）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14216_座間市/地図/r2ka14216.kml

  ・地区の町名は丁目のない町名（「相模が丘」「栗原中央」など）。e-Stat の町丁の丁目をとって、同じ町名にする
    （「栗原中央一丁目」→ 栗原中央、「栗原」→ 栗原。いちばん長く頭が合う町名）。
  ・e-Stat の「入谷」（丁目なし）は、地区の町名にない。頭が「入谷」の町名（入谷東・入谷西。同じ地区）を候補にする。
"""
import re
import unicodedata

TOWN_SEARCH = True


def loose(s):
    return unicodedata.normalize("NFKC", s).replace("ヶ", "ケ")


def town_info(towns, cal):
    names = [loose(a["n"]) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        n = re.sub(r"[一二三四五六七八九十]+丁目$", "", loose(t["name"]))
        hit = [i for i, a in enumerate(names) if n.startswith(a)]
        if hit:
            best = max(len(names[i]) for i in hit)
            hit = [i for i in hit if len(names[i]) == best]
        else:
            hit = [i for i, a in enumerate(names) if a.startswith(n)]
            if len({cal["areas"][i]["s"] for i in hit}) != 1:
                miss.append(t["name"])
                hit = []
        out.append({"c": hit})
    print(f"  座間市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
