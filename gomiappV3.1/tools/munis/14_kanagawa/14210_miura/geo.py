"""神奈川県 三浦市（14210）：e-Stat の町丁 → アプリの地区（三崎地区・南下浦地区・初声地区・南下浦・初声地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14210_三浦市/地図/r2ka14210.kml

市のカレンダーは「三崎地区」「南下浦地区」「初声地区」「南下浦・初声地区」の4つ。市の資料に町名と地区の表はないので、
旧町の名前で決める（三崎町・三崎一〜五丁目などの旧三崎町の町 → 三崎地区、南下浦町 → 南下浦地区、初声町 → 初声地区）。
  ・「南下浦・初声地区」がどこかは市の資料に書いていない。南下浦町のどこかと考えられるので、南下浦町の町は
    「南下浦地区」と「南下浦・初声地区」の候補2つにする（人がやること：市に聞く）。
    「南下浦・初声地区」の収集日は「初声地区」と同じ（カレンダーで確かめた）。
"""
TOWN_SEARCH = True


def area_of(name):
    if name.startswith("南下浦町"):
        return ["南下浦地区", "南下浦・初声地区"]
    if name.startswith("初声町"):
        return ["初声地区"]
    if name.startswith("三崎") or name.endswith("町"):
        return ["三崎地区"]   # 三崎一〜五丁目・三崎町○○・三崎港と、城山町・東岡町などの町（旧三崎町）
    return []


def town_info(towns, cal):
    idx = {a["n"]: i for i, a in enumerate(cal["areas"])}
    out, miss = [], []
    for t in towns:
        hit = area_of(t["name"])
        if not hit:
            miss.append(t["name"])
        out.append({"c": [idx[n] for n in hit]})
    if miss:
        raise ValueError(f"三浦市：地区が決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
