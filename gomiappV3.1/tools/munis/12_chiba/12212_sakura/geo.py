"""千葉県 佐倉市（12212）：町丁 → 収集日の地区。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
地図（KML）は 元データ/12_千葉県/12212_佐倉市/地図/r2ka12212.kml

佐倉市は、市で1つの「ごみ収集カレンダー」（分別一覧表の裏面。地区の分けはない）なので、市内の町丁はみな同じ地区（佐倉市（全域））。
名前のない形（e-Stat の町丁の名前が空のもの）だけは、どこか分からないので候補なし。
地区が1つなので、検索用の町名は作らない（TOWN_SEARCH = False）。
"""
TOWN_SEARCH = False


def town_info(towns, cal):
    return [{"r": "", "c": [0] if t["name"] else []} for t in towns]


def extra(cal):
    return {}
