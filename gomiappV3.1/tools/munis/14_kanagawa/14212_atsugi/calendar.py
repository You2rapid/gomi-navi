"""神奈川県 厚木市（14212）：市のページ「お住まいの収集日程一覧」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

厚木市の収集日は、8つの収集区域ごとに**曜日**で決まる（どの区分も毎週。祝日も収集。土・日と年末年始は休み）。
  もえるごみ 週2回・紙類・布類とプラスチック製容器包装 週1回（同じ日）・缶類・びん類・ペットボトル・廃食用油ともえないごみ 週1回（同じ日）。
  ・区域の町名：ページの見出し（「厚木北地区・厚木南地区」など）の下の文（文字）を読む。「温水の一部（ひばり自治会）」などはそのまま1つの地区にする。
  ・曜日：ページの「全地区の収集日程」の画像（`syusyu_calender260731.jpg`。ガイドブックの1〜2ページと同じ）を見て書き写した（TABLE）。
    区域ごとの画像（`aikawa_calender260731.jpg` など）とも見くらべた。
  ・製品プラスチック：一部の地域だけ（ガイドブック 18ページ）。森の里は毎週火曜日、相川地区は第3火曜日、
    幸町・泉町・旭町・南町・温水の一部（ひばり自治会）・船子の一部（ひばり自治会）・岡田の一部（厚木岡田団地自治会）・恩名の一部（ゴールドリーフ）は第3水曜日、
    睦合南地区・睦合西地区は毎週木曜日（SEIHIN）。
  ・せん定枝の集積所収集：一部の地域だけ（ガイドブック 11ページ。SENTEI）。「上依知の一部地域」（第1・第3月曜日）はどこか分からないので入れず、注意に書く。
    「古松台」は市のページの町名にない（自治会などの名前）ので入れない。
  ・年末年始：市の「令和○年度の年末年始のごみ収集日程」（毎年12月ごろ）。まだ出ていない年度は YEAR_END の「未定」（tentative）。

フォルダ（元データ/14_神奈川県/14212_厚木市/<年度>年度/）に置くもの:
  収集日程一覧.html … https://www.city.atsugi.kanagawa.jp/kurashi_tetsuzuki/gomi/3/4/54119.html （Shift_JIS）
  （参考）syusyu_calender260731.jpg と区域ごとの画像 … 上のページの画像
"""
import datetime as dt
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.atsugi.kanagawa.jp"
PAGE = SITE + "/kurashi_tetsuzuki/gomi/3/4/54119.html"
NEED = ["収集日程一覧.html"]
WD = "月火水木金土日"
CATS = ["もえる", "紙布", "プラ", "缶びん", "もえない", "製品プラ", "せん定"]

# 全地区の収集日程（画像を書き写した）：見出し → {区分: 曜日}
TABLE = {
    "厚木北地区・厚木南地区": {"もえる": "月木", "紙布": "火", "プラ": "火", "缶びん": "金", "もえない": "金"},
    "南毛利地区・玉川地区・森の里地区": {"もえる": "月木", "缶びん": "火", "もえない": "火", "紙布": "水", "プラ": "水"},
    "南毛利南地区・緑ケ丘地区": {"もえる": "月木", "缶びん": "水", "もえない": "水", "紙布": "金", "プラ": "金"},
    "相川地区": {"もえる": "月木", "紙布": "水", "プラ": "水", "缶びん": "金", "もえない": "金"},
    "依知北地区": {"もえる": "火金", "紙布": "水", "プラ": "水", "缶びん": "木", "もえない": "木"},
    "依知南地区・荻野地区": {"もえる": "火金", "缶びん": "月", "もえない": "月", "紙布": "水", "プラ": "水"},
    "睦合北地区・小鮎地区": {"もえる": "火金", "紙布": "月", "プラ": "月", "缶びん": "木", "もえない": "木"},
    "睦合南地区・睦合西地区": {"もえる": "火金", "缶びん": "水", "もえない": "水", "紙布": "木", "プラ": "木"},
}
# 製品プラスチック（ガイドブック 18ページ）：町名か見出し → (曜日, 何番目の週 / None＝毎週)
SEIHIN = {"森の里": ("火", None), "相川地区": ("火", [3]),
          "幸町": ("水", [3]), "泉町": ("水", [3]), "旭町": ("水", [3]), "南町": ("水", [3]),
          "温水の一部（ひばり自治会）": ("水", [3]), "船子の一部（ひばり自治会）": ("水", [3]),
          "岡田の一部（厚木岡田団地自治会）": ("水", [3]), "恩名の一部（ゴールドリーフ）": ("水", [3]),
          "睦合南地区・睦合西地区": ("木", None)}
# せん定枝の集積所収集（ガイドブック 11ページ）
SENTEI = {"林": ("月", [2, 4]), "王子1丁目": ("月", [2, 4]), "まつかげ台": ("火", None), "宮の里": ("水", None),
          "みはる野": ("木", None), "鳶尾": ("木", None), "毛利台": ("金", None), "森の里": ("金", None)}
NOTE = {"上依知": "上依知の一部の地域では、せん定枝の集積所収集（第1・第3月曜日）があります（市のガイドブック 11ページ）。"}

# 年末年始（市の「令和○年度の年末年始のごみ収集日程」）。tentative＝まだ出ていない（その期間は「未定」）
YEAR_END = {
    2026: {"tentative": True, "off": ("2026-12-31", "2027-01-04"),
           "src": "令和8年度の年末年始の収集日程は、まだ出ていない（2026-12-09）。令和7年度は 12/30 まで収集・1/5 から（12/31〜1/4 が休み）"},
}

# 読みは郵便番号一覧から（zip_yomi）。一覧にない町名だけここに書く（郵便番号一覧は「猿ケ島」）
YOMI = {"猿ヶ島": "さるがしま"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def read_page(path):
    """収集日程一覧.html → [(見出し, [町名])]"""
    raw = Path(path).read_bytes()
    for enc in ("utf-8", "cp932"):
        try:
            t = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    out = []
    for m in re.finditer(r"<h2>(.*?)</h2>.*?<p>(.*?)</p>", t, re.S):
        head = H.unescape(re.sub(r"<[^>]+>", "", m[1])).strip()
        if not head.endswith("地区"):
            continue
        body = H.unescape(re.sub(r"<[^>]+>", "", m[2])).strip()
        out.append((head, [x.strip() for x in body.split("・") if x.strip()]))
    if [h for h, _ in out] != list(TABLE):
        raise ValueError(f"収集日程一覧.html の見出しが TABLE とちがいます：{[h for h, _ in out]}")
    return out


def days_of(year, wd, nth=None):
    d, end, out = dt.date(year, 4, 1), dt.date(year + 1, 3, 31), []
    while d <= end:
        if WD[d.weekday()] in wd and (nth is None or (d.day - 1) // 7 + 1 in nth):
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def say(wd, nth=None):
    w = "・".join(wd)
    return f"毎月第{'・'.join(map(str, nth))}{w}曜日" if nth else f"毎週{w}曜日"


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14212" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


ZIP = None


def yomi(n):
    global ZIP
    if ZIP is None:
        ZIP = zip_yomi()
    base = re.sub(r"（.*?）|の一部|\d.*", "", n)
    y = ZIP.get(base) or YOMI.get(base) or kana.yomi(base)
    m = re.search(r"(\d+)(?:～(\d+))?丁目", n)
    if m:
        y += f"{m[1]}〜{m[2]}ちょうめ" if m[2] else f"{m[1]}ちょうめ"
    return y


def download(year, dest, web, plan):
    raw = web.get(PAGE)
    if "収集日程" not in web.text(raw):
        plan.problem(f"{PAGE} が収集日程一覧のページではありません（ページがかわった？）")
        return
    plan.add(PAGE, dest / "収集日程一覧.html", raw)


def make_calendar(folder, year):
    folder = Path(folder)
    ye = YEAR_END.get(year)
    if ye is None:
        raise ValueError(f"{year}年度の年末年始が calendar.py の YEAR_END にありません（市の「年末年始のごみ収集日程」を見て足す）")
    off = ye["off"]
    groups = read_page(folder / "収集日程一覧.html")
    schedules, areas, names = {}, [], set()
    for head, towns in groups:
        for t in towns:
            extra = {}
            for key in (t, head):
                if key in SEIHIN:
                    extra["製品プラ"] = SEIHIN[key]
            if t in SENTEI:
                extra["せん定"] = SENTEI[t]
            rules = {c: (w, None) for c, w in TABLE[head].items()}
            rules.update(extra)
            sname = head.replace("地区・", "・") + ("" if not extra else "（" + "・".join(f"{'製品プラ' if c == '製品プラ' else 'せん定枝'}{say(*v)}" for c, v in extra.items()) + "）")
            if sname not in schedules:
                days = {}
                for c in CATS:
                    if c in rules:
                        for d in days_of(year, *rules[c]):
                            k = d.isoformat()
                            if not off[0] <= k <= off[1]:
                                days.setdefault(k, []).append(c)
                schedules[sname] = {"rules": {c: say(*rules[c]) for c in CATS if c in rules},
                                    "days": dict(sorted(days.items())), "moved": {}}
            if t in names:
                raise ValueError(f"同じ町名が2回：{t}")
            names.add(t)
            a = {"n": t, "s": sname, "y": yomi(t)}
            base = re.sub(r"（.*?）|の一部", "", t)
            if base in NOTE:
                a["d"] = NOTE[base]
            areas.append(a)
    for k in list(SEIHIN) + list(SENTEI):
        if k not in names and k not in TABLE:
            raise ValueError(f"製品プラ・せん定枝の地域「{k}」が町名にありません")
    print(f"厚木市：地区 {len(areas)}（町名）・日程 {len(schedules)}・年末年始 {'未定' if ye['tentative'] else '発表ずみ'}（{off[0]}〜{off[1]}）")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": list(off), "tentative": ye["tentative"]}}
