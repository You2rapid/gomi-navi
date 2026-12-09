"""神奈川県 鎌倉市（14204）：e-Stat の町丁 → アプリの地区（地区別収集カレンダーの地区名 51）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14204_鎌倉市/地図/r2ka14204.kml

  ・カレンダーの地区名は町名（「長谷」）か、丁目の範囲（「腰越一丁目〜五丁目」「大船六丁目」）か、「（未表示地区）」（丁目のないところ）。
  ・e-Stat の町丁の町名と丁目で、丁目の範囲に入る地区 → なければ「（未表示地区）」（丁目のない町丁のとき）→ なければ町名だけの地区。
  ・e-Stat の「腰越・津」は腰越と津、「台（玉縄地域）」は台として見る。
  ・山崎は「うぐいす山」と「うぐいす山除く」に分かれるが、e-Stat は山崎ひとつなので両方を候補にする（細かくは分けない）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
CH = r"([一二三四五六七八九十]+)丁目"


def loose(s):
    return unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("〜", "~").strip()


def area_key(n):
    """地区名 → (町名, 丁目の範囲 / "未表示" / None)"""
    n = loose(n)
    if n.startswith("山崎"):
        return "山崎", None
    if "(未表示地区)" in n:
        return n.replace("(未表示地区)", ""), "未表示"
    m = re.fullmatch(r"(.+?)" + CH + r"(?:~" + CH + ")?", n)
    if m:
        a = KANJI[m[2]]
        return m[1], range(a, KANJI[m[3]] + 1 if m[3] else a + 1)
    return n, None


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        c = set()
        for part in loose(t["name"]).split("・"):
            part = re.sub(r"\(.*?\)", "", part)
            m = re.fullmatch(r"(.+?)" + CH, part)
            town, ch = (m[1], KANJI[m[2]]) if m else (part, None)
            mine = [(i, k) for i, (tw, k) in enumerate(keys) if tw == town]
            hit = [i for i, k in mine if isinstance(k, range) and ch in k]
            if not hit and ch is None:
                hit = [i for i, k in mine if k == "未表示"]
            if not hit:
                hit = [i for i, k in mine if k is None]
            c |= set(hit)
        if not c:
            miss.append(t["name"])
        out.append({"c": sorted(c)})
    print(f"  鎌倉市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
