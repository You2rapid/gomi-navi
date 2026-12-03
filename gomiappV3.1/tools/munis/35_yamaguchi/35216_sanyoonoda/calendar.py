"""山口県 山陽小野田市（35216）：「家庭ごみ収集カレンダー」（区ごとの PDF、前期・後期）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「ごみ」（/life/5/44/216/）→「ごみ収集カレンダー（後期）」（/soshiki/14/gocal404-1.html）。
  ページに、16の区（小野田地区1〜8区・山陽地区1〜8区）ごとに、前期（4〜9月）と後期（10〜3月）の PDF と、区の自治会の名前がある。
  後期のカレンダーは9月ごろに出る（前期だけのときは、前期の分だけ作る。手順書の決まり D4）。
PDF のつくり：2ページ（どちらも同じ内容）。1ページ目を読む（後期の PDF はページが90度回してある）。
  上の表：燃やせないごみ・空びん・古紙類・ペットボトル・空かん、古着・布類・発泡スチロール・白色トレイ の4列に「○月 ○日（曜）」が6行。
  下の「燃やせるごみ」：「火曜・金曜（祝日でも収集します。）」のような曜日と、「一部期間の収集日」の小さい表
  （日付の下に、臨時◎・通常○・×（収集なし））。燃やせるごみの日 ＝ 曜日の日 − ×の日 ＋ ◎の日。
  2ページ目（月ごとの表）は、1ページ目と日付が同じかを確かめるのに使う。

フォルダ（元データ/35_山口県/35216_山陽小野田市/<年度>年度/）に置くもの:
  ごみ収集カレンダー.html    … 上のページ（区と自治会の名前、PDF のリンク）
  <区>_前期.pdf・<区>_後期.pdf … 区ごとの PDF（例：小野田1区_前期.pdf）
"""
import collections
import datetime as dt
import html
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.city.sanyo-onoda.lg.jp"
TOP = SITE + "/life/5/44/216/"
NEED = ["ごみ収集カレンダー.html"]
WD = "日月火水木金土"
KU = [f"{r}{i}区" for r in ("小野田", "山陽") for i in range(1, 9)]
# 上の表の見出し → 区分（city.js の cats）
HEAD = [("燃やせないごみ", "不燃"), ("空びん", "びん"), ("古紙類・ペットボトル", "古紙ペット"), ("空かん、古着・布類", "かん布発泡")]
ORDER = ["可燃", "不燃", "びん", "古紙ペット", "かん布発泡"]


def nf(t):
    return unicodedata.normalize("NFKC", t).replace("〇", "○")


def clean(t):
    return re.sub(r"[\s　​]+", "", nf(html.unescape(re.sub(r"<[^>]+>", "", t))))


def wareki(year):
    return f"令和{year - 2018}年"


# ---------- ダウンロード ----------
def pdf_links(page, year):
    """ページの PDF のリンク → {(区, 前期|後期): URL}"""
    out = {}
    for href, label in re.findall(r'<a[^>]+href="([^"]*?/uploaded/attachment/\d+\.pdf)"[^>]*>(.*?)</a>', page, re.S):
        t = clean(label)
        m = re.match(r"((?:小野田|山陽)\d区)ごみ収集カレンダー\((令和\d+年)(\d+)月", t)
        if not m or m.group(2) != wareki(year):
            continue
        half = "前期" if m.group(3) == "4" else "後期" if m.group(3) == "10" else None
        if half:
            out[(m.group(1), half)] = SITE + href if href.startswith("/") else href
    return out


def download(year, dest, web, plan):
    top = web.text(web.get(TOP))
    urls = [u for u, label in web.links(top, TOP) if clean(label).startswith("ごみ収集カレンダー") and "English" not in label]
    found = {}
    for u in urls:
        raw = web.get(u)
        links = pdf_links(web.text(raw), year)
        if links and len(links) > len(found):
            found = links
            page_url, page_raw = u, raw
    if not found:
        plan.problem(f"ごみのページ（{TOP}）の「ごみ収集カレンダー」に、{wareki(year)}4月からのカレンダーがありません")
        return
    plan.add(page_url, Path(dest) / "ごみ収集カレンダー.html", page_raw)
    for (ku, half), u in sorted(found.items()):
        plan.add(u, Path(dest) / f"{ku}_{half}.pdf")


# ---------- 読み取り ----------
def words(page):
    """ページの単語を、回したあとの向き（人が見る向き）の座標で → [(x0, y0, x1, y1, 文字)]（文字は NFKC）"""
    mat = page.rotation_matrix
    out = []
    for w in page.get_text("words"):
        r = pymupdf.Rect(w[:4]) * mat
        out.append((r.x0, r.y0, r.x1, r.y1, nf(w[4])))
    return out


def ymd(year, m, d):
    return dt.date(year if m >= 4 else year + 1, m, d)


def read_pdf(path, year, half):
    """PDF の1ページ目 → ({日付: [区分]}, 燃やせるごみの曜日の文字)"""
    doc = pymupdf.open(path)
    ws = words(doc[0])
    scale = max(doc[0].rect.width, doc[0].rect.height) / 842
    heads = []
    for name, cat in HEAD:
        h = [w for w in ws if w[4].replace(" ", "") == nf(name)]
        if len(h) != 1:
            raise SystemExit(f"{path.name}：表の見出し「{name}」が見つかりません")
        heads.append((h[0], cat))
    top = max(h[3] for h, _ in heads) + 2 * scale
    kanen = [w for w in ws if w[4] == "燃やせるごみ"]
    if not kanen:
        raise SystemExit(f"{path.name}：「燃やせるごみ」が見つかりません")
    bottom = kanen[0][1]
    cx = [(h[0] + h[2]) / 2 for h, _ in heads]
    bounds = [(cx[i] + cx[i + 1]) / 2 for i in range(3)]
    cells = collections.defaultdict(list)     # (列, 行の y) → 文字
    for w in ws:
        if top < w[1] < bottom:
            x = (w[0] + w[2]) / 2
            col = sum(1 for b in bounds if x > b)
            cells[(col, round(w[1] / (5 * scale)))].append(w)
    days = collections.defaultdict(list)
    count = collections.Counter()
    for (col, _), cw in cells.items():
        t = "".join(w[4] for w in sorted(cw))
        for m, d in re.findall(r"(\d+)月(\d+)日", t):
            days[ymd(year, int(m), int(d))].append(heads[col][1])
            count[heads[col][1]] += 1
    if any(n < 6 for n in count.values()) or len(count) != 4:
        raise SystemExit(f"{path.name}：上の表の日付が足りません {dict(count)}")

    # 燃やせるごみ：曜日と、一部期間の表
    line = [w for w in ws if kanen[0][3] < w[1] < kanen[0][3] + 40 * scale]
    wtxt = "".join(w[4] for w in sorted(line, key=lambda w: w[0]))
    wm = re.search(r"([月火水木金土日])曜・([月火水木金土日])曜", wtxt)
    if not wm:
        raise SystemExit(f"{path.name}：燃やせるごみの曜日が読めません（{wtxt}）")
    wds = {WD.index(wm.group(1)), WD.index(wm.group(2))}
    big = [w for w in ws if w[4].startswith("大型ごみ")]
    right = big[0][0] if big else 1e9
    end = [w for w in ws if w[4].startswith("◎「家庭ごみの出し方")]
    low = end[0][1] if end else bottom + 200 * scale
    region = [w for w in ws if bottom < w[1] < low and w[2] < right]
    dates = [w for w in region if re.fullmatch(r"(\d{1,2}/)?\d{1,2}", w[4])]
    marks = [w for w in region if w[4] in ("×", "◎", "○")]
    # 表の日付：同じ行で左から。「5/5」で月が決まり、「6」「7」…は同じ月（日が小さくなったら次の月）
    rows = collections.defaultdict(list)
    for w in dates:
        rows[round(w[1] / (4 * scale))].append(w)
    when = {}
    for _, rw in sorted(rows.items()):
        mon, prev = None, 0
        for w in sorted(rw):
            if "/" in w[4]:
                mon, d = map(int, w[4].split("/"))
            else:
                if mon is None:
                    raise SystemExit(f"{path.name}：一部期間の表の月が分かりません（{w[4]}）")
                d = int(w[4])
                if d < prev:
                    mon = mon % 12 + 1
            prev = d
            when[id(w)] = ymd(year, mon, d)
    special = {}
    for mk in marks:
        mxc = (mk[0] + mk[2]) / 2
        cand = [w for w in dates if w[1] < mk[1] < w[1] + 45 * scale]
        if not cand:
            raise SystemExit(f"{path.name}：一部期間の表の印（{mk[4]}）の日付が見つかりません")
        w = min(cand, key=lambda w: (abs((w[0] + w[2]) / 2 - mxc), mk[1] - w[1]))
        if abs((w[0] + w[2]) / 2 - mxc) > 12 * scale:
            raise SystemExit(f"{path.name}：一部期間の表の印（{mk[4]}）の日付が見つかりません")
        d = when[id(w)]
        if d in special and special[d] != mk[4]:
            raise SystemExit(f"{path.name}：{d} の印が2つあります")
        special[d] = mk[4]
    if len(special) != len(dates):
        raise SystemExit(f"{path.name}：一部期間の表で、印のない日があります（日付 {len(dates)}・印 {len(special)}）")
    months = range(4, 10) if half == "前期" else (10, 11, 12, 1, 2, 3)
    d = ymd(year, months[0], 1)
    while d.month in months:
        wd = (d.weekday() + 1) % 7
        mk = special.get(d)
        if (wd in wds and mk != "×") or mk in ("◎", "○"):
            days[d].append("可燃")
        d += dt.timedelta(days=1)
    check_page2(doc, path, days)
    # 後期の表には、次の年度の4月の日がのることがある（令和8年度の小野田5区：4月1日）。次の年度の分なので入れない
    for k in [k for k in days if k.month not in months]:
        if half == "後期" and k.month == 4:
            print(f"  {path.name}：次の年度の {k.month}月{k.day}日（{'・'.join(days[k])}）は入れない")
            del days[k]
        else:
            raise SystemExit(f"{path.name}：{half}でない月の日付 {k}")
    return {k: sorted(set(v), key=ORDER.index) for k, v in days.items()}, "・".join(WD[w] for w in sorted(wds))


def check_page2(doc, path, days):
    """2ページ目（月ごとの表）の「○日」の数と日が、1ページ目（燃やせるごみ以外）と同じか"""
    if len(doc) < 2:
        return
    ws = words(doc[1])
    k = [w for w in ws if w[4] == "燃やせる"]
    if not k:
        return
    got = []
    for w in ws:
        if w[1] < k[0][1]:
            m = re.fullmatch(r"(?:\d+月)?(\d+)日(?:\(.\))?", w[4])
            if m:
                got.append(int(m.group(1)))
    want = sorted(d.day for d, cs in days.items() for c in cs if c != "可燃")
    if sorted(got) != want:
        raise SystemExit(f"{path.name}：1ページ目と2ページ目の日付がちがいます {sorted(got)} / {want}")


def jichikai(page):
    """ページ → {区: [自治会]}（区の見出しと PDF のリンクのあとに、自治会の名前が1行ずつある）"""
    body = page[page.find("ごみ収集カレンダー</h"):] if "ごみ収集カレンダー</h" in page else page
    body = re.sub(r"<(script|style).*?</\1>", "", body, flags=re.S)
    body = re.sub(r"<a [^>]*>.*?</a>", "\n", body, flags=re.S)
    lines = [clean(x) for x in re.split(r"<br ?/?>|</p>|</li>|</td>|</h\d>|\n", body)]
    out, cur = {}, None
    for t in lines:
        if not t:
            continue
        if re.fullmatch(r"(?:小野田|山陽)\d区", t):
            cur = t
            out[cur] = []
        elif t in ("小野田地区", "山陽地区"):
            continue
        elif t.startswith("PDF形式") or t.startswith("AdobeReader") or t.startswith("このページ"):
            cur = None
        elif cur:
            out[cur].append(t)
    return out


def rules_of(days, kanen_wd):
    rules, moved = {}, collections.defaultdict(list)
    for c in ORDER:
        ds = sorted(d for d, cs in days.items() if c in cs)
        if not ds:
            continue
        if c == "可燃":
            rules[c] = f"毎週{kanen_wd}曜日（祝日も収集）"
            for d in ds:
                if WD[(d.weekday() + 1) % 7] not in kanen_wd:
                    moved[d.isoformat()].append(c)
        else:
            rules[c] = f"月{max(1, round(len(ds) / 12))}回（日はカレンダーで確認）"
    return rules, dict(sorted(moved.items()))


YOMI_REGION = {"小野田": "おのだ", "山陽": "さんよう"}


def make_calendar(folder, year):
    folder = Path(folder)
    page = (folder / "ごみ収集カレンダー.html").read_text(encoding="utf-8")
    links = pdf_links(page, year)
    halves = sorted({h for _, h in links}, key=["前期", "後期"].index)
    if "前期" not in halves:
        raise SystemExit(f"ごみ収集カレンダー.html に {wareki(year)}4月からのカレンダーがありません")
    jichi = jichikai(page)
    if sorted(jichi) != sorted(KU) or any(not v for v in jichi.values()):
        raise SystemExit(f"ページの区と自治会が読めません：{ {k: len(v) for k, v in jichi.items()} }")
    res = {"year": year, "schedules": {}, "areas": []}
    for ku in KU:
        days, wds = {}, set()
        for half in halves:
            p = folder / f"{ku}_{half}.pdf"
            if not p.exists():
                raise SystemExit(f"PDF がありません：{p}（download_sources.py で保存する）")
            d1, wd = read_pdf(p, year, half)
            days.update(d1)
            wds.add(wd)
        if len(wds) != 1:
            raise SystemExit(f"{ku}：前期と後期で燃やせるごみの曜日がちがいます {wds}")
        rules, moved = rules_of(days, wds.pop())
        region = ku[:-2]
        sch = {"rules": rules, "days": {d.isoformat(): c for d, c in sorted(days.items())}, "moved": moved}
        if region == "山陽":
            sch["cut"] = [8, 0]
        res["schedules"][ku] = sch
        print(ku, len(days), "日", rules, "振替", moved)
        res["areas"].append({"r": region, "n": ku, "s": ku, "y": YOMI_REGION[region] + ku[-2] + "く",
                             "d": "自治会：" + "・".join(jichi[ku])})
    print("地区", len(res["areas"]), "期間", "・".join(halves))
    return res
