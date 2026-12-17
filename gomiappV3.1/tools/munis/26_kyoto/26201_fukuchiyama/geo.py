"""京都府 福知山市（26201）：e-Stat の町丁 → アプリの地区（自治会）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/26_京都府/26201_福知山市/地図/r2ka26201.kml

福知山市の e-Stat の町丁は「惇明京町」「下豊富荒河ヒルズ」「菟原菟原下一」「字額田上町」「河守上仏性寺」のように、
地区名か大字（菟原・細見・川合・字畑・字直見・河守上・有路上…）のあとに自治会の名前が付いた形になっている。
前の部分から市の地区（下の OAZA）を決め、残りがその地区の自治会名（市の「家庭ごみの収集日程表」）と同じなら、その自治会にする（決まり A1）。
同じ名前の自治会がほかの地区にもある（辻・上野・下町・宮垣・千原）ので、地区の中だけでくらべる。
くらべるときにそろえるのは、表記のちがいだけ：
  ・全角・半角、ヶ・ケ・が、ノ・の（丸田ヶ丘＝丸田ケ丘、一の宮＝一ノ宮）
  ・下の ALIAS：異体字（仏性寺＝佛性寺）
  ・「南山（東部・西部）」「有路上(南一・…・北四）」はかっこの中を付けた名前（南山東部・有路上南一）でもくらべる
  ・「上町（額田）」「上町（板生）」は、大字（額田・板生）が同じときだけ
同じ名前がないもの（金山天座一区・二区と「天座区」、有路下市原谷と「市原」、細見みわ、長田野工業団地など）は、地区を決めない（推測しない）。
"""
import re
import unicodedata

TOWN_SEARCH = True     # e-Stat の町名（惇明京町など）でも探せるようにする（決まり B2）
# e-Stat の町丁の名前の頭 → 市の地区（長いものから先に見る）
OAZA = {
    "菟原": "三和", "細見": "三和", "川合": "三和",
    "字畑": "夜久野", "字額田": "夜久野", "字千原": "夜久野", "字直見": "夜久野", "字板生": "夜久野", "字平野": "夜久野", "字": "夜久野",
    "河守上": "大江", "河守": "大江", "河西": "大江", "河東": "大江", "有路上": "大江", "有路下": "大江",
}
ALIAS = {"仏性寺": "佛性寺"}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace(" ", "")
    return s.translate(str.maketrans({"ヶ": "ケ", "が": "ケ", "ガ": "ケ", "の": "ノ"}))


def names_of(n):
    """自治会名 → くらべる名前の一覧と、かっこの中の大字（「上町（板生）」→ 板生）"""
    m = re.fullmatch(r"(.*?)[(（](.*)[)）]", unicodedata.normalize("NFKC", n))
    if not m:
        return [n], None
    base, inner = m[1], m[2]
    if inner in ("額田", "板生"):
        return [base], inner
    return [base + x for x in inner.split("・")], None


def area_index(cal):
    idx = {}
    for i, a in enumerate(cal["areas"]):
        ns, oaza = names_of(a["n"])
        for n in ns:
            idx.setdefault((a["r"], loose(n)), []).append((i, oaza))
    return idx


def split_name(name, regions):
    """e-Stat の名前 → (地区, 大字, 残り)"""
    for r in sorted(regions, key=len, reverse=True):
        if name.startswith(r):
            rest = name[len(r):]
            return [(r, None, rest or name)]
    out = [(OAZA[o], o.lstrip("字"), name[len(o):] or o) for o in sorted(OAZA, key=len, reverse=True) if name.startswith(o)]
    return out or [(None, None, name)]


def candidates(name, idx, regions):
    """頭の取り方が2つあるとき（河守上野＝河守＋上野、河守上＋野）は、自治会名に合うほう"""
    for reg, oaza, rest in split_name(name, regions):
        c = candidates1(reg, oaza, rest, idx)
        if c:
            return c
    return []


def candidates1(reg, oaza, rest, idx):
    if not reg:
        return []
    rest = ALIAS.get(rest, rest)
    hits = idx.get((reg, loose(rest)), [])
    if not hits and oaza:
        hits = idx.get((reg, loose(oaza + rest)), [])      # 有路上南一 → 「有路上（南一）」
    exact = [i for i, o in hits if o and o == oaza]
    if exact:
        return sorted(exact)
    return sorted(i for i, o in hits if o is None)


def town_info(towns, cal):
    regions = sorted({a["r"] for a in cal["areas"]})
    idx = area_index(cal)
    out, miss, multi, used = [], [], 0, set()
    for t in towns:
        c = candidates(t["name"], idx, regions)
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        used |= set(c)
        out.append({"c": c})
    print(f"  福知山市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(sorted(set(miss)))}）、地区の候補が2つ以上 {multi}")
    print(f"  福知山市：e-Stat の町丁に出てこない自治会 {len(cal['areas']) - len(used)}（{'・'.join(a['r'] + a['n'] for i, a in enumerate(cal['areas']) if i not in used)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """「南山（東部・西部）」「有路上(南一・…）」は、かっこの中を付けた名前でも探せるように"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        ns, _ = names_of(a["n"])
        if len(ns) > 1 or ns[0] != a["n"]:
            for n in ns:
                out.setdefault(n, set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
