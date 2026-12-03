"""山口県 周防大島町（35305）：町丁（大字） → 収集日の地区の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35305_周防大島町/地図/r2ka35305.kml

対応のさせ方（決まり A1：町の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字（大字久賀・大字小松・大字伊保田 など35）。町の資料（カレンダーのページ）には、地区（A久賀〜J浮島）ごとの
  自治会の名前の一覧があるだけで、大字と地区の対応はない。そこで、名前が同じものだけ使う：
  - 大字の名前が地域の名前と同じ（久賀・浮島）→ その地域の地区（久賀は A・B の2つが候補）。
  - 大字の名前（「○○島」は「島」をとった名前も）で始まる自治会がある → その自治会の地区
    （伊保田 → 伊保田3区… → F東和、平野 → 平野後園… → G東和 など）。2つ以上の地区にあれば候補をみな（森 → 森添（C）・森水上…（F））。
  - どれにも当たらない大字（屋代・三蒲・戸田・椋野・安下庄など）は候補なし。持ち主の決定（2026-12-03）のとおり、このままにして、
    地区・自治会の名前で探してもらう（search_words）。
"""


def candidates(name, areas):
    n = name.removeprefix("大字")
    region = [i for i, a in enumerate(areas) if a["r"] == n]
    if region:
        return {"r": n, "c": region}
    heads = {n, n.removesuffix("島")} - {""}
    hit = [i for i, a in enumerate(areas) if any(m.startswith(h) for m in a.get("d", "").split("・") for h in heads)]
    regions = {areas[i]["r"] for i in hit}
    return {"r": regions.pop() if len(regions) == 1 else "", "c": hit}


def town_info(towns, cal):
    return [candidates(t["name"], cal["areas"]) for t in towns]


def extra(cal):
    return {}


def search_words(cal):
    """地域の名前（久賀・大島・東和・橘・浮島）と、カレンダーのページの自治会の名前で、地区が出るようにする"""
    out = {}

    def add(w, i):
        w = w.strip()
        if w and w != "その他" and i not in out.setdefault(w, []):
            out[w].append(i)

    for i, a in enumerate(cal["areas"]):
        add(a["r"], i)
        for p in a.get("d", "").split("・"):
            add(p, i)
    return out
