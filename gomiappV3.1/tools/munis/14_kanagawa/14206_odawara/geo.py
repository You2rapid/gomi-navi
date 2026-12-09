"""神奈川県 小田原市（14206）：e-Stat の町丁 → アプリの地区（26の地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14206_小田原市/地図/r2ka14206.kml

  ・市の「分別地区一覧表（住所から）」（`分別地区一覧表_住所.html`。大字名・丁目 → 地区名。いくつかの地区に分かれる町は「二川 、 芦子」）を読む。
  ・e-Stat の町丁と、表の大字名（丁目まで）が同じなら、表の地区をすべて候補にする（e-Stat の町丁より細かくは分けない）。
  ・表に丁目のない町（e-Stat の「十字」「南板橋」など）は、表の同じ町名の丁目の地区をみな候補にする。
  ・検索：表の大字名（丁目まで）を、検索用の町名に足す（search_words）。
"""
import html as H
import re
import unicodedata

import munis as M

TOWN_SEARCH = True
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
ALIAS = {"山王網一色": "山王・網一色地区", "酒匂小八幡": "酒匂・小八幡地区", "下中（橘北）": "下中（橘北）地区"}


def loose(s):
    s = unicodedata.normalize("NFKC", s).replace("ヶ", "ケ").replace("ヵ", "カ")
    return re.sub(r"\s+", "", s)


def estat(t):
    t = loose(t)
    m = re.fullmatch(r"(.+?)([一二三四五六七八九十]+)丁目", t)
    if not m:
        return t, None
    k = m[2]
    v = KANJI[k] if len(k) == 1 else (10 + KANJI.get(k[1:], 0) if k.startswith("十") else KANJI[k[0]] * 10 + KANJI.get(k[2:], 0))
    return m[1], v


def table(cal):
    """分別地区一覧表 → {(町名, 丁目 / None): [地区の番号]}"""
    path = M.munis(["14206"])[0].year_dir(cal["year"]) / "分別地区一覧表_住所.html"
    raw = path.read_bytes()
    t = raw.decode("utf-8", "replace")
    names = [a["n"] for a in cal["areas"]]
    idx = {}
    for n in names:
        idx[loose(n.replace("地区", ""))] = names.index(n)
    for k, v in ALIAS.items():
        idx[loose(k)] = names.index(v)
    out = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        for a, b in zip(cells[0::2], cells[1::2]):
            if not a or a == "大字名":
                continue
            ds = [x.strip() for x in re.split(r"[、,]", b) if x.strip()]
            if not ds:
                continue
            m = re.fullmatch(r"(.+?)(\d+)丁目", loose(a))
            key = (m[1], int(m[2])) if m else (loose(a), None)
            out[key] = [idx[loose(d).replace("・", "")] if loose(d).replace("・", "") in idx else idx[loose(d)] for d in ds]
    return out


def town_info(towns, cal):
    tab = table(cal)
    out, miss = [], []
    for t in towns:
        town, ch = estat(t["name"])
        c = tab.get((town, ch))
        if c is None and ch is None:
            c = sorted({i for (tw, k), v in tab.items() if tw == town for i in v})
        if not c:
            miss.append(t["name"])
        out.append({"c": c or []})
    print(f"  小田原市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    out = {}
    for (tw, ch), v in table(cal).items():
        out[tw + (f"{ch}丁目" if ch else "")] = v
    return out
