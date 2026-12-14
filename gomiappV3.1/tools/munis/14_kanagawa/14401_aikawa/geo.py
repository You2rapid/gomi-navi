"""神奈川県 愛川町（14401）：e-Stat の町丁（大字）→ アプリの地区（収集ブロック）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14401_愛川町/地図/r2ka14401.kml

町の「ごみ・資源物収集カレンダー」（2026nihonB3.pdf の4ページ目）の「収集ブロック・収集地区」の表のとおり：
  半原・田代 … 半原全域・田代全域
  春日台     … 春日台全域・中津の一部（大塚・六倉（上段）・上熊坂（菅原地区））
  高峰・中津① … 高峰（角田全域・三増全域・中津の一部（大塚下・下六倉））と中津①（県道65号線から内陸工業団地側）
  中津②     … 県道65号線から中津川側
  ・中津は県道や地区（大塚・六倉など）で分かれ、e-Stat の境界は大字の中津まで（丁目がない）なので候補3つ。
  ・表の中津の中の地区の名前（大塚・六倉（上段）・上熊坂（菅原地区）・大塚下・下六倉）は検索用の呼び名にする（search_words）。
  ・八菅山・棚沢は表にない（人がやること：町に聞く）。候補なし。
"""
TOWN_SEARCH = True
MAP = {"半原": ["半原・田代"], "田代": ["半原・田代"], "角田": ["高峰・中津①"], "三増": ["高峰・中津①"],
       "中津": ["春日台", "高峰・中津①", "中津②"], "八菅山": [], "棚沢": []}


def town_info(towns, cal):
    idx = {a["n"]: i for i, a in enumerate(cal["areas"])}
    out, miss = [], []
    for t in towns:
        names = ["春日台"] if t["name"].startswith("春日台") else MAP.get(t["name"])
        if names is None:
            miss.append(t["name"])
            names = []
        out.append({"c": [idx[n] for n in names]})
    if miss:
        raise ValueError(f"愛川町：収集ブロックが決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """表に出てくる中津の中の地区の名前（大塚・六倉など）で探せるようにする"""
    idx = {a["n"]: i for i, a in enumerate(cal["areas"])}
    words = {"大塚": ["春日台"], "上熊坂": ["春日台"], "菅原": ["春日台"], "六倉": ["春日台", "高峰・中津①"],
             "大塚下": ["高峰・中津①"], "下六倉": ["高峰・中津①"]}
    return {w: [idx[n] for n in ns] for w, ns in words.items()}
