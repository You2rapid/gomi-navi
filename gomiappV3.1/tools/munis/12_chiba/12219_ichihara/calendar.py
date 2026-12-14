"""千葉県 市原市（12219）：市のページ「ごみ収集日検索」（地区名の表）と、地区ごとの「市原市家庭ごみ収集カレンダー」（PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市原市の収集日は、地区名（町・字）ごとに 21 のカレンダー（市原1〜5・五井1〜6・姉崎1〜3・三和1〜2・市津1〜2・南総1〜2・加茂）のどれかで決まる。
  燃やすごみ 週3回（月・水・金 か 火・木・土）、資源物 週1回、燃やさないごみ（有害ごみも同じ日）月1回（毎月○回目の○曜日）。
  祝・休日も収集。年末年始（12/31〜1/3）は収集しない（カレンダーに書いてある）。
  ・地区名の表（ごみ収集日検索.html）：地区名・燃やすごみ・燃やさないごみ・資源物の曜日・カレンダー（PDF）。
  ・カレンダー（PDF。文字）：燃やすごみ・資源物の曜日と、燃やさないごみの12か月の日付（「4月 2日」…）。
  ・見くらべ：表の曜日とカレンダーの曜日が同じこと、燃やさないごみの日付が「毎月○回目の○曜日」と合うことを確かめる。
    「○回目の○曜日」が祝日の月は、カレンダーではべつの日になっている（例：五井1 の 5月は 5/5 こどもの日 → 5/12）。
    合わないのは、その月の「○回目の○曜日」が祝日のときだけであることを確かめ、moved（代わりの日 → 区分。カレンダーに「振替」と出る）に入れる。
  ・ちはら台西1〜6丁目・ちはら台南1〜6丁目は、令和8年10月から「プラスチック資源」の先行回収（毎週月曜日。祝日も。
    令和8年10月5日〜令和9年9月27日）。市のページ「プラスチック資源の先行回収特設ページ（ちはら台西・ちはら台南）」の
    リーフレット（6c83d1e7.pdf）から読み、市津2 のカレンダーに足した日程「市津2（ちはら台西・南）」にする。

フォルダ（元データ/12_千葉県/12219_市原市/<年度>年度/）に置くもの:
  ごみ収集日検索.html   … https://www.city.ichihara.lg.jp/gomi/1013246.html
  <名前>.pdf            … 表の「PDF」の欄のカレンダー（ichihara01.pdf … kamo.pdf の 21）
  6c83d1e7.pdf          … プラスチック資源の先行回収のリーフレット（https://www.city.ichihara.lg.jp/gomi/kateigomi/1014008.html）
"""
import datetime as dt
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SITE = "https://www.city.ichihara.lg.jp"
PAGE = SITE + "/gomi/1013246.html"
PLA_PAGE = SITE + "/gomi/kateigomi/1014008.html"
NEED = ["ごみ収集日検索.html"]
WD = "月火水木金土日"
PLA = "市津2（ちはら台西・南）"
PLA_TOWNS = ["ちはら台西", "ちはら台南"]
REGIONS = ["市原", "五井", "姉崎", "三和", "市津", "ちはら台西・南", "南総", "加茂"]


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    s = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", c)))
    return re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("　", " ")).strip()


def weekly(text):
    """「月曜日・水曜日・金曜日」「毎週火曜日」「月・水・金曜日」→ ["月", "水", "金"]"""
    t = nfkc(text).replace("曜日", "").replace("毎週", "")
    ws = t.split("・")
    if not ws or any(w not in WD for w in ws):
        raise ValueError(f"曜日が読めません：{text}")
    return ws


def monthly(text):
    """「毎月１回目の木曜日」→ (1, "木")"""
    m = re.fullmatch(r"毎月(\d)回目の([月火水木金土日])曜日", nfkc(text))
    if not m:
        raise ValueError(f"燃やさないごみの曜日が読めません：{text}")
    return int(m[1]), m[2]


def read_page(folder):
    """ごみ収集日検索.html → [(地区名, 燃やす曜日, (n, 曜日), 資源物曜日, カレンダー名, PDF)]"""
    t = (Path(folder) / "ごみ収集日検索.html").read_text(encoding="utf-8")
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        c = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        if len(c) != 5 or ".pdf" not in c[4]:
            continue
        pdf = re.findall(r'href="([^"]+\.pdf)"', c[4])[0]
        cal = nfkc(re.sub(r"\s*[（(]PDF.*", "", cell_text(c[4])))
        rows.append((nfkc(cell_text(c[0])).replace("〜", "～").replace("(", "（").replace(")", "）"), weekly(cell_text(c[1])), monthly(cell_text(c[2])),
                     weekly(cell_text(c[3])), cal, pdf))
    if len(rows) < 200:
        raise ValueError(f"地区名の表の行が少なすぎます（{len(rows)}）")
    return rows


def read_pdf(path, year):
    """カレンダー → (カレンダー名, 燃やす曜日, 資源物曜日, (n, 曜日), 燃やさないごみの日付の一覧)"""
    import pymupdf
    page = pymupdf.open(path)[0]
    text = nfkc(page.get_text())
    m = re.search(r"【(市原|五井|姉崎|三和|市津|南総|加茂)\s*(\d*)】", text)
    if not m:
        raise ValueError(f"{path.name}：カレンダーの名前が読めません")
    name = m[1] + m[2]
    m1 = re.search(r"資\s*源\s*物\s*燃やすごみ\s*燃やさないごみ", text)
    rs = re.findall(r"(毎週[月火水木金土]曜日|[月火水木金土]・[月火水木金土]・[月火水木金土]曜日|毎月\d回目の[月火水木金土]曜日)", text)
    if len(rs) != 3 or not m1:
        raise ValueError(f"{path.name}：曜日が読めません（{rs}）")
    shigen, moyasu, funen = weekly(rs[0]), weekly(rs[1]), monthly(rs[2])
    # 燃やさないごみの日付：左右2列に「4月 2日」…（文字がつながっていたり分かれていたりするので、行ごとにまとめて読む）
    words = [w for w in page.get_text("words") if 490 < w[1] < 700 and 60 < w[0] < 380 and not re.search(r"令和|年", w[4])]
    lines = {}
    for w in words:
        side = 0 if w[0] < 190 else 1
        lines.setdefault((round(w[1] / 4), side), []).append(w)
    dates = []
    for _, ws in sorted(lines.items()):
        s = nfkc("".join(w[4] for w in sorted(ws, key=lambda w: w[0])))
        for mon, day in re.findall(r"(\d+)月(\d+)日", s):
            mon, day = int(mon), int(day)
            dates.append(dt.date(year if mon >= 4 else year + 1, mon, day))
    dates.sort()
    if [d.month for d in dates] != [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]:
        raise ValueError(f"{path.name}：燃やさないごみの日付が12か月分読めません（{dates}）")
    return name, moyasu, shigen, funen, dates


def read_pla(folder, year):
    """プラスチック資源の先行回収のリーフレット → (曜日, 初回, 最終, 町名の一覧) / None"""
    p = Path(folder) / "6c83d1e7.pdf"
    if not p.exists():
        return None
    import pymupdf
    t = nfkc(pymupdf.open(p)[0].get_text())
    w = re.search(r"収集日\s*毎週([月火水木金土日])曜日", t)
    a = re.search(r"初回\s*令和(\d+)年(\d+)月(\d+)日", t)
    b = re.search(r"最終\s*令和(\d+)年(\d+)月(\d+)日", t)
    towns = re.findall(r"(ちはら台[西南])\s*1\s*[〜~～]\s*6\s*丁目", t)
    if not (w and a and b) or sorted(towns) != sorted(PLA_TOWNS):
        raise ValueError(f"{p.name}：先行回収の曜日・期間・地区が読めません")
    first = dt.date(int(a[1]) + 2018, int(a[2]), int(a[3]))
    last = dt.date(int(b[1]) + 2018, int(b[2]), int(b[3]))
    return w[1], first, last


def nth(d):
    return (d.day - 1) // 7 + 1


def nth_day(y, m, n, w):
    """y年m月の n 回目の w 曜日"""
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(WD.index(w) - d.weekday()) % 7)
    return d + dt.timedelta(days=7 * (n - 1))


def holidays(year):
    csv = M.holiday_csv(year)
    if not csv.exists():
        raise SystemExit(f"祝日の CSV がありません：{csv}")
    out = set()
    for line in csv.read_text(encoding="cp932", errors="replace").splitlines()[1:]:
        try:
            out.add(dt.datetime.strptime(line.split(",")[0], "%Y/%m/%d").date())
        except ValueError:
            continue
    return out


def zip_yomi():
    """郵便番号一覧の町名の読み {町名: よみ}"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "12219" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    reiwa = year - 2018
    if f"令和{reiwa}年" not in page and str(year) not in page:
        plan.problem(f"{PAGE} がまだ {year} 年度になっていないかもしれません（年度の文字が見つからない）")
    plan.add(PAGE, dest / "ごみ収集日検索.html", page.encode("utf-8"))
    for u in sorted(set(re.findall(r'href="([^"]+/pdf/[a-z0-9]+\.pdf)"', page))):
        plan.add(urljoin(PAGE, u), dest / u.split("/")[-1])
    pla = web.text(web.get(PLA_PAGE))
    for u, label in web.links(pla, PLA_PAGE):
        if "リーフレット" in label and u.endswith(".pdf"):
            plan.add(u, dest / "6c83d1e7.pdf")


def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_page(folder)
    zy = zip_yomi()
    start, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    off = (dt.date(year, 12, 31), dt.date(year + 1, 1, 3))
    schedules, rule_of = {}, {}
    hol, n_moved = holidays(year), 0
    for pdf in sorted({r[5].split("/")[-1] for r in rows}):
        name, moyasu, shigen, funen, dates = read_pdf(folder / pdf, year)
        mine = [r for r in rows if r[5].split("/")[-1] == pdf]
        if any(r[4] != name for r in mine):
            raise ValueError(f"{pdf}：表のカレンダー名と PDF の名前がちがいます（{name}）")
        if any((r[1], r[2], r[3]) != (moyasu, funen, shigen) for r in mine):
            raise ValueError(f"{name}：表の曜日とカレンダーの曜日がちがいます")
        moved = {}
        for x in dates:
            want = nth_day(x.year, x.month, funen[0], funen[1])
            if x == want:
                continue
            if want not in hol:
                raise ValueError(f"{name}：燃やさないごみの {x} が「毎月{funen[0]}回目の{funen[1]}曜日」（{want}）と合いません（{want} は祝日でない）")
            moved[x.isoformat()] = ["燃やさないごみ"]
        days = {}
        d = start
        while d <= end:
            if not (off[0] <= d <= off[1]):
                cs = []
                if WD[d.weekday()] in moyasu:
                    cs.append("燃やすごみ")
                if d in dates:
                    cs.append("燃やさないごみ")
                if WD[d.weekday()] in shigen:
                    cs.append("資源物")
                if cs:
                    days[d.isoformat()] = cs
            d += dt.timedelta(days=1)
        if any(off[0] <= x <= off[1] for x in dates):
            raise ValueError(f"{name}：燃やさないごみの日が年末年始の休みに入っています")
        rules = {"燃やすごみ": "毎週" + "・".join(moyasu) + "曜日",
                 "燃やさないごみ": f"毎月{funen[0]}回目の{funen[1]}曜日",
                 "資源物": "毎週" + "・".join(shigen) + "曜日"}
        schedules[name] = {"rules": rules, "days": days, "moved": moved}
        n_moved += len(moved)
        rule_of[name] = rules
    if len(schedules) != 21:
        raise ValueError(f"カレンダーが {len(schedules)} です（21 のはず）")
    pla = read_pla(folder, year)
    if pla:
        wd, first, last = pla
        base = schedules["市津2"]
        days = {k: list(v) for k, v in base["days"].items()}
        d = max(first, start)
        while d <= min(last, end):
            if WD[d.weekday()] == wd and not (off[0] <= d <= off[1]):
                days.setdefault(d.isoformat(), []).append("プラスチック資源")
            d += dt.timedelta(days=1)
        rules = dict(base["rules"])
        rules["プラスチック資源"] = f"毎週{wd}曜日（{first.month}月{first.day}日から）"
        schedules[PLA] = {"rules": rules, "days": dict(sorted(days.items())), "moved": dict(base["moved"])}
    areas = []
    for n, _, _, _, cal, _ in rows:
        s = cal
        if pla and any(n.startswith(t) for t in PLA_TOWNS):
            if cal != "市津2":
                raise ValueError(f"{n} が市津2 ではありません")
            s = PLA
        region = "ちはら台西・南" if s == PLA else re.sub(r"\d+$", "", cal)
        if region not in REGIONS:
            raise ValueError(f"{n}：地域が決まりません（{cal}）")
        base = re.sub(r"[（(].*", "", n)
        base = re.sub(r"\d+丁目.*", "", base)
        areas.append({"n": n, "r": region, "s": s, "y": zy.get(base) or kana.yomi(base)})
    names = [a["n"] for a in areas]
    if len(names) != len(set(names)):
        dup = sorted({x for x in names if names.count(x) > 1})
        raise ValueError(f"同じ名前の地区があります：{dup}")
    print(f"市原市：地区 {len(areas)}・カレンダー {len(schedules)}（表の曜日とカレンダーの曜日は一致。"
          f"燃やさないごみの日付は「○回目の○曜日」と一致、祝日で代わりの日になっているもの {n_moved}）")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [off[0].isoformat(), off[1].isoformat()], "tentative": False}}
