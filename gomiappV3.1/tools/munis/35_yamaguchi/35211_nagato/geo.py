"""山口県 長門市（35211）：町丁 → 収集日の地区の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35211_長門市/地図/r2ka35211.kml

対応のさせ方（決まり A1：市の資料の名前で。近くの町から「たぶん」で決めない）：
  e-Stat の町丁は大字（通・仙崎・東深川・三隅上・油谷伊上 など）で、市のカレンダーの対象は自治会（区）や地区の名前。
  - 大字の名前（「油谷」「日置」「深川」をのぞいた残り）が、カレンダーの対象の名前と同じものは、その地区に決める
    （通 → C-2「通全区」、俵山・渋木・真木 → A-2、深川湯本 → A-2「湯本区」、日置野田 → 日置地区-1「野田北・野田南」、
     油谷久富・新別名 → 第1ブロック①、油谷河原・蔵小田 → ②、油谷伊上 → ③、油谷川尻 → 第2ブロック②「川尻東西地区」）。
  - ほかは、大字の地域（長門・三隅・日置・油谷。大字の名前の頭で分かる）の地区をみな候補にする（使う人がえらぶ）。
    油谷向津具上・下はカレンダーの「第2ブロック（宇津賀・川尻・向津具地区）」なので第2ブロックの地区を候補にする。
    油谷津黄・後畑・角山は、どのブロックかカレンダーに書いていないので、油谷地区の地区をみな候補にする。
"""
import re

# e-Stat の大字 → (地域, 地区名の一覧（None はその地域の地区みな）)
TOWNS = [
    ("通", "長門地区", ["C-2"]), ("俵山", "長門地区", ["A-2"]), ("渋木", "長門地区", ["A-2"]), ("真木", "長門地区", ["A-2"]),
    ("深川湯本", "長門地区", ["A-2"]), ("仙崎", "長門地区", None), ("東深川", "長門地区", None), ("西深川", "長門地区", None),
    ("三隅", "三隅地区", None),
    ("日置野田", "日置地区", ["日置地区-1"]), ("日置", "日置地区", None),
    ("油谷久富", "油谷地区", ["第1ブロック①（久富・新別名地区）"]), ("油谷新別名", "油谷地区", ["第1ブロック①（久富・新別名地区）"]),
    ("油谷河原", "油谷地区", ["第1ブロック②（河原・蔵小田地区）"]), ("油谷蔵小田", "油谷地区", ["第1ブロック②（河原・蔵小田地区）"]),
    ("油谷伊上", "油谷地区", ["第1ブロック③（伊上地区）"]), ("油谷川尻", "油谷地区", ["第2ブロック②（小田・中ノ森・川尻東西地区）"]),
    ("油谷向津具", "油谷地区", "第2ブロック"), ("油谷", "油谷地区", None),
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
                    raise SystemExit(f"geo.py：{key} の地区 {names} がカレンダーにありません")
            return region, idx
    return "", []


def town_info(towns, cal):
    return [dict(zip(("r", "c"), candidates(t["name"], cal["areas"]))) for t in towns]


def extra(cal):
    return {}


def search_words(cal):
    """カレンダーの対象の名前（区・町・地区の名前）でも地区が出るようにする"""
    out = {}

    def add(w, i):
        w = w.strip()
        if w and i not in out.setdefault(w, []):
            out[w].append(i)

    for i, a in enumerate(cal["areas"]):
        if a["r"] in ("長門地区", "日置地区"):
            for w in a["d"].split("、"):
                w = re.sub(r"（.*?）", "", w)
                m = re.match(r"(.+?)(\d)(?:区)?・(\d)(?:・(\d))?区$", w)      # 正明市1区・2区、鳥越1・2区
                if m:
                    add(m.group(1), i)
                    for g in m.groups()[1:]:
                        if g:
                            add(f"{m.group(1)}{g}区", i)
                    continue
                add(w, i)
                if w.endswith("全区"):
                    add(w[:-2], i)
                elif w.endswith("区"):
                    add(w[:-1], i)
        else:
            inner = re.search(r"（(.*)）", a["n"]).group(1)
            for w in re.split(r"[・、]", inner):
                w = re.sub(r"（.*?）|以東|以西|地区$", "", w)
                add(w, i)
    return out
