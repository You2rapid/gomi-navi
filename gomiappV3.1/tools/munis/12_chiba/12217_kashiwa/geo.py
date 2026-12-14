"""千葉県 柏市（柏地域）（12217）：e-Stat の町丁 → アプリの地区（gomi.csv の「町名（地区）」の行）。沼南地域（12217s）の geo.py もこれを使う。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は、柏市全体の e-Stat の地図を split_kml.py で柏地域と沼南地域に分けたもの
（元データ/12_千葉県/12217_柏市（柏地域）/地図/r2ka12217.kml、元データ/12_千葉県/12217s_柏市（沼南地域）/地図/r2ka12217s.kml）。

地区名は gomi.csv の書き方「青葉台1丁目（22～25番）」「明原1～4丁目（下記（1丁目11番）以外）」「大室」「藤ケ谷（1900番地台）」。
  ・丁目のある地区はその丁目だけ（「明原1～4丁目」は1〜4丁目）。（ ）で番地が書いてある地区は、番地の境目が分からないので、その町丁の候補にする
    （例：青葉台一丁目は「青葉台1丁目（22～25番）」「青葉台1丁目（1～21番・27・28番）」の2つ）。
  ・丁目のない地区は e-Stat の丁目のない町丁だけ（同じ町に丁目のない地区がないときは、丁目のある町丁の候補にもする）。
  ・町会・自治会の名前の地区（柏地域。d が「町会・自治会」）は、場所が分からないので地図とつながない（町会名で探す）。
  ・gomi.csv で整理番号がなく、町会・自治会で決まる町（「柏 全て」「豊四季 全て」「十余二 全て」など）は、地区の候補なし。
  ・e-Stat の「大字」はとる。丁目は漢数字も算用数字も同じとみる。「ヶ」と「ケ」は同じとみる。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
NAME = "柏市（柏地域）"


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ").replace("（", "(").replace("）", ")")
    return re.sub(r"\s+", "", s)


def kan2int(k):
    if k.isdigit():
        return int(k)
    return KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))


def area_key(a):
    """地区 → (町名, 丁目の一覧 / None, 番地などの（ ）があるか)。町会・自治会の地区は None"""
    if a.get("d"):
        return None
    s = loose(a["n"])
    sub = "(" in s
    s = re.sub(r"\(.*", "", s)
    m = re.fullmatch(r"(.+?)(\d+)(?:[~～〜](\d+))?丁目", s)
    if not m:
        return s, None, sub
    return m[1], list(range(int(m[2]), int(m[3] or m[2]) + 1)), sub


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)。「大字」はとる"""
    s = re.sub(r"^大字", "", loose(t))
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", s)
    if not m:
        return s, None
    return m[1], kan2int(m[2])


def candidates(keys, town, ch):
    same = [(i, k[1], k[2]) for i, k in enumerate(keys) if k and k[0] == town]
    if not same:
        return []
    has_ch = any(chs for _, chs, _ in same)
    has_none = any(chs is None for _, chs, _ in same)
    out = []
    for i, chs, sub in same:
        if ch is None:
            if chs is None or not has_none:
                out.append(i)
        elif chs is None:
            if not has_ch:
                out.append(i)
        elif ch in chs:
            out.append(i)
    return out


def town_info(towns, cal):
    keys = [area_key(a) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        town, ch = estat(t["name"])
        c = candidates(keys, town, ch)
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        out.append({"c": c})
    print(f"  {NAME}：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（「明原1～4丁目」でも「明原2丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        k = area_key(a)
        if not k:
            continue
        town, chs, _ = k
        out.setdefault(town, set()).add(i)
        for n in chs or []:
            out.setdefault(f"{town}{n}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
