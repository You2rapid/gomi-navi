"""山口県 田布施町（35343）：町丁（大字） → 収集日の地区の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35343_田布施町/地図/r2ka35343.kml

対応のさせ方（決まり A1：町の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字（大字宿井・大字波野・大字麻郷 など11）。町の資料（収集日程表のページ）には、コース・地区ごとの
  ごみステーションの名前の一覧があるだけで、大字とコースの対応はない。そこで、名前が同じものだけ使う：
  - 大字の名前が地区の名前と同じ（麻郷）→ その地区。
  - 大字の名前で始まるごみステーションがある → そのステーションの地区
    （宿井 → 宿井（城南・A）、波野 → 波野団地北…（東田布施・A）、馬島 → 馬島（麻里府・B）、中央南 → 中央南（西田布施・B）など）。
  - 大波野は「大波野中」「大波野上」（A）があるが、小行司（小行司コース）も大字大波野にあるので（登記の住所）、A と小行司の2つを候補にする。
  - どれにも当たらない大字（上田布施・下田布施・別府・麻郷奥）は候補なし。地区・ステーションの名前で探してもらう（search_words）。
"""

EXTRA = {"大波野": ["小行司"]}     # 名前で当たる地区のほかに候補に入れる地域（上の説明）


def candidates(name, areas):
    n = name.removeprefix("大字")
    hit = [i for i, a in enumerate(areas) if a["r"] == n or any(m.startswith(n) for m in a.get("d", "").split("・"))]
    hit += [i for i, a in enumerate(areas) if a["r"] in EXTRA.get(n, []) and i not in hit]
    regions = {areas[i]["r"] for i in hit}
    return {"r": regions.pop() if len(regions) == 1 else "", "c": hit}


def town_info(towns, cal):
    return [candidates(t["name"], cal["areas"]) for t in towns]


def extra(cal):
    return {}


def search_words(cal):
    """地区の名前（城南・東田布施…）とごみステーションの名前で、地区が出るようにする"""
    out = {}

    def add(w, i):
        w = w.strip().removesuffix("の一部")
        if w and i not in out.setdefault(w, []):
            out[w].append(i)

    for i, a in enumerate(cal["areas"]):
        add(a["r"], i)
        for p in a.get("d", "").split("・"):
            add(p, i)
    return out
