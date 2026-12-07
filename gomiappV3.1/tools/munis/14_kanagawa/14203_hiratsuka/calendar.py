"""神奈川県 平塚市（14203）：市の「ごみ収集日カレンダー」（地区ごとの13枚のPDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

平塚市の収集日は、カレンダー番号（①〜⑬）ごとに決まっている。1枚のカレンダーの1ページ目に、
  ・番号と地区の名前（「① 崇善南、中央地区」）と、そのカレンダーを使う町名（「見附町、錦町、…」。「（可燃ごみは戸別収集）」の注がつくことがある）
  ・可燃ごみ：毎週（月・木か火・金）と、年末の最後の日・年始の最初の日
  ・ペットボトル・プラクル（容器包装プラスチック）：毎週（同じ曜日）と、年末の最後の日・年始の最初の日
  ・不燃ごみ・資源再生物：第1・第3か第2・第4の曜日で、4〜3月の月ごとの日付の表（「なし」もある）
  がある。祝日も収集する（土・日はない）。
  毎週の区分は、年末の最後の日と年始の最初の日のあいだを休みにする。不燃ごみ・資源再生物は表の日付をそのまま使う
  （表の日付が曜日と「第○」に合うかを確かめる）。
  地区：1つの町名を1つの地区にする（市の「カレンダー番号早見表」と同じ。日程の名前＝カレンダーの番号と地区名）。

フォルダ（元データ/14_神奈川県/14203_平塚市/<年度>年度/）に置くもの:
  カレンダー.html … https://www.city.hiratsuka.kanagawa.jp/kankyo/page-c_01280.html
  カレンダー01.pdf〜カレンダー13.pdf … 上のページの「（1）【崇善南、中央地区】令和○年度ごみ収集日カレンダー」…（日本語版）。番号は①〜⑬
  年末年始.pdf … 上のページの「令和○年度年末・年始のごみの収集と持ち込みについて」（見くらべ用）
  カレンダー番号早見表.pdf … 上のページの「カレンダー番号早見表」（町名 → 番号。見くらべ用）
"""
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.hiratsuka.kanagawa.jp"
CAL_PAGE = SITE + "/kankyo/page-c_01280.html"
NEED = ["カレンダー.html"] + [f"カレンダー{i:02d}.pdf" for i in range(1, 14)]
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬"
CATS = ["可燃", "ペット", "プラ", "不燃", "資源"]
TABLE = {"不燃ごみ": "不燃", "資源再生物": "資源"}
WD = "月火水木金土日"
ZEN = "０１２３４５６７８９"


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def wareki(year):
    return f"令和{year - 2018}年度"


def read_pdf(path, year):
    """カレンダーのPDF（1ページ目）→ (番号, 地区名, [(町名, 注)], {区分: 決まりの文}, {区分: [日付]})"""
    t = nfkc(pymupdf.open(path)[0].get_text())
    t = re.sub(r"\s+", " ", t)
    name = Path(path).name
    m = re.search(r"ごみ収集日カレンダー (\d+) (\S+地区) \(令和(\d+)年度は令和\d+年4月1日から令和\d+年3月31日まで\) (.+?) 可燃ごみ ", t)
    # NFKC で ① などは 1 になるので、元の文字でも番号を確かめる
    raw = re.sub(r"\s+", " ", pymupdf.open(path)[0].get_text())
    num = [i + 1 for i, c in enumerate(CIRCLED) if c in raw[:120]]
    if not m or len(num) != 1:
        raise ValueError(f"{name}：カレンダーの番号・地区名・町名が読めません")
    if int(m[3]) != year - 2018:
        raise ValueError(f"{name}：令和{m[3]}年度のカレンダーです（令和{year - 2018}年度のはず）")
    district = m[2]
    towns = []
    for x in re.split(r"、(?![^()]*\))", m[4].replace(" ", "")):
        n = re.match(r"([^()]+)(?:\((.*)\))?$", x)
        towns.append((n[1], n[2] or ""))
    rules, days = {}, {c: [] for c in CATS}
    # 毎週の区分（可燃ごみ、ペットボトル・プラクル）
    weekly = list(re.finditer(r"毎週 ([月火水木金・ ]+?) 曜日 年末 (\d+)月 ?(\d+)日\(.\)までの収集です 年始 (\d+)月 ?(\d+)日\(.\)からの収集です", t))
    if len(weekly) != 2 or not (t.find("可燃ごみ") < weekly[0].start() < t.find("ペットボトル") < weekly[1].start()):
        raise ValueError(f"{name}：可燃ごみ・ペットボトル・プラクルの曜日が読めません")
    for w, cats in zip(weekly, (["可燃"], ["ペット", "プラ"])):
        wds = [WD.index(k) for k in w[1].replace(" ", "").split("・")]
        last = dt.date(year, int(w[2]), int(w[3]))
        first = dt.date(year + 1, int(w[4]), int(w[5]))
        if last.weekday() not in wds or first.weekday() not in wds or not (last.month == 12 and first.month == 1):
            raise ValueError(f"{name}：年末年始の日が曜日と合いません（{last}・{first}）")
        d = dt.date(year, 4, 1)
        while d <= dt.date(year + 1, 3, 31):
            if d.weekday() in wds and not (last < d < first):
                for c in cats:
                    days[c].append(d.isoformat())
            d += dt.timedelta(days=1)
        for c in cats:
            rules[c] = f"毎週{'・'.join(WD[k] for k in wds)}曜日"
    # 不燃ごみ・資源再生物（月ごとの日付の表）
    months = list(range(4, 13)) + [1, 2, 3]
    for m2 in re.finditer(r"(不燃ごみ|資源再生物) 第(\d)・第(\d)(.)曜日 毎月29・30・31 日の収集はありません 4月 5月 6月 7月 8月 9月 10月 11月 12月 1月 2月 3月 ((?:(?:\d+|なし) ?){24})", t):
        c = TABLE[m2[1]]
        nth, wd = (int(m2[2]), int(m2[3])), WD.index(m2[4])
        toks = m2[5].split()
        if len(toks) != 24:
            raise ValueError(f"{name}：{m2[1]}の日付の表が読めません（{toks}）")
        for row in (toks[:12], toks[12:]):
            for mo, v in zip(months, row):
                if v == "なし":
                    continue
                d = dt.date(year if mo >= 4 else year + 1, mo, int(v))
                if d.weekday() != wd or (d.day - 1) // 7 + 1 not in nth:
                    raise ValueError(f"{name}：{m2[1]}の {d} が「第{nth[0]}・第{nth[1]}{WD[wd]}曜日」に合いません")
                days[c].append(d.isoformat())
        rules[c] = f"毎月第{nth[0]}・{nth[1]}{WD[wd]}曜日"
    if set(rules) != set(CATS):
        raise ValueError(f"{name}：区分がそろいません（{sorted(rules)}）")
    return num[0], district, towns, rules, days


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14203" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[nfkc(t).replace("ヶ", "ケ")] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(CAL_PAGE))
    plan.add(CAL_PAGE, dest / "カレンダー.html", page.encode("utf-8"))
    ls = web.links(page, CAL_PAGE)
    for i in range(1, 14):
        hits = [u for u, label in ls if u.endswith(".pdf") and "語" not in label
                and re.match(rf"\({i}\)【", nfkc(label)) and wareki(year) in nfkc(label)]
        if not hits:
            plan.problem(f"{CAL_PAGE} に ({i}) の{wareki(year)}のカレンダー（日本語版）が見つかりません")
            continue
        plan.add(hits[0], dest / f"カレンダー{i:02d}.pdf")
    for u, label in ls:
        if u.endswith(".pdf") and "年末" in label and wareki(year) in nfkc(label):
            plan.add(u, dest / "年末年始.pdf")
        elif u.endswith(".pdf") and "早見表" in label:
            plan.add(u, dest / "カレンダー番号早見表.pdf")


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas, names, problems = {}, [], set(), []
    zy = zip_yomi()
    for i in range(1, 14):
        num, district, towns, rules, days = read_pdf(folder / f"カレンダー{i:02d}.pdf", year)
        if num != i:
            raise ValueError(f"カレンダー{i:02d}.pdf は {CIRCLED[num - 1]} のカレンダーです")
        s = f"{CIRCLED[i - 1]}{district}"
        bydate = {}
        for c in CATS:
            for d in days[c]:
                bydate.setdefault(d, []).append(c)
        schedules[s] = {"rules": {c: rules[c] for c in CATS},
                        "days": {k: [c for c in CATS if c in v] for k, v in sorted(bydate.items())}, "moved": {}}
        for t, note in towns:
            if t in names:
                problems.append(f"同じ町名が2回：{t}")
            names.add(t)
            a = {"n": t, "s": s, "y": zy.get(nfkc(t).replace("ヶ", "ケ")) or kana.yomi(t)}
            if note:
                a["d"] = note
            areas.append(a)
    # カレンダー番号早見表（町名 → 番号）と見くらべる（あれば）
    hy = folder / "カレンダー番号早見表.pdf"
    if hy.exists():
        raw = pymupdf.open(hy)[0].get_text().split("\n")
        table = {}
        for a, b in zip(raw, raw[1:]):
            if b.strip() in CIRCLED and len(a.strip()) >= 2 and "収集" not in a:
                table[re.sub(r"（.*?）", "", a.strip()[1:])] = CIRCLED.index(b.strip()) + 1
        mine = {a["n"]: CIRCLED.index(a["s"][0]) + 1 for a in areas}
        for t in sorted(set(table) | set(mine)):
            if table.get(t) != mine.get(t):
                print(f"  早見表とちがう：{t} 早見表 {table.get(t)}・カレンダー {mine.get(t)}")
    print(f"平塚市：地区 {len(areas)}（町名）・日程 {len(schedules)}")
    if problems:
        raise ValueError("、".join(problems))
    empty = lambda d: all(not schedules[n]["days"].get(d.isoformat()) for n in schedules)
    a = b = dt.date(year + 1, 1, 1)
    while empty(a - dt.timedelta(days=1)):
        a -= dt.timedelta(days=1)
    while empty(b + dt.timedelta(days=1)):
        b += dt.timedelta(days=1)
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [a.isoformat(), b.isoformat()], "tentative": False}}
