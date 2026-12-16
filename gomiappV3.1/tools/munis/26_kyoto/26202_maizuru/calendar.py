"""京都府 舞鶴市（26202）：「舞鶴市ごみ分別ルールブック」の不燃ごみ収集日程表とごみ収集カレンダーから収集日を作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

舞鶴市は、不燃ごみ（7種9分別）の収集日を、自治会（381）ごとに「第3(水)」のように決めている。
  ・不燃 全品目の日（月1回）：ペットボトル・プラスチック容器包装類・埋立ごみ・有害ごみ・食用びん類・飲料用空缶類・金属類（と紙類）
  ・ペット・プラのみの日（月1回。自治会によってはない＝表の斜線）：ペットボトル・プラスチック容器包装類
「第n(曜)」の日付は、ルールブックの「ごみ収集カレンダー」（23・24ページ）の「n・曜」の日。ふつうはその月の n 回目の曜日で、
第5の曜日には収集がない。祝日も収集する。休みで振り替える日だけ、カレンダーに「○月○日の振替」と書いてある（下の MOVE）。

**可燃ごみ（週2回）の収集日は、市が公表していない**（ルールブック 1・20ページ「可燃ごみの収集日程は記載しておりませんので、
生活環境課までお問い合わせください」）。カレンダーには入れず、区分の説明に「収集日は生活環境課へ」と書く（手順書の決まり B3）。

不燃ごみ収集日程表（20〜22ページ）は画像だけの PDF なので、目で書き写した（jichikai_p20.tsv・jichikai_p21.tsv・jichikai_p22.tsv）。
ルールブックは「今後は分別ルールの変更等があった際に発行」とあるので、毎年出るとは限らない。新しい年度のカレンダー・日程表が出たら、
書き写しを見直し、MOVE にその年度の振替を足す（MOVE にない年度は止まる）。

フォルダ（元データ/26_京都府/26202_舞鶴市/<年度>年度/）に置くもの:
  ごみ分別ルールブック.html … 「令和○年度版舞鶴市ごみ分別ルールブック」のページ
  不燃ごみ収集日程表.pdf    … ルールブックの「20・21・22ページ ごみ収集カレンダーの見方/不燃ごみ収集日程表」
  ごみ収集カレンダー.pdf    … ルールブックの「23・24ページ ごみ収集カレンダー」
"""
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import kana  # noqa: E402
SITE = "https://www.city.maizuru.kyoto.jp"
TOP = SITE + "/"
NEED = ["ごみ分別ルールブック.html", "不燃ごみ収集日程表.pdf", "ごみ収集カレンダー.pdf"]
TSV = ["jichikai_p20.tsv", "jichikai_p21.tsv", "jichikai_p22.tsv"]
WD = "月火水木金土日"      # Python の weekday() の順

# 「n・曜」の日のうち、カレンダーで振り替えてある日（{年度: {"もとの日": "振り替えた日"}}）。
# 2026年度：ルールブック 23・24ページ「ごみ収集カレンダー（2026年4月〜2027年3月）」で
#   8/14（金）不燃ごみ× → 8/8（土）「2・金 不燃ごみ○ 8月14日の振替」
#   1/1（金）不燃ごみ× → 12/26（土）「1・金 不燃ごみ○ 1月1日の振替」
#   1/28（木）不燃ごみ× → 1/23（土）「4・木 不燃ごみ○ 1月28日の振替」
# ほかの祝日（5/4〜5/6・7/20・8/11・9/21〜9/23・10/12・11/3・11/23・1/11・2/11・2/23・3/22）は「不燃ごみ○」で、ふだんどおり。
MOVE = {
    2026: {"2026-08-14": "2026-08-08", "2027-01-01": "2026-12-26", "2027-01-28": "2027-01-23"},
}


def clean(t):
    return re.sub(r"[\s　]+", "", unicodedata.normalize("NFKC", t))


def read_table():
    """書き写した不燃ごみ収集日程表 → [(自治会名, 全品目 "3水", ペット・プラのみ "1水" か None)]"""
    rows = []
    for f in TSV:
        for line in (HERE / f).read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            n, a, b = line.split("\t")
            for x in (a,) + ((b,) if b != "-" else ()):
                if not re.fullmatch(r"[1-4][月火水木金]", x):
                    raise ValueError(f"{f}：{n} の「{x}」が「3水」の形ではありません")
            if b != "-" and (a[1] != b[1] or abs(int(a[0]) - int(b[0])) != 2):
                raise ValueError(f"{f}：{n} の全品目 {a} とペット・プラ {b} の曜日・週がいつもの形（同じ曜日で2週ずれ）とちがいます")
            rows.append((n, a, None if b == "-" else b))
    names = [r[0] for r in rows]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        raise ValueError(f"同じ自治会名が2つあります：{dup}")
    return rows


def label_days(year):
    """{"3水": [日付, …]}：その年度の「n・曜」の日（振替を入れたもの）"""
    if year not in MOVE:
        raise ValueError(f"{year}年度の振替（MOVE）がありません。ルールブックのごみ収集カレンダーを見て、振り替えた日を足す")
    mv = MOVE[year]
    out = {}
    d = dt.date(year, 4, 1)
    while d <= dt.date(year + 1, 3, 31):
        if d.weekday() < 5:
            n = (d.day - 1) // 7 + 1
            if n <= 4:
                k = d.isoformat()
                out.setdefault(f"{n}{WD[d.weekday()]}", []).append(mv.get(k, k))
        d += dt.timedelta(days=1)
    return {k: sorted(v) for k, v in out.items()}


def rule(lab):
    return f"第{lab[0]}{lab[1]}曜日"


# ---------- ダウンロード ----------
def download(year, dest, web, plan):
    dest = Path(dest)
    reiwa = year - 2018
    top = web.text(web.get(TOP))
    page = next((u for u, l in web.links(top, TOP) if f"令和{reiwa}年度版" in clean(l) and "ルールブック" in clean(l)), None)
    if not page:
        plan.problem(f"市のトップページに「令和{reiwa}年度版舞鶴市ごみ分別ルールブック」がありません（ルールブックは分別ルールが変わったときだけ出る。"
                     f"新しい年度のごみ収集カレンダーを市のサイトで探して、手で保存する）")
        return
    raw = web.get(page)
    plan.add(page, dest / "ごみ分別ルールブック.html", raw)
    for u, l in web.links(web.text(raw), page):
        lab = clean(l)
        if u.endswith(".pdf") and "不燃ごみ収集日程表" in lab:
            plan.add(u, dest / "不燃ごみ収集日程表.pdf")
        elif u.endswith(".pdf") and "ごみ収集カレンダー" in lab and "見方" not in lab:
            plan.add(u, dest / "ごみ収集カレンダー.pdf")


# ---------- 収集日を作る ----------
def make_calendar(folder, year):
    rows = read_table()
    days_of = label_days(year)
    schedules, areas = {}, []
    for n, a, b in rows:
        sid = f"{a}・{b}" if b else a
        if sid not in schedules:
            days, moved = {}, {}
            for k in days_of[a]:
                days[k] = ["不燃", "ペプラ"]
            if b:
                for k in days_of[b]:
                    days.setdefault(k, ["ペプラ"])
            for k, cs in days.items():          # 振り替えた日（アプリのカレンダーに「振替」と出る）
                if k in MOVE[year].values():
                    moved[k] = list(cs)
            rules = {"不燃": rule(a), "ペプラ": f"第{'・第'.join(sorted([a[0], b[0]]))}{a[1]}曜日" if b else rule(a)}
            schedules[sid] = {"rules": rules, "days": dict(sorted(days.items())), "moved": moved}
        d = f"不燃ごみ（全品目）{rule(a)}" + (f"・ペット・プラのみ {rule(b)}" if b else "（ペット・プラのみの日なし）")
        areas.append({"n": n, "s": sid, "y": kana.yomi(n), "d": d})
    print(f"舞鶴市：自治会 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}
