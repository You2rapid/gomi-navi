"""山口県 阿武町（35502）：「阿武町ごみの出し方ガイドブック」（令和8年度、改訂保存版）の収集スケジュールから収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

町のサイトのつくり（令和8年度）:
  「ゴミの収集について【R8.4.1更新】」 https://www.town.abu.lg.jp/guide/gominosyuusyuunituite/ に
  「ごみの出し方ガイドブック（R8.4.1）」の PDF（11ページ。A3 の見開きを画像にしたもの。文字は取り出せない）がある。
  令和8年度から日ごとのカレンダー（令和6年度まであった「家庭ごみ分別収集用カレンダー」）はなく、ガイドブックの「収集スケジュール」だけ。

ガイドブック1ページ「令和8年度からの町内3地区収集スケジュール」（画像を読んで、下の SCHEDULE に書いた）:
  可燃・不燃・プラマーク・カン・ビン・ペットボトル … 3地区とも毎週 月・水・金（集積場収集。6品目をすべて収集）
  古紙類（拠点収集）… 奈古：毎月 第2火・第4土、福賀・宇田郷：毎月 第2土・第4火
  大型ごみ（申込先収集。事前申込制）… 3地区とも毎月 第4木
  「日曜・年末年始を除き、収集指定日が祝日・振替休日の際も収集します」（1ページ）
  「年末年始の期間やその他収集を休止する期間は、事前に町HPまたは防災無線等でお知らせします」（最後のページ「よくあるご質問」）
  → 祝日も収集。年末年始は町の発表が出たら YEAR_END に書く。なければ 12/31〜1/3 を休み（未定。令和6年度のカレンダーは 12/31〜1/3 が定休日）にする。

ガイドブックは画像なので、中身が変わっていないか MD5 で確かめる（変わったら画像を見て SCHEDULE を直し、GUIDE_MD5 を書きかえる）。

フォルダ（元データ/35_山口県/35502_阿武町/<年度>年度/）に置くもの:
  ごみのページ.html・ガイドブック.pdf
"""
import datetime as dt
import hashlib
from pathlib import Path

PAGE = "https://www.town.abu.lg.jp/guide/gominosyuusyuunituite/"
NEED = ["ごみのページ.html", "ガイドブック.pdf"]
GUIDE_MD5 = {2026: "cc59da2dad719f7447bc125398fbb142"}     # 令和8年度のガイドブック（2026-03-18 作成）
WD = "月火水木金土日"
WEEKLY = ["可燃", "不燃", "プラ", "カン", "ビン", "ペット"]
ORDER = WEEKLY + ["古紙", "大型"]
# 日程 → 古紙類の日（第n, 曜日）
SCHEDULE = {"奈古": [(2, 1), (4, 5)], "福賀・宇田郷": [(2, 5), (4, 1)]}
AREAS = [("奈古地区", "奈古", "なごちく"), ("福賀地区", "福賀・宇田郷", "ふくがちく"), ("宇田郷地区", "福賀・宇田郷", "うたごうちく")]
OOGATA = (4, 3)       # 大型ごみ：第4木
# 年度ごとの年末年始の休み（町の発表が出たら書く）。なければ 12/31〜1/3 を休み（未定）にする
YEAR_END = {}
DEFAULT_OFF = ("12-31", "01-03")


def fiscal_days(year):
    d = dt.date(year, 4, 1)
    while d <= dt.date(year + 1, 3, 31):
        yield d
        d += dt.timedelta(days=1)


def nth(d):
    return (d.day - 1) // 7 + 1, d.weekday()


def spec_text(spec):
    return "毎月" + "・".join(f"第{n}{WD[w]}曜日" for n, w in spec)


def make_calendar(folder, year):
    folder = Path(folder)
    md5 = hashlib.md5((folder / "ガイドブック.pdf").read_bytes()).hexdigest()
    if GUIDE_MD5.get(year) != md5:
        raise SystemExit(f"ガイドブックの PDF が {year}年度の読んだもの（GUIDE_MD5）とちがいます（{md5}）。"
                         "画像の「収集スケジュール」を見て SCHEDULE・OOGATA を直し、GUIDE_MD5 を書きかえる")
    ye = YEAR_END.get(year)
    off = ye or (f"{year}-{DEFAULT_OFF[0]}", f"{year + 1}-{DEFAULT_OFF[1]}")
    if not ye:
        print(f"  ！ {year}年度の年末年始（YEAR_END）がまだありません。12/31〜1/3 を休みとして作ります（未定）。町の発表が出たら YEAR_END に足して作り直す")
    lo, hi = dt.date.fromisoformat(off[0]), dt.date.fromisoformat(off[1])
    schedules = {}
    for key, koshi in SCHEDULE.items():
        days = {}
        for d in fiscal_days(year):
            if lo <= d <= hi or d.weekday() == 6:
                continue
            cs = []
            if d.weekday() in (0, 2, 4):
                cs += WEEKLY
            if nth(d) in koshi:
                cs.append("古紙")
            if nth(d) == OOGATA:
                cs.append("大型")
            if cs:
                days[d.isoformat()] = cs
        rules = {k: "毎週月・水・金曜日（祝日も収集）" for k in WEEKLY}
        rules["古紙"] = spec_text(koshi) + "（各地区の拠点。祝日も収集）"
        rules["大型"] = spec_text([OOGATA]) + "（事前申込制。申し込んだ場所で収集）"
        schedules[key] = {"rules": rules, "days": days, "moved": {}}
        n = {k: sum(1 for cs in days.values() if k in cs) for k in ("可燃", "古紙", "大型")}
        print(f"阿武町 {key}：可燃など6品目 {n['可燃']}回・古紙 {n['古紙']}回・大型 {n['大型']}回")
    areas = [{"n": n, "s": s, "y": y, "d": f"古紙類は{spec_text(SCHEDULE[s])}"} for n, s, y in AREAS]
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": list(off), "tentative": not ye,
                        "note": "年末年始の休みの期間は、町のホームページや防災無線などでお知らせされます"}}


def download(year, dest, web, plan):
    """ページの「ごみの出し方ガイドブック（R○.4.1）」の PDF"""
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "ごみのページ.html", raw)
    found = [u for u, label in web.links(page, PAGE) if u.endswith(".pdf") and f"ガイドブック（R{year - 2018}." in label]
    if found:
        plan.add(found[0], dest / "ガイドブック.pdf")
    else:
        plan.problem(f"{PAGE} に「ごみの出し方ガイドブック（R{year - 2018}.…）」の PDF が見つかりません（まだ出ていないか、ページが変わった）")
