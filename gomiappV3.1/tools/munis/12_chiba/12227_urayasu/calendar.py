"""千葉県 浦安市（12227）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

浦安市の収集日は4つの地区（町名のまとまり）ごと。
  ・「地区別ごみの収集カレンダー」https://www.city.urayasu.lg.jp/todokede/gomi/dashikata/1009097/index.html の4つのページ
    （1009098.html・1009578.html・1009579.html・1009580.html）に、町名・区分ごとの曜日・「収集除外日」「収集追加日」が文字である。
    祝日も（お盆・大型連休も）ふだんどおり収集する。1年分の日付は、曜日と除外日・追加日から作る。
  ・カレンダー：ページごとの PDF（cal_<ページ>.pdf。2ページに12か月）。日付の数字は文字、出すごみは絵（画像）で、
    燃やせるごみ＝赤い顔、燃やせないごみ・有害ごみ＝青い顔、びん・缶・ペットボトル＝びんの絵、新聞・雑誌・ダンボール（紙類）＝新聞の絵。
    画像の色の割合で絵を見分け（icon_kind）、絵の中心の左上にある日付のマスのものとして読む（read_pdf）。
  ・見くらべ：ページの曜日と除外日・追加日から作った1年分と、PDF の絵を1日ずつくらべる（合わなければ止まる）。
"""
import datetime as dt
import html as H
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.urayasu.lg.jp"
INDEX = SITE + "/todokede/gomi/dashikata/1009097/index.html"
PAGES = ["1009098", "1009578", "1009579", "1009580"]
NEED = [f"{p}.html" for p in PAGES]
WD = "月火水木金土日"
ORDER = ["燃やせるごみ", "燃やせないごみ", "有害ごみ", "びん・缶・ペットボトル", "紙類"]
HEAD = {"燃やせるごみ": "燃やせるごみ", "燃やせないごみ": "燃やせないごみ", "有害ごみ": "有害ごみ",
        "紙類（資源物）": "紙類", "びん・缶・ペットボトル（資源物）": "びん・缶・ペットボトル"}
PDF_CAT = {"燃やせない・有害": ["燃やせないごみ", "有害ごみ"]}
ZEN = str.maketrans("０１２３４５６７８９", "0123456789")


def nfkc(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def read_page(path):
    """地区のページ → (町名の一覧, {区分: (曜日の決まり, 除外日, 追加日)})"""
    t = Path(path).read_text(encoding="utf-8")
    towns = re.search(r'<div class="gomicity">\s*<p>(.*?)</p>', t, re.S)
    towns = [nfkc(x) for x in re.split(r"[、,]", H.unescape(re.sub(r"<[^>]+>", "", towns[1])))]
    out = {}
    for name, body in re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", t, re.S):
        name = nfkc(name).replace("(", "（").replace(")", "）")
        if name not in HEAD:
            continue
        text = nfkc(H.unescape(re.sub(r"<[^>]+>", " ", body)))
        main = re.split(r"収集(?:除外|追加)日", text)[0]
        nth = re.findall(r"第(\d)([月火水木金土])曜日", main)
        if nth:
            if len({d for _, d in nth}) != 1:
                raise ValueError(f"{name} の曜日が読めません：{main}")
            rule = ("n", sorted(int(n) for n, _ in nth), WD.index(nth[0][1]))
        else:
            ds = re.findall(r"([月火水木金土])曜日", main)
            if "毎週" not in main or not ds:
                raise ValueError(f"{name} の曜日が読めません：{main}")
            rule = ("w", [WD.index(d) for d in ds])
        ex, add = set(), set()
        for kind, part in re.findall(r"収集(除外|追加)日((?:\s*、?\s*\d{4}年\d{2}月\d{2}日)+)", text):
            for y, m, d in re.findall(r"(\d{4})年(\d{2})月(\d{2})日", part):
                (ex if kind == "除外" else add).add(f"{y}-{m}-{d}")
        out[HEAD[name]] = (rule, ex, add)
    if set(out) != set(ORDER):
        raise ValueError(f"{Path(path).name} の区分が読めません：{list(out)}")
    return towns, out


def on(rule, d):
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "・".join(f"第{n}" for n in rule[1]) + WD[rule[2]] + "曜日"


def icon_kind(doc, xref):
    """カレンダーの絵 → 区分（線や小さい画像は None）"""
    import pymupdf
    pm = pymupdf.Pixmap(doc, xref)
    if pm.width < 20 or pm.height < 20:
        return None
    if pm.n - pm.alpha != 3:
        pm = pymupdf.Pixmap(pymupdf.csRGB, pm)
    n = red = blue = gray = 0
    for i in range(pm.width):
        for j in range(pm.height):
            r, g, b = pm.pixel(i, j)[:3]
            n += 1
            if r > 170 and g < 90 and b < 90:
                red += 1
            elif b > 150 and r < 80 and g < 120:
                blue += 1
            elif abs(r - g) < 15 and abs(g - b) < 15 and 90 < r < 220:
                gray += 1
    red, blue, gray = red / n, blue / n, gray / n
    if red > 0.15:
        return "燃やせるごみ"
    if blue > 0.25 and gray < 0.03:
        return "燃やせない・有害"
    if 0.1 < blue < 0.2 and 0.04 < gray < 0.12:
        return "びん・缶・ペットボトル"
    if gray > 0.15 and blue < 0.01:
        return "紙類"
    raise ValueError(f"絵 {xref} が見分けられません（赤 {red:.2f}・青 {blue:.2f}・灰 {gray:.2f}）")


def read_pdf(path, year):
    """地区の PDF → {日付: set(区分)}（燃やせないごみと有害ごみは1つの絵）"""
    import pymupdf
    doc = pymupdf.open(path)
    days, kinds, nseen = {}, {}, 0
    for page in doc:
        ws = page.get_text("words")
        titles = []
        for w in ws:
            m = re.match(r"(\d{1,2})月", nfkc(w[4]).translate(ZEN))
            if m and w[1] < page.rect.height * 0.8 and "カレンダー" not in w[4]:
                titles.append((w[0], w[1], int(m[1])))
        nums = []
        for w in ws:
            if re.fullmatch(r"\d{1,2}", w[4]):
                cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
                above = [t for t in titles if t[1] < cy and -150 < cx - t[0] < 150 and cy - t[1] < 180]
                if not above:
                    continue
                t = min(above, key=lambda t: (cy - t[1], abs(cx - t[0] - 20)))
                mon = t[2]
                y = year + 1 if mon <= 3 else year
                nums.append((w[0], w[1], dt.date(y, mon, int(w[4])).isoformat(), t))
        nseen += len(nums)
        legend = [(w[1] + w[3]) / 2 for w in ws if w[4] in ("燃やせるごみ", "燃やせないごみ・有害ごみ")]
        for info in page.get_image_info(xrefs=True):
            x = info["xref"]
            if x not in kinds:
                kinds[x] = icon_kind(doc, x)
            if not kinds[x]:
                continue
            b = info["bbox"]
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            if any(abs(cy - ly) < 15 for ly in legend):
                continue                                       # 下の凡例
            cand = [n for n in nums if n[0] - 4 <= cx < n[0] + 33 and n[1] - 2 <= cy < n[1] + 27]
            if not cand:
                raise ValueError(f"{Path(path).name}：絵（{[round(v) for v in b]}）の日付が見つかりません")
            k = max(cand, key=lambda n: (n[1], n[0]))[2]
            days.setdefault(k, set()).add(kinds[x])
    n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
    if nseen != n:
        raise ValueError(f"{Path(path).name}：日付が {nseen} しか読めません（{n} のはず）")
    return days


def download(year, dest, web, plan):
    for p in PAGES:
        url = f"{SITE}/todokede/gomi/dashikata/1009097/{p}.html"
        page = web.text(web.get(url))
        if f"{year}（令和{year - 2018}）年4月1日" not in page:
            plan.problem(f"{url} がまだ {year} 年度になっていないかもしれません")
        plan.add(url, dest / f"{p}.html", page.encode("utf-8"))
        for u, label in web.links(page, url):
            if u.endswith(".pdf") and "カレンダー" in label:
                plan.add(u, dest / f"cal_{p}.pdf")


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas, ex_all = {}, [], set()
    for p in PAGES:
        towns, cats = read_page(folder / f"{p}.html")
        label = "・".join(re.sub(r"一丁目・二丁目", "一・二丁目", t) for t in towns)
        days, d, last = {}, dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
        while d <= last:
            k = d.isoformat()
            got = [c for c in ORDER if (on(cats[c][0], d) and k not in cats[c][1]) or k in cats[c][2]]
            if got:
                days[k] = got
            d += dt.timedelta(days=1)
        for c in ORDER:
            ex_all |= cats[c][1]
        pdf = read_pdf(folder / f"cal_{p}.pdf", year)
        bad = []
        for k in sorted(set(days) | set(pdf)):
            want = set(days.get(k, []))
            want = {("燃やせない・有害" if c in ("燃やせないごみ", "有害ごみ") else c) for c in want}
            if want != pdf.get(k, set()):
                bad.append(f"{k} ページ{sorted(want)}・PDF{sorted(pdf.get(k, set()))}")
        if bad:
            raise ValueError(f"{label}：ページの曜日と PDF が合いません：" + "、".join(bad[:10]))
        moved = {k: v for k, v in days.items() if any(k in cats[c][2] for c in v)}
        schedules[label] = {"rules": {c: rule_text(cats[c][0]) for c in ORDER}, "days": days,
                            "moved": {k: [c for c in v if k in cats[c][2]] for k, v in moved.items()}}
        for t in towns:
            areas.append({"n": t, "s": label, "y": kana.yomi(re.sub(r"[一二三四五六七八九十・]+丁目$", "", t))})
    ye = sorted(k for k in ex_all if k[5:7] in ("12", "01"))
    print(f"浦安市：地区 {len(areas)}・日程 {len(schedules)}（ページの曜日・除外日・追加日と PDF が1日ずつ一致）。除外日 {ye}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [ye[0], ye[-1]] if ye else [f"{year + 1}-01-01", f"{year + 1}-01-01"], "tentative": False}}
