"""山口県 山陽小野田市（35216）：町丁 → 収集日の地区（区）の候補と、地区の検索用の呼び名。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 地区の検索に足す呼び名（呼び名 → 地区の番号）
地図（KML）は 元データ/35_山口県/35216_山陽小野田市/地図/r2ka35216.kml

対応のさせ方：
  市の「ごみ収集カレンダー（後期）」のページには、区（小野田1〜8区・山陽1〜8区）の見出しの下に、その区の名前の一覧（番地なし。342）がある
  （例：小野田1区＝本山町・大須恵・浜河内…。「西の浜第一」「労災病院」のような自治会・施設の名前も多い）。
  e-Stat の町丁（「大字」と「○丁目」をのぞいた名前）が、一覧の名前と同じもの（「南竜王町」＝南竜王 のように「町」のちがいも同じとみる）か、
  一覧にその名前に「第一」〜「第五」・東西南北上中下を付けた名前がある（セメント町 → セメント町第一〜第三、千崎 → 千崎東・西）ときだけ、
  その名前の区を候補にする（2つ以上の区にあれば、みな候補にして使う人がえらぶ）。決まり A1 により、ほかの町（大字小野田・大字東高泊など、
  一覧の名前と合わないもの）は候補を出さない（今いる場所では市だけが決まり、区は使う人がえらぶ）。
  地区の検索では、一覧の名前とそのよみ（市の英語版カレンダーのページ）で区が出る（search_words）。
"""
import html
import re
import unicodedata

import munis as M


SUFFIX = r"(第[一二三四五]|[東西南北上中下])"


def names_of(cal):
    """区のページの名前の一覧（calendar.js の地区の説明「自治会：…」）→ {名前: {地区の番号}}"""
    out = {}
    for i, a in enumerate(cal["areas"]):
        d = a.get("d", "")
        if d.startswith("自治会："):
            for n in d[4:].split("・"):
                out.setdefault(unicodedata.normalize("NFKC", n.strip()), set()).add(i)
    return out


def candidates(name, names):
    n = unicodedata.normalize("NFKC", name.replace("大字", ""))
    base = re.sub(r"[一二三四五六七八九]丁目$", "", n)
    out = set()
    for k, idx in names.items():
        if k in (n, base) or k + "町" == base or re.fullmatch(re.escape(base) + SUFFIX, k):
            out |= idx
    return sorted(out)


def town_info(towns, cal):
    names = names_of(cal)
    out = []
    for t in towns:
        c = candidates(t["name"], names)
        out.append({"r": cal["areas"][c[0]]["r"] if c and len({cal["areas"][i]["r"] for i in c}) == 1 else "", "c": c})
    return out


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
