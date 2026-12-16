"""京都府 舞鶴市（26202）：e-Stat の町丁 → アプリの地区（自治会 381）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）は 元データ/26_京都府/26202_舞鶴市/地図/r2ka26202.kml

舞鶴市の e-Stat の町丁は「倉梯片山」「新舞鶴北吸上」「余部下旭東」のように、大字（倉梯・新舞鶴・余部下…）のあとに
自治会の名前が付いた形になっている。大字を取った残りが、ルールブックの不燃ごみ収集日程表の自治会名と同じなら、その自治会にする（決まり A1）。
くらべるときにそろえるのは、表記のちがいだけ：
  ・全角・半角、ヶ・ケ・が（緑ケ丘＝緑が丘、松ケ崎＝松ヶ崎）
  ・数字（西元町一丁目＝西元町1丁目、本町三丁目＝本町3丁目）と「第」（西吉原一＝西吉原第一）
  ・「三条上・下」「敷島・東敷島」「東昭和・西昭和」のように「・」でまとめた名前は、分けてくらべる
  ・e-Stat で丁目に分かれている町（志楽田園町一丁目・二丁目）は、丁目を取った名前が自治会名なら、その自治会
  ・下の ALIAS：e-Stat と日程表で1字だけちがう名前（町が付く・異体字）
同じ名前がないもの（倉梯倉梯・祖母谷祖母谷のような大字の残りの土地、海上自衛隊・病院・工業地区、「上垣団地」「森日の出団地」のように
日程表の名前と同じとは言えないもの）は、地区を決めない（推測しない）。
"""
import importlib.util
import re
import unicodedata
from pathlib import Path

TOWN_SEARCH = True     # e-Stat の町名（倉梯片山など）でも探せるようにする（決まり B2）
HERE = Path(__file__).resolve().parent
OAZA = ["東大浦", "西大浦", "朝来", "志楽", "与保呂", "倉梯", "祖母谷", "新舞鶴", "余部上", "余部下", "旧舞鶴", "余内", "四所",
        "高野", "中筋", "池内", "岡田上", "岡田中", "岡田下", "八雲", "神崎"]
# e-Stat の名前（大字を取ったもの）→ 日程表の自治会名（1字だけちがうもの）
ALIAS = {"八反田北町": "八反田北", "八反田南町": "八反田南", "伊佐津川荘園": "伊佐津川荘苑",
         "ヴュラージュ滝ケ浦": "ヴィラージュ滝ヶ浦", "舞鶴医療センター宿舎": "医療センター宿舎"}
KN = "〇一二三四五六七八九"


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace(" ", "")
    s = s.translate(str.maketrans({"ヶ": "ケ", "が": "ケ", "ガ": "ケ"}))
    s = re.sub(r"\d", lambda m: KN[int(m.group())], s)
    s = re.sub(r"第([一二三四五六七八九])", r"\1", s)
    return s


def split_names(n):
    """「三条上・下」→ [三条上, 三条下]、「敷島・東敷島」→ [敷島, 東敷島]"""
    parts = n.split("・")
    if len(parts) == 1:
        return parts
    out = [parts[0]]
    for p in parts[1:]:
        out.append(parts[0][:-len(p)] + p if len(p) == 1 else p)
    return out


def area_index(cal):
    idx = {}
    for i, a in enumerate(cal["areas"]):
        for n in split_names(a["n"]):
            idx.setdefault(loose(n), set()).add(i)
    return idx


def candidates(name, idx):
    oz = max((o for o in OAZA if name.startswith(o)), key=len, default=None)
    rest = name[len(oz):] if oz else name
    rest = ALIAS.get(rest, rest)
    c = set()
    for r in split_names(rest):
        k = loose(r)
        if k in idx:
            c |= idx[k]
        else:
            k2 = re.sub(r"[一二三四五六七八九]+丁目$", "", k)
            if k2 != k and k2 in idx:
                c |= idx[k2]
    return sorted(c)


def town_info(towns, cal):
    idx = area_index(cal)
    out, miss, multi = [], [], 0
    used = set()
    for t in towns:
        c = candidates(t["name"], idx)
        if not c:
            miss.append(t["name"])
        elif len(c) > 1:
            multi += 1
        used |= set(c)
        out.append({"c": c})
    print(f"  舞鶴市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(sorted(set(miss)))}）、地区の候補が2つ以上 {multi}")
    print(f"  舞鶴市：e-Stat の町丁に出てこない自治会 {len(cal['areas']) - len(used)}（{'・'.join(a['n'] for i, a in enumerate(cal['areas']) if i not in used)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    """「三条上・下」「敷島・東敷島」は、分けた名前でも探せるように"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        ns = split_names(a["n"])
        if len(ns) > 1:
            for n in ns:
                out.setdefault(n, set()).add(i)
    return {k: sorted(v) for k, v in out.items()}
