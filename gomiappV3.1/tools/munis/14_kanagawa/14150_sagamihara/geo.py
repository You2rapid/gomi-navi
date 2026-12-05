"""神奈川県 相模原市（14150）：e-Stat の町丁 → アプリの地区（地域別収集曜日の表の行と夜間収集地区）。川崎市の geo.py と同じ形。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は区ごとに 元データ/14_神奈川県/14150_相模原市/地図/r2ka14151.kml〜r2ka14153.kml

地区名は市の表のとおり「相原」「太井（金丸、根本以外）」「淵野辺1～4丁目」「下九沢（緑区のみ）」のような形。
  ・同じ区の中で、地区名の町名と「○丁目」が e-Stat の町丁と合うものを候補にする。かっこ（）の中は見ない。
    字で分かれる大字（太井・川尻・中野）は、e-Stat では分けられないので、その大字の候補が2つ以上になる（使う人が選ぶ。決まり A1）。
  ・夜間収集地区（「橋本3・6丁目の一部（橋本駅北口地区・夜間収集）」）は町丁の「一部」なので、その町丁の候補の1つになる。
  ・e-Stat の町名のかっこ（「下九沢（番一）」「横山（一）」）は見ない。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("～", "〜").replace("~", "〜").replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def nums(spec):
    """「1・3〜5」→ [1, 3, 4, 5]"""
    out = []
    for part in re.split(r"[・、,]", spec):
        a, _, b = part.partition("〜")
        if a.isdigit():
            out += list(range(int(a), int(b if b.isdigit() else a) + 1))
    return out


def area_keys(n):
    """地区名 → [(町名, 丁目の一覧 / None（町ぜんぶ）), …]"""
    s = loose(n).lstrip("※")
    while True:   # かっこの中を消す（「戸塚町（ハローワーク戸塚（戸塚町3722番地）より北側）」のように入れ子もある）
        t = re.sub(r"\([^()]*\)|【[^】]*】", "", s)
        if t == s:
            break
        s = t
    s = s.split("※")[0]
    segs = []
    for part in re.split(r"[・、]", s):
        if segs and (part[:1].isdigit() or not part):
            segs[-1] += "・" + part
        else:
            segs.append(part)
    out = []
    for seg in segs:
        m = re.match(r"(\D+?)(\d.*)?$", seg)
        if not m:
            continue
        town = re.sub(r"(全域|の一部|一部)$", "", m[1])
        rest = (m[2] or "").replace("丁目〜", "〜")
        ch = sorted({k for x in re.findall(r"(\d+(?:[・〜]\d+)*)丁目", rest) for k in nums(x)})
        if town:
            out.append((town, ch or None))
    return out


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    t = re.sub(r"\(.*?\)", "", loose(t))
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t)
    if not m:
        return t, None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def match(keys, ward, town, ch, same):
    """同じ区の地区のうち、町名が same で、丁目が合うもの。丁目の書いてある行が合えばそれを先に使う
    （e-Stat に丁目がない町丁は、丁目の書いてない行を先に使う）"""
    exact = [i for i, (r, ks) in enumerate(keys)
             if r == ward and any(same(tw) and chs is not None and ch is not None and ch in chs for tw, chs in ks)]
    whole = [i for i, (r, ks) in enumerate(keys) if r == ward and any(same(tw) and chs is None for tw, chs in ks)]
    if ch is not None:
        return exact or whole
    return whole or [i for i, (r, ks) in enumerate(keys) if r == ward and any(same(tw) for tw, _ in ks)]


def town_info(towns, cal):
    night = [("夜間収集" in a["n"]) for a in cal["areas"]]
    keys = [(a["r"], area_keys(a["n"])) if not nt else (None, []) for a, nt in zip(cal["areas"], night)]
    nkeys = [(a["r"], area_keys(a["n"])) if nt else (None, []) for a, nt in zip(cal["areas"], night)]
    out, miss, multi = [], [], 0
    for t in towns:
        ward = t.get("city", "").replace("相模原市", "")
        town, ch = estat(t["name"])
        c = match(keys, ward, town, ch, lambda tw: tw == town)
        if c:   # 夜間収集地区（町丁の一部）は、ふつうの行に足す候補
            c += match(nkeys, ward, town, ch, lambda tw: tw == town)
        if not c:
            miss.append(f"{ward}{t['name']}")
        elif len(c) > 1:
            multi += 1
        out.append({"c": c, "r": ward})
    print(f"  相模原市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（表の書き方「淵野辺1～4丁目」でも「淵野辺3丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        for town, chs in area_keys(a["n"]):
            out.setdefault(town, set()).add(i)
            for k in chs or []:
                out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
