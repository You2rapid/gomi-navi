"""山口県 山陽小野田市（35216）：町丁 → 収集日の地区（区）の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35216_山陽小野田市/地図/r2ka35216.kml

対応のさせ方：
  市の収集日の区（小野田1〜8区・山陽1〜8区）は、自治会の名前で分けてあり、町名（住所）との対応の資料が見つからない（2026-12-03）。
  e-Stat の町丁は「大字小野田」が60以上に分かれているなど、自治会の名前と合わない。
  決まり A1（近くの町から「たぶん」で決めない）により、町丁 → 区の候補は出さない（今いる場所では市だけが決まり、区は使う人がえらぶ）。
  そのかわり、地区の検索で、自治会の名前とそのよみ（市の英語版カレンダーのページにある）で区が出るようにする。
"""
import html
import re
import unicodedata

import munis as M


def town_info(towns, cal):
    return [{"r": "", "c": []} for _ in towns]


def extra(cal):
    return {}


def yomi_table():
    """市の英語版カレンダーのページ（自治会の名前・よみ・ローマ字が1行ずつ）→ {名前: よみ}"""
    m = M.munis(["35216"])[0]
    ys = sorted(p for p in m.src_dir.glob("*年度") if (p / "英語版カレンダー.html").exists())
    if not ys:
        return {}
    page = (ys[-1] / "英語版カレンダー.html").read_text(encoding="utf-8")
    page = re.sub(r"<(script|style).*?</\1>", "", page, flags=re.S)
    lines = [re.sub(r"[\s　​]+", "", html.unescape(x)) for x in re.split(r"<[^>]+>", page)]
    lines = [x for x in lines if x]
    out = {}
    for a, b in zip(lines, lines[1:]):
        if re.fullmatch(r"[ぁ-ゖー]+", b) and not re.fullmatch(r"[ぁ-ゖー]+", a):
            out[unicodedata.normalize("NFKC", a)] = b
    return out


def search_words(cal):
    yomi = yomi_table()
    out = {}
    for i, a in enumerate(cal["areas"]):
        d = a.get("d", "")
        if not d.startswith("自治会："):
            continue
        for n in d[4:].split("・"):
            out.setdefault(n, []).append(i)
            y = yomi.get(unicodedata.normalize("NFKC", n))
            if y:
                out.setdefault(y, []).append(i)
    return out
