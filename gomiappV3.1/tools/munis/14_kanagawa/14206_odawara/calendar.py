"""神奈川県 小田原市（14206）：地区ごとの「ごみと資源の収集日カレンダー」（PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

小田原市の収集日は、26の地区（連合自治会の地区）ごとに決まる。
  ・日付：市のページ「令和○年度ごみと資源の収集日カレンダー」の地区ごとの PDF（`カレンダー_<地区>.pdf`、2ページで12か月）。
    PDF は文字で読める。日付の数字と、そのマスの中の丸数字（①燃せるごみ ②紙・布類 ③ペットボトル ④トレー類 ⑤かん類 ⑥びん類 ⑦燃せないごみ ⑧スプレー缶など）の位置から、日ごとの区分を読む。
    「24/31」のように2つの日付が1つのマスのときは、両方の日にする。
  ・見くらべ：市のページ「ごみ収集日（曜日別）」の地区ごとのページ（`曜日_<地区>.html`。「毎月2回目と4回目の火曜日」など）の決まりと、
    PDF の日付を全日くらべる。12/29〜1/31 のほか（年末年始と、1月の「○回目」の数え方がずれるところ）で1日でもちがえば止める。
  ・地区の範囲：曜日別のページの地区名の下の（ ）の中の自治会の名前を、くわしい範囲（d）にする。
  ・年末年始：PDF のとおり（令和8年度は 12/30〜1/3 が休み）。

フォルダ（元データ/14_神奈川県/14206_小田原市/<年度>年度/）に置くもの:
  カレンダー一覧.html（https://www.city.odawara.kanagawa.jp/field/envi/refuse/gomi_c/p41006.html。年度でページがかわる）
  カレンダー_<地区>.pdf（26）・曜日別.html・曜日_<地区>.html（26）・分別地区一覧表_住所.html（geo.py で使う）
"""
import datetime as dt
import html as H
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.odawara.kanagawa.jp"
CAL_LIST = {2026: SITE + "/field/envi/refuse/gomi_c/p41006.html"}
WEEK = SITE + "/field/envi/refuse/gomi_w/"
ADDR = SITE + "/field/envi/refuse/gomi_c/b-jyusyo.html"
DISTRICTS = ["緑地区", "新玉地区", "万年地区", "幸地区", "十字地区", "足柄地区", "芦子地区", "二川地区", "東富水地区", "富水地区",
             "久野地区", "大窪地区", "早川地区", "山王・網一色地区", "下府中地区", "富士見地区", "桜井地区", "豊川地区", "上府中地区",
             "下曽我地区", "国府津地区", "酒匂・小八幡地区", "片浦地区", "曽我地区", "前羽地区", "下中（橘北）地区"]
NEED = (["カレンダー一覧.html", "曜日別.html", "分別地区一覧表_住所.html"] + [f"カレンダー_{d}.pdf" for d in DISTRICTS]
        + [f"曜日_{d.replace('（', '(').replace('）', ')')}.html" for d in DISTRICTS])
CIR = "①②③④⑤⑥⑦⑧"
CATS = ["もえる", "紙布", "ペット", "プラ", "かん", "びん", "もえない", "スプレー"]
# 曜日別のページの見出し → 区分
PAGE_KEY = [("燃せるごみ", "もえる"), ("紙・布類", "紙布"), ("ペットボトル", "ペット"), ("トレー・プラスチック容器", "プラ"),
            ("かん類", "かん"), ("びん類", "びん"), ("燃せないごみ", "もえない"), ("廃食用油", "スプレー")]
WD = "月火水木金土日"
YOMI = {"新玉地区": "あらたまちく", "十字地区": "じゅうじちく", "芦子地区": "あしこちく", "二川地区": "ふたがわちく", "富水地区": "とみずちく",
        "東富水地区": "ひがしとみずちく", "久野地区": "くのちく", "大窪地区": "おおくぼちく", "山王・網一色地区": "さんのうあみいっしきちく",
        "下府中地区": "しもふなかちく", "上府中地区": "かみふなかちく", "下曽我地区": "しもそがちく", "曽我地区": "そがちく",
        "国府津地区": "こうづちく", "酒匂・小八幡地区": "さかわこやわたちく", "片浦地区": "かたうらちく", "前羽地区": "まえばちく",
        "下中（橘北）地区": "しもなかたちばなきたちく", "豊川地区": "とよかわちく", "桜井地区": "さくらいちく", "足柄地区": "あしがらちく",
        "早川地区": "はやかわちく", "万年地区": "まんねんちく", "幸地区": "さいわいちく", "緑地区": "みどりちく", "富士見地区": "ふじみちく"}


def read_text(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8", "cp932"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path} が読めません")


def plain(t):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t)))


def parse_pdf(path, year):
    """カレンダーの PDF → {日付: {区分の番号 1〜8}}"""
    doc = pymupdf.open(path)
    out = {}
    months = []
    for page in doc:
        ws = page.get_text("words")
        heads = [w for w in ws if w[4] == "日" and w[3] - w[1] > 15]
        boxes = []
        for h in heads:
            sat = [w for w in ws if w[4] == "土" and abs(w[1] - h[1]) < 2 and 0 < w[0] - h[0] < 400][0]
            mh = [w for w in ws if re.fullmatch(r"(\d+)\s*月", w[4]) and h[1] - 40 < w[1] < h[1] and h[0] < w[0] < sat[2]]
            boxes.append((h, sat, int(re.match(r"\d+", mh[0][4])[0])))
        for h, sat, m in boxes:
            months.append(m)
            nxt = min([b[0][1] for b in boxes if b[0][1] > h[1] + 5 and abs(b[0][0] - h[0]) < 20] + [page.rect.height])
            inbox = [w for w in ws if h[0] - 15 <= w[0] < sat[2] + 40 and h[1] + 10 <= w[1] < nxt - 30]
            days = [w for w in inbox if re.fullmatch(r"\d+(/\d+)?", w[4]) and w[3] - w[1] > 15]
            y = year if m >= 4 else year + 1
            for w in inbox:
                cs = [c for c in w[4] if c in CIR]
                if not cs:
                    continue
                cand = [d for d in days if d[0] - 10 <= w[0] and d[1] - 4 <= w[1]]
                if not cand:
                    raise ValueError(f"{Path(path).name} {m}月：丸数字 {w[4]} の日付が分かりません")
                d = max(cand, key=lambda q: (round(q[1] / 5), q[0]))
                for ds in d[4].split("/"):
                    out.setdefault(dt.date(y, m, int(ds)).isoformat(), set()).update(CIR.index(c) + 1 for c in cs)
    if sorted(months) != list(range(1, 13)):
        raise ValueError(f"{Path(path).name}：月が12そろっていません（{months}）")
    return out


def page_rules(path):
    """曜日別の地区のページ → (自治会の文, {区分: (曜日の番号のリスト, 何回目 / None, 文)})"""
    s = plain(read_text(path))
    m = re.search(r"ごみと資源の収集日 ?[(（](.+?)[)）] ?燃せるごみ", s)
    towns = m[1].strip() if m else ""
    rules = {}
    for key, cat in PAGE_KEY:
        m = re.search(re.escape(key) + r" ((毎週|毎月)([^ ]*?)の?週?([月火水木金土日])曜日(?:と([月火水木金土日])曜日)?(?:の週[2２]回)?)", s)
        if not m:
            raise ValueError(f"{Path(path).name}：「{key}」の収集日が読めません")
        nth = [int(x) for x in re.findall(r"(\d)回目", m[3])] or None
        rules[cat] = ([WD.index(m[4])] + ([WD.index(m[5])] if m[5] else []), nth, m[1].replace("２", "2"))
    return towns, rules


def download(year, dest, web, plan):
    url = CAL_LIST.get(year)
    if not url:
        plan.problem(f"{year}年度のカレンダーのページが calendar.py の CAL_LIST にありません（市の「ごみカレンダー」のページから探して足す）")
        return
    raw = web.get(url)
    plan.add(url, dest / "カレンダー一覧.html", raw)
    page = raw.decode("utf-8", "replace")
    found = dict((n, u) for u, n in re.findall(r'href="(/global-image/units/[^"]+\.pdf)".*?【([^】]+)】', page, re.S))
    for d in DISTRICTS:
        if d not in found:
            plan.problem(f"{url} に「{d}」のカレンダーがありません")
            continue
        plan.add(SITE + found[d], dest / f"カレンダー_{d}.pdf")
    raw = web.get(WEEK)
    plan.add(WEEK, dest / "曜日別.html", raw)
    for u, n in re.findall(r'href="(/field/envi/refuse/gomi_w/[^"]+\.html)"[^>]*>【([^】]+)】', raw.decode("utf-8", "replace")):
        plan.add(SITE + u, dest / f"曜日_{n}.html")
    plan.add(ADDR, dest / "分別地区一覧表_住所.html")


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas, offs = {}, [], set()
    lo, hi = dt.date(year, 12, 29), dt.date(year + 1, 1, 31)
    for d in DISTRICTS:
        got = parse_pdf(folder / f"カレンダー_{d}.pdf", year)
        towns, rules = page_rules(folder / f"曜日_{d.replace('（', '(').replace('）', ')')}.html")
        day, bad = dt.date(year, 4, 1), []
        while day <= dt.date(year + 1, 3, 31):
            exp = {CATS.index(c) + 1 for c, (w, nth, _) in rules.items()
                   if day.weekday() in w and (nth is None or (day.day - 1) // 7 + 1 in nth)}
            have = got.get(day.isoformat(), set())
            if exp != have:
                if not lo <= day <= hi:
                    bad.append(f"{day}：{sorted(exp)}→{sorted(have)}")
            day += dt.timedelta(days=1)
        if bad:
            raise ValueError(f"{d}：カレンダーの PDF と曜日別のページの決まりがちがいます（{'、'.join(bad[:5])}）")
        days = {k: [CATS[i - 1] for i in sorted(v)] for k, v in sorted(got.items())}
        offs |= set(days)
        schedules[d] = {"rules": {c: rules[c][2] for c in CATS}, "days": days, "moved": {}}
        areas.append({"n": d, "s": d, "y": YOMI.get(d) or kana.yomi(d), "d": f"自治会：{towns}" if towns else ""})
    # 年末年始：12/29〜1/7 のうち、どの地区にも収集のない平日の続き（PDF のとおり）
    off, day = [], dt.date(year, 12, 29)
    while day <= dt.date(year + 1, 1, 7):
        if day.weekday() < 6 and day.isoformat() not in offs:
            off.append(day.isoformat())
        day += dt.timedelta(days=1)
    if not off:
        raise ValueError("年末年始の休みが PDF から読めません")
    span = [off[0], off[-1]]
    print(f"小田原市：地区 {len(areas)}・年末年始の休み {span[0]}〜{span[1]}")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": span, "tentative": False}}
