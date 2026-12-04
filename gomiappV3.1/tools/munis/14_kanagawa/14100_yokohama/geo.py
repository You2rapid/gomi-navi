"""神奈川県 横浜市（14100）：e-Stat の町丁 → アプリの地区（収集曜日の表の行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は区ごとに 元データ/14_神奈川県/14100_横浜市/地図/r2ka14101.kml〜r2ka14118.kml

地区名は市の表のとおり「朝日町1・2丁目」「みなとみらい3～6丁目」「西谷町・西谷1～４丁目」「和泉町1～999番地※一部異なる地域あり」
「日野中央2丁目（32～34番の一部を除く）」「上矢部町2847の一部（国道１号線上の集積場所）」のような形。
  ・同じ区の中で、地区名の中の町名と「○丁目」が e-Stat の町丁と合うものを候補にする。
  ・丁目が書いてない地区（番地・建物だけで分かれる行、町の全域）は、その町のすべての町丁の候補にする。
    番地で分かれる町は、同じ町丁に候補が2つ以上になる（使う人が集積場所の表示で選ぶ。市の表より細かくしない：決まり A1）。
  ・かっこ（）【】の中と「※」のあとは見ない。
"""
import re
import unicodedata

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("～", "〜").replace("~", "〜").replace("ヶ", "ケ").replace("ヵ", "カ").replace("之", "ノ").replace("簑", "蓑")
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
    for part in s.split("・"):
        if segs and (part[:1].isdigit() or not part):
            segs[-1] += "・" + part
        else:
            segs.append(part)
    out = []
    for seg in segs:
        m = re.match(r"(\D+?)(\d.*)?$", seg)
        if not m:
            continue
        town = re.sub(r"(全域|一部|の一部)$", "", m[1])
        rest = (m[2] or "").replace("丁目〜", "〜")
        ch = sorted({k for x in re.findall(r"(\d+(?:[・〜]\d+)*)丁目", rest) for k in nums(x)})
        if out and re.fullmatch(r"\w通", town) and "町" in out[0][0]:
            town = out[0][0].split("町")[0] + "町" + town     # 「福富町仲通・西通・東通」の「西通」→「福富町西通」
        if town:
            out.append((town, ch or None))
    return out


def estat(t):
    """e-Stat の町名 → (町名, 丁目 / None)"""
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", loose(t).replace("ニ丁目", "二丁目"))
    if not m:
        return loose(t), None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def match(keys, ward, town, ch, same):
    """同じ区の地区のうち、町名が same で、丁目が合うもの（e-Stat に丁目がない町は丁目を見ない）"""
    return [i for i, (r, ks) in enumerate(keys)
            if r == ward and any(same(tw) and (chs is None or ch is None or ch in chs) for tw, chs in ks)]


def town_info(towns, cal):
    keys = [(a["r"], area_keys(a["n"])) for a in cal["areas"]]
    out, miss, multi = [], [], 0
    for t in towns:
        ward = t.get("city", "").replace("横浜市", "")
        town, ch = estat(t["name"])
        c = match(keys, ward, town, ch, lambda tw: tw == town)
        if not c:
            # 市の表とe-Stat で「町」の有無だけちがう町（法泉町／法泉、篠原東町／篠原東、黒須田町／黒須田）
            c = match(keys, ward, town, ch, lambda tw: tw in (town + "町", town[:-1] if town.endswith("町") else None))
        if not c:
            # 地区名が「町名＋場所の説明」（瀬戸京急線西側、谷津町京急線東側、師岡町環状線北側…）
            c = match(keys, ward, town, ch, lambda tw: tw.startswith(town) and re.match(r"(京急|環状|国道|県道|相鉄|JR|東急)", tw[len(town):]))
        if not c:
            miss.append(f"{ward}{t['name']}")
        elif len(c) > 1:
            multi += 1
        out.append({"c": c, "r": ward})
    print(f"  横浜市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名と「町名＋○丁目」（表の書き方「みなとみらい3～6丁目」でも「みなとみらい4丁目」で探せる）"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        for town, chs in area_keys(a["n"]):
            out.setdefault(town, set()).add(i)
            for k in chs or []:
                out.setdefault(f"{town}{k}丁目", set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
