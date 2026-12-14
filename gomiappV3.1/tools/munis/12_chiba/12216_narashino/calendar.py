"""千葉県 習志野市（12216）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

習志野市の収集日は地区（23）ごと。
  ・カレンダー：「令和N年度地区別収集日カレンダー」のページ（r8calendar.html）の地区ごとの PDF（1ページに12か月）。
    リンクの文字（「秋津」「大久保1・2丁目」など）がアプリの地区。
    日付の数字は文字で、マスの背景の色でその日に出すごみがわかる（凡例：燃えるごみ＝ピンク、燃えないごみ＝水色の模様、
    資源物＝緑、有害ごみ＝紫の模様。白は収集なし）。水色と紫は模様の画像なので、マスの左はしの色を絵にして読む（read_pdf）。
  ・曜日の表：「地区別収集曜日のご案内」のページ（chikubetu.html。2024年2月の更新）の表。
  ・見くらべ：地区ごとに、曜日の表から作った1年分とカレンダーを1日ずつくらべる。合わなくてよいのは祝日・振替休日と年末年始
    （12/29〜1/4）だけ（祝日は収集する日もしない日もある。カレンダーのとおりにする）。
"""
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.narashino.lg.jp"
PAGE = SITE + "/kurashi/gomi/gomi/r{r}calendar.html"
TABLE = SITE + "/kurashi/gomi/gomi/chikubetu.html"
NEED = ["calendar.html", "chikubetu.html"]
WD = "月火水木金土日"
ORDER = ["燃えるごみ", "燃えないごみ", "資源物", "有害ごみ"]
# マスの左はしの色（模様の色もふくむ）→ 区分
PIX = {(0xff, 0xd1, 0xd1): "燃えるごみ", (0xb4, 0xeb, 0xfa): "燃えないごみ", (0x5a, 0x96, 0xfd): "燃えないごみ",
       (0x00, 0x41, 0xff): "燃えないごみ", (0x35, 0xa0, 0x6b): "資源物", (0x35, 0xa1, 0x6b): "資源物",
       (0x80, 0x00, 0x80): "有害ごみ", (0x40, 0x00, 0x40): "有害ごみ"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def norm_name(s):
    s = nfkc(re.sub(r"\(PDF.*", "", nfkc(s)))
    return s.replace("丁目・", "・")


def parse_rule(s):
    s = nfkc(s).replace("･", "・")
    m = re.fullmatch(r"第([1-5](?:・[1-5])*)([月火水木金土])曜日", s)
    if m:
        return ("n", [int(x) for x in m[1].split("・")], WD.index(m[2]))
    ds = re.findall(r"([月火水木金土])曜日", s)
    if ds and re.fullmatch(r"(?:[月火水木金土]曜日・?)+", s):
        return ("w", [WD.index(d) for d in ds])
    raise ValueError(f"曜日が読めません：{s}")


def on(rule, d):
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "・".join(f"第{n}" for n in rule[1]) + WD[rule[2]] + "曜日"


def read_table(folder):
    """曜日の表 → {地区名: {区分: rule}}"""
    t = (Path(folder) / "chikubetu.html").read_text(encoding="utf-8")
    out = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", t, re.S):
        cells = [nfkc(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        cells = [c for c in cells if c]
        if len(cells) >= 5 and "曜日" in cells[-1] and not cells[-5].endswith("曜日"):
            name = norm_name(cells[-5])
            out[name] = {c: parse_rule(x) for c, x in zip(ORDER, cells[-4:])}
    if len(out) < 20:
        raise ValueError(f"曜日の表が読めません（{len(out)}）")
    return out


def calendar_links(folder):
    """カレンダーのページ → [(地区名, PDF のファイル名)]"""
    t = (Path(folder) / "calendar.html").read_text(encoding="utf-8")
    out = []
    for href, label in re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', t, re.S):
        if "/group/35/" in href:
            out.append((norm_name(re.sub(r"<[^>]+>", "", label)), href.split("/")[-1]))
    if len(out) < 20:
        raise ValueError(f"カレンダーの PDF のリンクが足りません（{len(out)}）")
    return out


def read_pdf(path, year):
    """地区のカレンダー PDF → {日付: [区分]}"""
    import pymupdf
    page = pymupdf.open(path)[0]
    pix = page.get_pixmap(dpi=144)
    ws = page.get_text("words")
    titles = [(w[0], w[1], int(nfkc(w[4])[:-1])) for w in ws if re.fullmatch(r"\d{1,2}月", nfkc(w[4]))]
    if sorted(t[2] for t in titles) != list(range(1, 13)):
        raise ValueError(f"{Path(path).name}：月の見出しが読めません")
    days, seen = {}, {}
    for w in ws:
        if not re.fullmatch(r"\d{1,2}", w[4]):
            continue
        cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        above = [t for t in titles if t[1] < cy and abs(t[0] - cx) < 90 and cy - t[1] < 135]
        if not above:
            continue
        mon = max(above, key=lambda t: t[1])[2]
        y = year + 1 if mon <= 3 else year
        day = int(w[4])
        k = dt.date(y, mon, day).isoformat()
        cats = set()
        for x in range(int((cx - 10.5) * 2), int((cx - 6.5) * 2)):
            for yy in range(int((cy - 5) * 2), int((cy + 5) * 2)):
                c = PIX.get(tuple(pix.pixel(x, yy)[:3]))
                if c:
                    cats.add(c)
        if len(cats) > 1:
            raise ValueError(f"{Path(path).name}：{k} のマスの色が2つあります {cats}")
        seen[k] = 1
        if cats:
            days[k] = list(cats)
    n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
    if len(seen) != n:
        raise ValueError(f"{Path(path).name}：日付が {len(seen)} しか読めません（{n} のはず）")
    return days


def holidays(year):
    import munis as M
    out = set()
    for line in M.holiday_csv(year).read_bytes().decode("cp932").splitlines()[1:]:
        m = re.match(r"(\d+)/(\d+)/(\d+)", line)
        if m:
            out.add(dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat())
    return out


def download(year, dest, web, plan):
    url = PAGE.format(r=year - 2018)
    page = web.text(web.get(url))
    plan.add(url, dest / "calendar.html", page.encode("utf-8"))
    plan.add(TABLE, dest / "chikubetu.html", web.text(web.get(TABLE)).encode("utf-8"))
    for u, label in web.links(page, url):
        if u.endswith(".pdf") and "/group/35/" in u:
            plan.add(u, dest / u.split("/")[-1])


def make_calendar(folder, year):
    folder = Path(folder)
    table = read_table(folder)
    hol = holidays(year)
    end = (f"{year}-12-29", f"{year + 1}-01-04")
    schedules, areas, offs, hol_on = {}, [], set(), {}
    for name, pdf in calendar_links(folder):
        if name not in table:
            raise ValueError(f"曜日の表に「{name}」がありません")
        rules = table[name]
        days = read_pdf(folder / pdf, year)
        d, last, bad, moved = dt.date(year, 4, 1), dt.date(year + 1, 3, 31), [], {}
        while d <= last:
            k = d.isoformat()
            want = [c for c in ORDER if on(rules[c], d)]
            got = [c for c in ORDER if c in days.get(k, [])]
            if got != want:
                if not (k in hol or end[0] <= k <= end[1]):
                    bad.append(f"{k}（{WD[d.weekday()]}）カレンダー{got}・曜日{want}")
                if [c for c in got if c not in want]:
                    moved[k] = [c for c in got if c not in want]
                if [c for c in want if c not in got]:
                    offs.add(k)
            if k in hol and got:
                hol_on.setdefault(k, set()).update(got)
            d += dt.timedelta(days=1)
        if bad:
            raise ValueError(f"{name}：カレンダーと曜日が合いません：" + "、".join(bad[:10]))
        schedules[name] = {"rules": {c: rule_text(rules[c]) for c in ORDER},
                           "days": {k: [c for c in ORDER if c in v] for k, v in sorted(days.items())}, "moved": moved}
        areas.append({"n": name, "s": name, "y": kana.yomi(re.sub(r"\d.*", "", name))})
    ye = sorted(k for k in offs if end[0] <= k <= end[1])
    print(f"習志野市：地区 {len(areas)}（祝日・年末年始のほか曜日の表と一致）。"
          f"祝日に収集する日 {', '.join(f'{k}:{sorted(v)}' for k, v in sorted(hol_on.items()))}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [ye[0], ye[-1]] if ye else [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
