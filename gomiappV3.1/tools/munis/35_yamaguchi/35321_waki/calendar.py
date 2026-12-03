"""山口県 和木町（35321）：「家庭ごみ収集カレンダー」（令和8年度、町で1つの PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

町のサイトのつくり（令和8年度）:
  「和木町家庭ごみ収集カレンダー」 https://www.town.waki.lg.jp/site/gomi-recycle/225.html に、
  「令和8年度（2026年4月～2027年3月）家庭ごみ収集カレンダー（4月～3月）」の PDF（24ページ）がある。町で1つの日程（地区の分けはない）。

PDF の形（文字が取り出せる）:
  2〜13ページ目が 4月〜3月（1ページに1か月。見出しに「４月」など）。日付は大きい数字（22pt）、その下に区分の文字
  （焼却ごみ・プラマーク類・金属・不燃ごみ・ペットボトル・ガラス類・新聞・雑誌・ダンボール・リサイクル衣類・粗大ごみ 戸別収集・
  食廃油の拠点回収（午前中）・粗大ごみ等 休日直接搬入）。マスは区分の色でぬってある（色は city.js）。
  日付のマスは数字の位置（列・段）から決め、数字と合うか確かめる（令和8年度の8月の日曜の「23/31」は「23/30」のまちがいなので、位置の日にする）。
  区分の文字を、同じ列でいちばん近い上の日付のマスに入れる（5段目が上下2つのマス「24/31」は、文字の高さでどちらかに）。祝日の名前・町内一斉清掃・お知らせの文は入れない（下の SKIP）。
  知らない文字は表示する（区分が増えたら LABELS に足す）。数字が位置とちがうマスに区分があれば止める。
  年末年始（12/30〜1/3）は収集なし（カレンダーと町のページ「年末年始のごみ収集等について」のとおり）。

フォルダ（元データ/35_山口県/35321_和木町/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー.pdf
"""
import collections
import datetime as dt
import re
import unicodedata
from pathlib import Path

import pymupdf

PAGE = "https://www.town.waki.lg.jp/site/gomi-recycle/225.html"
NEED = ["カレンダーのページ.html", "カレンダー.pdf"]
WD = "月火水木金土日"
# カレンダーの文字 → 区分（2行のものは1行目で決める）
LABELS = {"焼却ごみ": "焼却", "プラマーク類": "プラ", "金属・不燃ごみ": "金属不燃", "ペットボトル": "ペット", "ガラス類": "ガラス",
          "新聞・雑誌": "新聞雑誌", "ダンボール": "段ボール", "リサイクル衣類": "衣類", "粗大ごみ": "粗大",
          "食廃油の拠点回収": "食廃油", "粗大ごみ等": "休日搬入"}
# 区分の文字の2行目・祝日の名前・お知らせ（入れない）
SKIP = {"戸別収集", "（午前中）", "休日直接搬入", "クリーンセンター", "受付13時～16時", "町内一斉清掃", "（予備日）",
        "（粗大ごみ等直接搬入開始）"}
HOLIDAY = re.compile(r"^(元日|成人の日|建国記念の日|天皇誕生日|春分の日|昭和の日|憲法記念日|みどりの日|こどもの日|振替休日|海の日|山の日|"
                     r"敬老の日|国民の休日|秋分の日|スポーツの日|文化の日|勤労感謝の日)$")
ORDER = ["焼却", "プラ", "金属不燃", "ガラス", "ペット", "新聞雑誌", "段ボール", "衣類", "粗大", "食廃油", "休日搬入"]
PAGES = range(1, 13)
# マスの位置（日曜の列の数字の左 X0、1段目の数字の上 Y0、列の幅 CW、段の高さ RH）。5段目は上下2つに分かれることがある
X0, Y0, CW, RH = 47.3, 118.4, 107.7, 82.0


def nf(t):
    return unicodedata.normalize("NFKC", t)


def nth(d):
    return (d.day - 1) // 7 + 1


def spans(page):
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                t = s["text"].strip()
                if t:
                    yield t, s["size"], pymupdf.Rect(s["bbox"])


def read_pdf(path, year):
    doc = pymupdf.open(path)
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    out = collections.defaultdict(set)
    others = collections.Counter()
    warn = []
    for k, pno in enumerate(PAGES):
        page = doc[pno]
        y0m, m = months[k]
        ss = list(spans(page))
        title = [t for t, size, r in ss if size > 40]
        if not title or nf(title[0]) != f"{m}月":
            raise SystemExit(f"{path.name} {pno + 1}ページ：見出しが「{m}月」ではありません（{title}）")
        ndays = (dt.date(y0m + (m == 12), m % 12 + 1, 1) - dt.date(y0m, m, 1)).days
        off = (dt.date(y0m, m, 1).weekday() + 1) % 7          # 日曜はじまり
        nums = []
        for t, size, r in ss:
            if not (20 < size < 24 and t.isdigit()):
                continue
            col = round((r.x0 - X0) / CW)
            row = round((r.y0 - Y0) / RH)
            low = (r.y0 - Y0) - row * RH > RH / 3                 # 5段目のマスの下半分（6週目の日：24 の下の 31 など）
            if row == 4 and (r.y0 - Y0) - 4 * RH > 30:
                row, low = 5, True
            day = row * 7 + col - off + 1
            if day != int(t):
                warn.append(f"{m}月：{row + 1}段目・{col + 1}列目の数字が「{t}」（位置からは {day} 日）")
            nums.append((day, r))
        if sorted(n for n, _ in nums) != list(range(1, ndays + 1)):
            raise SystemExit(f"{path.name} {m}月：日付のマスが 1〜{ndays} になっていません")
        for t, size, r in ss:
            if size > 19.5 or size < 9 or r.y0 < 118:
                continue
            cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
            cat = LABELS.get(t)
            if cat is None:
                if t not in SKIP and not HOLIDAY.match(t):
                    others[t] += 1
                continue
            cand = [(n, nr) for n, nr in nums if nr.x0 - 10 <= cx <= nr.x0 + 100 and nr.y0 <= cy < nr.y0 + 82]
            if not cand:
                raise SystemExit(f"{path.name} {m}月：「{t}」（{r}）の日付のマスが見つかりません")
            n, nr = max(cand, key=lambda c: c[1].y0)
            if any(f"{m}月" in w and f"位置からは {n} 日" in w for w in warn):
                raise SystemExit(f"{path.name} {m}/{n}：数字が位置とちがうマスに「{t}」があります（画像で確かめる）")
            out[dt.date(y0m, m, n)].add(cat)
    for w in warn:
        print(f"  {path.name} {w}（区分のないマスなので、位置の日にした）")
    return out, others


def describe(days):
    """読んだ日の並びから、決まりの文を作る"""
    ds = sorted(days)
    if not ds:
        return ""
    wds = sorted({d.weekday() for d in ds})
    main = [w for w in wds if sum(1 for d in ds if d.weekday() == w) >= 40]
    if main:
        other = any(d.weekday() not in main for d in ds)
        return "毎週" + "・".join(WD[w] for w in main) + "曜日" + ("（祝日・年末年始などで変わる日はカレンダーのとおり）" if other else "")
    pairs = collections.Counter((nth(d), d.weekday()) for d in ds)
    common = sorted([k for k, n in pairs.items() if n >= 9], key=lambda k: (k[1], k[0]))
    if common and len({w for _, w in common}) == 1:
        txt = "毎月第" + "・".join(str(n) for n, _ in common) + WD[common[0][1]] + "曜日"
        if len(ds) != sum(pairs[k] for k in common):
            txt += "（月により変わる日はカレンダーのとおり）"
        return txt
    months = collections.Counter((d.year, d.month) for d in ds)
    if len(months) == 12 and set(months.values()) == {1}:
        return "月1回（日はカレンダーのとおり）"
    if len(months) == 12 and set(months.values()) == {2}:
        return "月2回（日はカレンダーのとおり）"
    if len(ds) <= 12:
        return f"年{len(ds)}回（" + "・".join(f"{d.month}月{d.day}日" for d in ds) + "）"
    return "日はカレンダーのとおり"


NOTE = {"粗大": "前日の16時までに役場住民サービス課（0827-52-2194）へ申し込み。", "食廃油": "総合コミュニティセンター・和木町役場西側駐車場ごみ置場（午前中）。",
        "休日搬入": "和木町クリーンセンターへ自分で持ち込む（受付13時〜16時）。"}


def make_calendar(folder, year):
    folder = Path(folder)
    days, others = read_pdf(folder / "カレンダー.pdf", year)
    if others:
        print("  区分にしなかった文字（お知らせなど。区分なら LABELS に足す）：" + "、".join(f"{t}" for t in others))
    rules = {k: NOTE.get(k, "") + describe([d for d, cs in days.items() if k in cs]) for k in ORDER if any(k in cs for cs in days.values())}
    sched = {"rules": rules, "days": {d.isoformat(): [k for k in ORDER if k in cs] for d, cs in sorted(days.items()) if cs}, "moved": {}}
    print("和木町：" + "、".join(f"{k} {sum(1 for cs in days.values() if k in cs)}回" for k in ORDER if k in rules))
    return {"year": year, "schedules": {"和木町": sched},
            "areas": [{"n": "和木町（全域）", "s": "和木町", "y": "わきちょう", "d": "町内はすべて同じ日（カレンダーは町で1つ）"}]}


def download(year, dest, web, plan):
    """ページの「令和○年度（…）」の見出しのすぐあとの「家庭ごみ収集カレンダー（4月～3月）」の PDF"""
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    norm = nf(page)
    at = norm.find(f"令和{year - 2018}年度（")
    if at < 0:
        plan.problem(f"{PAGE} に「令和{year - 2018}年度」のカレンダーがありません（まだ出ていないか、ページが変わった）")
        return
    found = [u for u, label in web.links(norm[at:], PAGE) if u.endswith(".pdf") and "家庭ごみ収集カレンダー(4月" in label.replace(" ", "")]
    if found:
        plan.add(found[0], dest / "カレンダー.pdf")
    else:
        plan.problem(f"{PAGE} に「令和{year - 2018}年度」の家庭ごみ収集カレンダーの PDF が見つかりません")
