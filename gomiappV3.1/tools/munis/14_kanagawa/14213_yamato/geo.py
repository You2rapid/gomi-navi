"""神奈川県 大和市（14213）：e-Stat の町丁 → アプリの地区（市の「住居表示から探す資源回収日・ごみ収集日」の表の行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14213_大和市/地図/r2ka14213.kml

  ・市の表は「町名＋丁目（＋番・号）」か「町名＋地番」で地区が分かれる。
  ・地区の名前とくわしい範囲（d）から「○・○丁目」を読み、e-Stat の町丁（○丁目）と同じ丁目の地区を候補にする。
    番・号で分かれる丁目は、その丁目のすべての地区を候補にする（e-Stat の町丁より細かくは分けない）。
  ・丁目のない地区（地番で分かれる「下鶴間の一部」「福田の一部」や「全域」「ほぼ全域」など）は、e-Stat の丁目のない町（字）の候補にする。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+|\(.*?\)", "", s)


def estat(t):
    t = loose(t)
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t)
    if not m:
        return t, None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def key(a):
    """地区 → (町名, 丁目の集合 / None)"""
    n = unicodedata.normalize("NFKC", a["n"])
    town = re.split(r"[ \d]|の一部", n)[0]
    text = n[len(town):] + " " + unicodedata.normalize("NFKC", a.get("d", ""))
    ch = set()
    for m in re.finditer(r"(\d+(?:・\d+)*)丁目", text):
        ch |= {int(x) for x in m[1].split("・")}
    return loose(town), (ch or None)


def town_info(towns, cal):
    keys = [key(a) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, k) in enumerate(keys) if tw == town and k is not None and ch in k]
        if not c:
            c = [i for i, (tw, k) in enumerate(keys) if tw == town and k is None]
        if not c:
            miss.append(t["name"])
        out.append({"c": c})
    print(f"  大和市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
