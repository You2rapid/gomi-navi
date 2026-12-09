"""神奈川県 秦野市（14211）：e-Stat の町丁 → アプリの地区（市の住所の表の行 88）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14211_秦野市/地図/r2ka14211.kml

  ・地区名は市の住所の表の書き方（「今泉台1～3丁目（2丁目5番地～11番地を除く）」「渋沢（1395番地～1418番地かつ小田急線より北側）」など）。
    町名と丁目（「1～3丁目」「1・2丁目」「2丁目」）を読む。番地・線路の北と南などは e-Stat では分けられないので、同じ町の行をみな候補にする。
  ・e-Stat の町丁に丁目があるとき：その丁目を含む行 → なければ丁目のない行 → なければ同じ町名の行みな。
  ・丁目がないとき：丁目のない行 → なければ同じ町名の行みな（e-Stat の「南が丘一丁目」と表の「南が丘」など）。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    return unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("〜", "~").replace("～", "~")


def area_key(n):
    """地区名 → (町名, 丁目の集合 / None)"""
    n = loose(n)
    n = re.sub(r"\(.*", "", n)
    m = re.match(r"(.+?)(\d+)(?:~(\d+)|・(\d+))?丁目", n)
    if m:
        a = int(m[2])
        if m[3]:
            return m[1], set(range(a, int(m[3]) + 1))
        return m[1], {a, int(m[4])} if m[4] else {a}
    n = re.sub(r"の一部.*|\d+番地.*", "", n)
    return n, None


def town_info(towns, cal):
    keys = [area_key(a["n"]) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        name = loose(t["name"])
        m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", name)
        town, ch = (m[1], KANJI[m[2]]) if m else (name, None)
        mine = [(i, k) for i, (tw, k) in enumerate(keys) if tw == town]
        hit = [i for i, k in mine if ch is not None and k and ch in k]
        if not hit:
            hit = [i for i, k in mine if k is None]
        if not hit:
            hit = [i for i, k in mine]
        if not hit:
            miss.append(t["name"])
        out.append({"c": sorted(hit)})
    print(f"  秦野市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
