"""山口県 柳井市（35212）：町丁 → 収集日の地区（自治会）の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35212_柳井市/地図/r2ka35212.kml

対応のさせ方（決まり A1：市の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字・町（柳井・古開作・新庄・伊保庄・南町一丁目 など）で、市のカレンダーの地区は自治会（300）。
  - 町の名前（「〇丁目」をのぞく）と同じ名前の自治会があれば、その自治会に決める
    （姫田・片野西・東土手・新天地・北浜・南浜〇丁目・旭ヶ丘。山根は自治会「山根」「山根西」の2つを候補にする）。
  - 新市・新市北・新市南・新市沖は自治会「新市六・新市中・新市三」、天神は柳井地区の「天神二・天神北・天神南」を候補にする（名前の頭が同じ）。
  - 町の名前が市の地区の名前（日積・伊陸・新庄・余田・伊保庄・阿月・大畠）のものは、その地区の自治会をみな候補にする。
    遠崎は、大畠地区の自治会「遠崎本町」があるので、大畠地区の自治会をみな候補にする。
  - 名前に「柳井」「南町」「中央」「駅南」「土手」があるもの（柳井・柳井津・南町〇丁目・ニュータウン南町・中央〇丁目・駅南・土手町）は、
    柳井地区の自治会（グランビュー南町・サントノーレ柳井中央・ヴィークス柳井駅南・土手 など）があるので、柳井地区の自治会をみな候補にする。
  - 古開作・神代は、市の資料にどの地区か書いていないので候補なし。平郡は収集日が問い合わせ（地区に入れていない）なので候補なし。
"""
import re

# (町の名前の頭, 地域, 自治会の名前の一覧（None はその地域の自治会みな、文字列は名前の頭）)
TOWNS = [
    ("姫田", "柳井地区", ["姫田"]), ("片野西", "柳井地区", ["片野西"]), ("東土手", "柳井地区", ["東土手"]),
    ("新天地", "柳井地区", ["新天地"]), ("北浜", "柳井地区", ["北浜"]), ("南浜", "柳井地区", ["南浜"]),
    ("旭ヶ丘", "伊保庄地区", ["旭ヶ丘"]), ("山根", "柳井地区", ["山根", "山根西"]),
    ("新市", "柳井地区", "新市"), ("天神", "柳井地区", "天神"),
    ("日積", "日積地区", None), ("伊陸", "伊陸地区", None), ("新庄", "新庄地区", None), ("余田", "余田地区", None),
    ("伊保庄", "伊保庄地区", None), ("阿月", "阿月地区", None), ("大畠", "大畠地区", None), ("遠崎", "大畠地区", None),
    ("柳井", "柳井地区", None), ("南町", "柳井地区", None), ("ニュータウン南町", "柳井地区", None), ("中央", "柳井地区", None),
    ("駅南", "柳井地区", None), ("土手町", "柳井地区", None),
]


def candidates(name, areas):
    n = name.replace("大字", "")
    for key, region, names in sorted(TOWNS, key=lambda t: -len(t[0])):
        if n.startswith(key):
            if isinstance(names, str):
                idx = [i for i, a in enumerate(areas) if a["r"] == region and a["n"].startswith(names)]
            else:
                idx = [i for i, a in enumerate(areas) if a["r"] == region and (names is None or a["n"] in names)]
                if names is not None and len(idx) != len(names):
                    raise SystemExit(f"geo.py：{key} の自治会 {names} がカレンダーにありません")
            if not idx:
                raise SystemExit(f"geo.py：{key} の候補がありません")
            return region, idx
    return "", []


def town_info(towns, cal):
    return [dict(zip(("r", "c"), candidates(t["name"], cal["areas"]))) for t in towns]


def extra(cal):
    return {}


def search_words(cal):
    """自治会の名前の（ ）をのぞいた名前（上田・東後地・瀬戸側・中村・みどり）と、地区の名前（日積・伊陸 など）でも出るようにする"""
    out = {}

    def add(w, i):
        w = w.strip()
        if w and i not in out.setdefault(w, []):
            out[w].append(i)

    for i, a in enumerate(cal["areas"]):
        base = re.sub(r"（.*?）", "", a["n"])
        if base != a["n"]:
            add(base, i)
        add(a["r"], i)
        add(a["r"].removesuffix("地区"), i)
    return out
