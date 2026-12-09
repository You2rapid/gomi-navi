"""神奈川県 綾瀬市（14218）：e-Stat の町丁 → アプリの地区（8つの地域。自治会別）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14218_綾瀬市/地図/r2ka14218.kml

  ・綾瀬市の地域は自治会の名前で、町名との対応表は市の資料にない（「自治会が分からない方は市民活動推進課へ」）。
  ・寺尾の2つの地域だけは、市のページの表に町名がある（TERAO。「寺尾中2丁目」と「寺尾中1・3・4丁目」は丁目で分ける）。
  ・ほかは、e-Stat の町名（丁目をとる）の頭が地域の名前の一部（「落合」「大上」「上土棚」など）と同じときだけ、その地域にする
    （「落合北一丁目」→ 落合・中村、「早川城山」→ 小園・早川・吉岡）。
  ・頭が合わない町（深谷上・深谷中・深谷南・本蓼川・厚木基地）は、自治会がわからないので候補を入れない（アプリで地域を選ぶ）。
"""
import re

TOWN_SEARCH = True
KAN = "一二三四五六七八九十"
TERAO = {"寺尾北・寺尾天台": ["寺尾北", "寺尾台", "寺尾西", "寺尾中2"],
         "寺尾綾北・寺尾南": ["寺尾中1", "寺尾中3", "寺尾中4", "寺尾本町", "寺尾南", "寺尾釜田"]}


def town_info(towns, cal):
    names = [a["n"] for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t["name"])
        base, ch = (m[1], KAN.index(m[2]) + 1) if m else (t["name"], None)
        hit = []
        for i, n in enumerate(names):
            if n in TERAO:
                if base in TERAO[n] or f"{base}{ch}" in TERAO[n]:
                    hit.append(i)
            elif any(base.startswith(part) for part in n.split("・")):
                hit.append(i)
        if not hit:
            miss.append(t["name"])
        out.append({"c": hit})
    print(f"  綾瀬市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
