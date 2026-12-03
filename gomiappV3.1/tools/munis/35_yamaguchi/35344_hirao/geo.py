"""山口県 平生町（35344）：町丁（大字） → 収集日の地区（コース）の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35344_平生町/地図/r2ka35344.kml

対応のさせ方（決まり A1：町の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字（大字平生町・大字大野北・大字曽根 など11）。町の資料（収集日程表のページ）には、
  「Cコース（主に平生地区）」「Dコース（主に大野・曽根・佐賀地区）」とあるだけで、ステーション・自治会・大字とコースの一覧はない。
  そこで、大字の名前が地区の名前（平生・大野・曽根・佐賀）で始まるものだけ、そのコースを候補にする
  （平生町・平生村 → C、大野北・大野南・曽根・佐賀 → D）。「主に」なので、境目のあたりはちがうことがある（地区の説明に書いた）。
  どれにも当たらない大字（宇佐木・小郡・尾国・竪ヶ浜・佐合島）は候補なし。
"""
import re


def words(cal):
    """コース → 地区の名前（説明の「主に○○・○○地区」から）"""
    out = []
    for a in cal["areas"]:
        m = re.search(r"主に(.+?)地区", a.get("d", ""))
        out.append(m.group(1).split("・") if m else [])
    return out


def town_info(towns, cal):
    ws = words(cal)
    res = []
    for t in towns:
        n = t["name"].removeprefix("大字")
        res.append({"r": "", "c": [i for i, w in enumerate(ws) if any(n.startswith(x) for x in w)]})
    return res


def extra(cal):
    return {}


def search_words(cal):
    """地区の名前（平生・大野・曽根・佐賀）で、コースが出るようにする"""
    out = {}
    for i, w in enumerate(words(cal)):
        for x in w:
            out.setdefault(x, []).append(i)
    return out
