"""愛知県 名古屋市（23100）：e-Stat の町丁・字 → アプリの地区（ごみ収集日検索の表の1行）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域（区））
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は区ごとに 元データ/23_愛知県/23100_名古屋市/地図/r2ka23101.kml〜r2ka23116.kml

地区は表の1行（「葵一丁目 1〜19」「赤坂町1丁目 富士見台学区」「鳴海町 相原町」「天白町 野並 相生 野並学区」「笹塚町1丁目、2丁目 上記以外」）。
長い行は「町名（ちがう区分の曜日）」で、説明（d）の最初に行の名前がある。
  ・行の名前を空白で区切り、前から「町名・丁目・大字・字」として読む（「葵一丁目、二丁目」は葵一丁目と葵二丁目）。
    e-Stat の町丁・字の名前（「天白町大字野並字相生」「鳴海町字相原町」「青柳町五丁目」）を「大字」「字」「丁目」で区切ったものと、前から合うところまでを見る。
  ・同じ区の中で、e-Stat の町丁と前から合う行を候補にする。行に丁目が書いていない（「相生町」）ときは、その町のすべての丁目の候補。
    もっと細かく合う行（丁目・字まで合う）があれば、そちらだけ。
  ・行のうしろに番・学区・通りの側・建物などが書いてある行は、その町丁の候補の1つになる（使う人が地区の説明でえらぶ）。
  ・町名の書き方の「ヶ」「ケ」、漢数字と数字の丁目、字体のちがい（彌・弥、劔・劒・剱、龍・竜）は同じに読む。行の「(字なし)」は消して読む。
"""
import re
import unicodedata

TOWN_SEARCH = True
KNUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
# 字体のちがい（e-Stat「彌富町」「御劔町」「八劒町」「龍宮町」→ 市の表「弥富町」「御剱町」「八剱町」「竜宮町」）
VARIANT = str.maketrans({"彌": "弥", "劔": "剱", "劒": "剱", "龍": "竜"})
CHOME = r"([0-9]+|[一二三四五六七八九十]+)丁目"


def knum(k):
    if k.isdigit():
        return int(k)
    if len(k) == 1:
        return KNUM[k]
    if k.startswith("十"):
        return 10 + KNUM.get(k[1:], 0)
    return KNUM[k[0]] * 10 + KNUM.get(k[2:], 0)


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    s = s.translate(VARIANT)
    s = re.sub(r"\s+", "", s)
    return re.sub(CHOME, lambda m: f"{knum(m[1])}丁目", s)


def split_parts(s):
    """町名 → ["天白町", "野並", "相生"]・["葵", "1丁目"]（大字・字・丁目で区切る）"""
    s = loose(s)
    out = []
    for p in re.split(r"大字|字", s):
        if not p:
            continue
        m = re.fullmatch(r"(.+?)(\d+丁目)", p)
        out += [m[1], m[2]] if m else [p]
    return out


def row_name(a):
    """地区 → 表の行の名前（長い行は説明 d の最初）"""
    return a["d"].split("。")[0] if "（" in a["n"] and a.get("d") else a["n"]


def expand(tok):
    """「葵一丁目、二丁目」→ ["葵一丁目", "葵二丁目"]、「北浦、北西出」→ ["北浦", "北西出"]"""
    tok = tok.replace("(字なし)", "")
    items = [x for x in re.split(r"、", tok) if x]
    out, base = [], ""
    for x in items:
        if re.fullmatch(CHOME, x) and base:
            out.append(base + x)
        else:
            m = re.fullmatch(r"(.+?)" + CHOME, x)
            base = m[1] if m else x
            out.append(x)
    return out


def specs(name):
    """行の名前 → [(前から k 個のことばの組み合わせの町名の部分のリスト, k)]（長いものから）"""
    toks = name.split(" ")
    out = []
    for k in range(len(toks), 0, -1):
        combos = [[]]
        for t in toks[:k]:
            ex = expand(t)
            combos = [c + split_parts(e) for c in combos for e in ex]
        out.append((combos, k, len(toks)))
    return out


def town_info(towns, cal):
    by_ward = {}
    for i, a in enumerate(cal["areas"]):
        by_ward.setdefault(a["r"], []).append((i, specs(row_name(a))))
    out, miss, multi = [], [], 0
    for t in towns:
        ward = t.get("city", "").replace("名古屋市", "")
        e = split_parts(t["name"])
        ej = ["".join(e[:j]) for j in range(1, len(e) + 1)]
        best, c = 0, []
        for i, sp in by_ward.get(ward, []):
            for combos, k, n in sp:
                depth = 0
                for cb in combos:
                    s = "".join(cb)
                    if s in ej:
                        depth = max(depth, ej.index(s) + 1)
                if depth:
                    if depth > best:
                        best, c = depth, [i]
                    elif depth == best:
                        c.append(i)
                    break
        if not c:
            miss.append(f"{ward}{t['name']}")
        elif len(c) > 1:
            multi += 1
        out.append({"c": c, "r": ward})
    print(f"  名古屋市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss[:80])}）、地区の候補が2つ以上 {multi}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """町名（「葵一丁目」「鳴海町相原町」「相原町」）→ その町の行"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        toks = row_name(a).split(" ")
        first = expand(toks[0])
        words = set(first)
        if toks[0] in ("鳴海町", "大高町", "天白町", "猪高町") and len(toks) > 1:
            for x in expand(toks[1]):
                words.update({x, toks[0] + x})
        for w in words:
            w = w.replace("(字なし)", "")
            if w:
                out.setdefault(w, set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
