"""東京都 渋谷区（13113）：e-Stat の町丁 → アプリの地区（区のページ「ごみ収集日」の表の町名・丁目）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/13_東京都/13113_渋谷区/地図/r2ka13113.kml

地区名は「上原2・3丁目」「鶯谷町」「笹塚1丁目（52〜64を除く）」「笹塚1丁目52〜64、2・3丁目」「渋谷1〜3丁目（繁華街地域）」の形（区のページの書き方）。
  ・e-Stat の「上原二丁目」は、地区名の丁目に 2 がある地区。丁目のない町（鶯谷町など）は町名で。
  ・e-Stat の「千駄ケ谷」「富ケ谷」「幡ケ谷」「松涛」「鴬谷町」は、区の表の「千駄ヶ谷」「富ヶ谷」「幡ヶ谷」「松濤」「鶯谷町」（VARIANT）。
  ・神南二丁目は区の表にないので決まらない。
  ・笹塚1丁目・代々木4・5丁目・道玄坂2丁目は番地で地区が分かれ、繁華街地域（朝7時30分まで）の詳しい範囲は区が公表していないので、
    その丁目の地区がみな候補（アプリでえらぶ）。
"""
import re
import unicodedata

TOWN_SEARCH = True
# e-Stat と区の表で字がちがう町名（e-Stat の字 → 区の字）
VARIANT = {"千駄ケ谷": "千駄ヶ谷", "富ケ谷": "富ヶ谷", "幡ケ谷": "幡ヶ谷", "松涛": "松濤", "鴬谷町": "鶯谷町"}
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def area_keys(n):
    """地区名 → (町名, 丁目の集合 / None)"""
    n = re.sub(r"\(.*\)$", "", unicodedata.normalize("NFKC", n)).strip()
    town = re.match(r"\D+", n)[0]
    town = re.sub(r"（.*", "", town)
    found = re.findall(r"([\d・〜]+)丁目", n)
    if not found:
        return town, None
    chs = set()
    for f in found:
        for p in f.split("・"):
            a, _, b = p.partition("〜")
            chs |= set(range(int(a), int(b or a) + 1))
    return town, chs


def estat(t):
    t = unicodedata.normalize("NFKC", t).strip()
    for a, b in VARIANT.items():
        t = t.replace(a, b)
    m = re.fullmatch(r"(.+?)([一二三四五六七八九])丁目", t)
    return (m[1], KANJI[m[2]]) if m else (t, None)


def town_info(towns, cal):
    keys = [area_keys(a["n"]) for a in cal["areas"]]
    out, miss, multi = [], [], []
    for t in towns:
        town, ch = estat(t["name"])
        c = [i for i, (tw, chs) in enumerate(keys) if tw == town and chs is not None and ch in chs] if ch else []
        if not c:
            c = [i for i, (tw, chs) in enumerate(keys) if tw == town and chs is None]
        if not c:
            miss.append(t["name"])
        elif len({cal["areas"][i]["s"] for i in c}) > 1:
            multi.append(t["name"])
        out.append({"c": c})
    print(f"  渋谷区：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(sorted(set(miss)))}）、"
          f"収集日の候補が2つ以上 {len(multi)}（{'・'.join(sorted(set(multi)))}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """丁目ごとの名前（「上原2丁目」「上原二丁目」で探せる）と町名"""
    kan = {v: k for k, v in KANJI.items()}
    out = {}
    for i, a in enumerate(cal["areas"]):
        town, chs = area_keys(a["n"])
        for k in sorted(chs or []):
            out.setdefault(f"{town}{k}丁目", set()).add(i)
            out.setdefault(f"{town}{kan[k]}丁目", set()).add(i)
        out.setdefault(town, set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
