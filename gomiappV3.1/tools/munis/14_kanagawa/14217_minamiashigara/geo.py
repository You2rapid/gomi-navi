"""神奈川県 南足柄市（14217）：e-Stat の町丁（大字）→ アプリの地区（自治会）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14217_南足柄市/地図/r2ka14217.kml

市のカレンダーは自治会の名前で分けてある。自治会と大字の対応表は市の資料にないので、
  ・大字と同じ名前の自治会があれば、その自治会（怒田は上怒田・下怒田の2つ。日程は同じ）。
  ・塚原は大字と同じ名前の自治会がない。大字の名前にない自治会（日向・板屋窪・日影・グリーンヒル・矢佐芝・いずみ・山崎・台河原）を
    候補にする（人がやること：市に聞く）。地蔵堂は矢倉沢の中の地名なので矢倉沢の候補に入れる（日程は同じ）。
  ・小市は自治会がカレンダーにないので候補なし（人がやること）。
"""
TOWN_SEARCH = True
MAP = {"怒田": ["上怒田", "下怒田"], "矢倉沢": ["矢倉沢", "地蔵堂"],
       "塚原": ["日向", "板屋窪", "日影", "グリーンヒル", "矢佐芝", "いずみ", "山崎", "台河原"], "小市": []}


def town_info(towns, cal):
    idx = {a["n"]: i for i, a in enumerate(cal["areas"])}
    out, miss = [], []
    for t in towns:
        names = MAP.get(t["name"], [t["name"]] if t["name"] in idx else None)
        if names is None:
            miss.append(t["name"])
            names = []
        out.append({"c": [idx[n] for n in names]})
    if miss:
        raise ValueError(f"南足柄市：自治会が決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
