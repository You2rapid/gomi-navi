"""山口県 美祢市（35213）：町丁 → 収集日の地区の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35213_美祢市/地図/r2ka35213.kml

対応のさせ方（決まり A1：市の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字（大嶺町東分・伊佐町伊佐・美東町大田・秋芳町秋吉 など33）。
  - 美祢地域：カレンダーの「美祢地域家庭ごみ収集地区割表」の地区の名前（町の名前）で決める。
      大嶺町西分 → A-3、東厚保町〇〇・西厚保町〇〇 → A-4、於福町〇 → C-1、大嶺町北分・大嶺町奥分 → C-2、豊田前町〇〇 → C-3。
      大嶺町東分は B-1（東部）・B-2（西部）・B-3（下領住宅・来福台）に分かれ、伊佐町〇〇は A-1（伊佐町東部）・A-2（伊佐町西部）に分かれるが、
      どの大字がどちらかは表にない（自治会の名前だけ）ので、候補を2つ・3つにする（決まらない）。
  - 美東地域：カレンダーの札の地区は「赤郷・真長田」「大田・綾木」。町の名前と同じなのは美東町大田・美東町綾木だけなので、その2つは「大田・綾木」に決め、
      ほかの美東町〇〇（赤・絵堂・長登・長田・真名）は、市の資料に地区が書いていないので、美東地域の2つを候補にする（決まらない）。
  - 秋芳地域：地域で1つの日程なので、秋芳町〇〇はみな「秋芳地域（全域）」。
"""
import re

# (町の名前の頭, 地域, 地区の名前の頭の一覧)
TOWNS = [
    ("大嶺町西分", "美祢地域", ["A-3"]),
    ("東厚保町", "美祢地域", ["A-4"]), ("西厚保町", "美祢地域", ["A-4"]),
    ("於福町", "美祢地域", ["C-1"]),
    ("大嶺町北分", "美祢地域", ["C-2"]), ("大嶺町奥分", "美祢地域", ["C-2"]),
    ("豊田前町", "美祢地域", ["C-3"]),
    ("大嶺町東分", "美祢地域", ["B-1", "B-2", "B-3"]),
    ("伊佐町", "美祢地域", ["A-1", "A-2"]),
    ("美東町大田", "美東地域", ["大田・綾木"]), ("美東町綾木", "美東地域", ["大田・綾木"]),
    ("美東町", "美東地域", ["赤郷・真長田", "大田・綾木"]),
    ("秋芳町", "秋芳地域", ["秋芳地域"]),
]


def candidates(name, areas):
    for key, region, heads in sorted(TOWNS, key=lambda t: -len(t[0])):
        if name.startswith(key):
            idx = [i for i, a in enumerate(areas) if a["r"] == region and any(a["n"].startswith(h) for h in heads)]
            if len(idx) != len(heads):
                raise SystemExit(f"geo.py：{key} の地区 {heads} がカレンダーにありません")
            return region, idx
    raise SystemExit(f"geo.py：町「{name}」がどの地域か分かりません（TOWNS に足す）")


def town_info(towns, cal):
    return [dict(zip(("r", "c"), candidates(t["name"], cal["areas"]))) for t in towns]


def extra(cal):
    return {}


def search_words(cal):
    """地区割表の町・自治会の名前（「枴田」「来福台」など）、地区の見出し（伊佐町東部など）、地域の名前、
    美東地域の札の名前（赤郷・真長田・大田・綾木）でも出るようにする"""
    out = {}

    def add(w, i):
        w = w.strip()
        if w and i not in out.setdefault(w, []):
            out[w].append(i)

    for i, a in enumerate(cal["areas"]):
        add(a["r"], i)
        add(a["r"].removesuffix("地域"), i)
        m = re.search(r"（(.*?)）", a["n"])
        if m:
            add(m.group(1), i)
            for p in re.split(r"[・ ]", m.group(1)):
                if len(p) >= 2:
                    add(p, i)
        if a["r"] == "美祢地域":
            for p in re.split(r"、", a.get("d", "")):
                add(p, i)
        if a["r"] == "美東地域":
            for p in a["n"].split("・"):
                add(p, i)
    return out
