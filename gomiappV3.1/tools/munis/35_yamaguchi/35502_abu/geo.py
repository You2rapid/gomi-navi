"""山口県 阿武町（35502）：町丁（大字） → 収集日の地区の候補。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
地図（KML）は 元データ/35_山口県/35502_阿武町/地図/r2ka35502.kml

対応のさせ方（決まり A1：町の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字7（奈古・木与・宇田・惣郷・福田上・福田下・宇生賀）。町の資料（ガイドブック）の地区は「奈古・福賀・宇田郷」の3つで、
  大字と地区の一覧はない（集積場の地図は QR コードの先の Web で、ガイドブックにはない）。
  そこで、大字の名前が地区の名前と同じもの（大字奈古 → 奈古地区）だけを候補にする。ほかの6つは候補なし（地区の名前で探せる）。
"""


def town_info(towns, cal):
    names = [a["n"].removesuffix("地区") for a in cal["areas"]]
    return [{"r": "", "c": [i for i, n in enumerate(names) if t["name"].removeprefix("大字") == n]} for t in towns]


def extra(cal):
    return {}
