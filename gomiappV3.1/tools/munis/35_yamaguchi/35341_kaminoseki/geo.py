"""山口県 上関町（35341）：町丁（大字） → 収集日の地区の候補。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
地図（KML）は 元データ/35_山口県/35341_上関町/地図/r2ka35341.kml

対応のさせ方（決まり A1：町の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字4（長島・室津・祝島・八島）。町のカレンダーの地区は6（上関・戸津・中の浦、蒲井・四代、白井田、室津、祝島、八島）。
  地区の名前と大字の名前が同じもの（室津・祝島・八島）だけ、その地区を候補にする。
  大字長島は、どの地区がどこかが町の資料にないので候補なし（地区の名前で探せる）。
"""


def town_info(towns, cal):
    names = [a["n"].removesuffix("地区") for a in cal["areas"]]
    res = []
    for t in towns:
        n = t["name"].removeprefix("大字")
        c = [i for i, x in enumerate(names) if x == n]
        res.append({"r": cal["areas"][c[0]]["r"] if c else "", "c": c})
    return res


def extra(cal):
    return {}
