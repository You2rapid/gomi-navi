"""千葉県 市川市（12203）：市のページ「令和8年度版 市川市ごみ収集日カレンダー」（対象地区［1］〜［6］のカレンダー PDF と、地区名ごとの曜日の表）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市川市の収集日は、町名ごとに対象地区［1］〜［6］のどれかで決まる（町名と地区は、ページの「地区別一覧」と、五十音の行ごとの「地区名」の表）。
  燃やすごみ 週3回、燃やさないごみ・有害ごみ・ビン・カン・剪定枝・小型充電式電池類 週1回（同じ日）、
  プラスチック製容器包装・ペットボトル 週1回（同じ日）、紙類・布類 週1回。祝日も収集。
  ・カレンダー（PDF の1ページ目。12か月）は、日付の数字の下の帯の色で、その日に出すごみが分かる
    （緑 #cce7d3＝燃やすごみ、うす紫 #c7c8e5＝プラスチック製容器包装・ペットボトル、黄 #ffeda9＝紙類・布類、
      ピンク #fad5e5＝燃やさないごみ・有害ごみ・ビン・カン・剪定枝・小型充電式電池類、白＝収集なし（12/31〜1/2 の「休」））。
    帯の色は、カレンダーの上の凡例の見出しの色と同じ。月の見出しと曜日は文字でないので、日付の数字の並び（左上の列から 4・7・10・1月、
    まん中の列 5・8・11・2月、右の列 6・9・12・3月）で月を決め、同じ曜日の数字が同じ横の位置にあることを確かめる。
  ・見くらべ：表の町名ごとの曜日（燃やすごみ／燃やさないごみ…／プラスチック…／紙類・布類）と、カレンダーの帯の色が1日ずつ合うか確かめる
    （合わなくてよいのは、カレンダーが白い 12/31〜1/2 だけ）。

フォルダ（元データ/12_千葉県/12203_市川市/<年度>年度/）に置くもの:
  ごみ収集日カレンダー.html … 「令和8年度版 市川市ごみ収集日カレンダー」 https://www.city.ichikawa.lg.jp/page/3716.html
                              （毎年のページの番号は、「（外国語版）市川市ごみ収集日カレンダー…」 https://www.city.ichikawa.lg.jp/page/1373.html の「令和○年度版はこちら」から）
  <番号>.pdf                 … ページの「地区別一覧」の［1］〜［6］の PDF（令和8年度は 44500〜44503・44505・44506）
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

SITE = "https://www.city.ichikawa.lg.jp"
INDEX = SITE + "/page/1373.html"
PAGE = SITE + "/page/3716.html"
NEED = ["ごみ収集日カレンダー.html"]
WD = "月火水木金土日"
CATS = ["燃やす", "燃やさない", "プラ", "紙布"]
BAND = {"#cce7d3": "燃やす", "#fad5e5": "燃やさない", "#c7c8e5": "プラ", "#ffeda9": "紙布", "#ffffff": None}
# PDF の列ごとの月の順番（左・まん中・右）
COL_MONTHS = [[4, 7, 10, 1], [5, 8, 11, 2], [6, 9, 12, 3]]


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    s = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", c)))
    return re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("　", " ").replace("​", "")).strip()


def days_of(text):
    """「月曜・水曜・金曜」→ ["月", "水", "金"]"""
    ws = re.findall(r"([月火水木金土日])曜", text)
    if not ws:
        raise ValueError(f"曜日が読めません：{text}")
    return ws


def read_page(folder):
    """ごみ収集日カレンダー.html → (地区 [(番号, 町名の一覧, PDF)], 町名の行 [(町名, {区分: 曜日の一覧})])"""
    t = (Path(folder) / "ごみ収集日カレンダー.html").read_text(encoding="utf-8")
    tabs = re.findall(r"<table.*?</table>", t, re.S)
    districts, towns = [], []
    for tb in tabs:
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            c = [cell_text(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            pdf = re.findall(r'href="([^"]*attachment/\d+\.pdf)"', tr)
            if len(c) == 2 and re.fullmatch(r"[［\[]\s*(\d)\s*[］\]]", c[0]):
                no = int(re.sub(r"\D", "", c[0]))
                names = re.sub(r"\s*\[PDFファイル.*", "", c[1]).split("・")
                districts.append((no, [nfkc(x) for x in names], pdf[0]))
            elif len(c) >= 5 and pdf and "曜" in c[-1]:
                c = c[-5:]
                name = nfkc(re.sub(r"\s*\[PDFファイル.*", "", c[0]))
                towns.append((name, {"燃やす": days_of(c[1]), "燃やさない": days_of(c[2]), "プラ": days_of(c[3]), "紙布": days_of(c[4])}))
    if sorted(n for n, _, _ in districts) != [1, 2, 3, 4, 5, 6]:
        raise ValueError(f"地区別一覧の［1］〜［6］が読めません（{[n for n, _, _ in districts]}）")
    if len(towns) < 70:
        raise ValueError(f"地区名の表の行が少なすぎます（{len(towns)}）")
    return districts, towns


def town_parts(name):
    """表の町名「新田1・5丁目」→ 地区別一覧の書き方 ["新田1丁目", "新田5丁目"]"""
    m = re.fullmatch(r"(\D+?)([\d・]+)丁目", name)
    if not m:
        return [name]
    return [f"{m[1]}{k}丁目" for k in m[2].split("・")]


def read_pdf(path, year):
    """カレンダー → {日付: [区分]}（1ページ目）"""
    import pymupdf
    doc = pymupdf.open(path)
    page = doc[0]
    hx = lambda c: "#%02x%02x%02x" % tuple(int(v * 255 + .5) for v in c[:3])  # noqa: E731
    bands = [(dr["rect"], hx(dr["fill"])) for dr in page.get_drawings()
             if dr.get("fill") and 30 < dr["rect"].width < 45 and 10 < dr["rect"].height < 16 and dr["rect"].y0 > 160]
    nums = [w for w in page.get_text("words") if w[4].isdigit() and w[3] - w[1] > 18 and w[1] > 180]
    W = page.rect.width
    out = {}
    for ci, months in enumerate(COL_MONTHS):
        col = sorted((w for w in nums if ci * W / 3 <= (w[0] + w[2]) / 2 < (ci + 1) * W / 3), key=lambda w: (round(w[1]), w[0]))
        bi, expect, xs = -1, None, {}
        for w in col:
            n = int(w[4])
            if n == 1:
                bi += 1
                if bi >= 4:
                    raise ValueError(f"{path.name}：{ci + 1}列目の月が4つより多い")
                mon = months[bi]
                y = year if mon >= 4 else year + 1
                last = (dt.date(y + (mon == 12), mon % 12 + 1, 1) - dt.timedelta(days=1)).day
                expect, xs = 1, {}
            if n != expect:
                raise ValueError(f"{path.name}：{mon}月の日付の並びが読めません（{expect} のはずが {n}）")
            expect = n + 1 if n < last else None
            d = dt.date(y, mon, n)
            cx = (w[0] + w[2]) / 2
            xs.setdefault(d.weekday(), []).append(cx)
            if max(xs[d.weekday()]) - min(xs[d.weekday()]) > 6:
                raise ValueError(f"{path.name}：{d} の曜日がカレンダーの列とちがいます")
            band = [b for r, b in bands if r.x0 - 3 <= cx <= r.x1 + 3 and w[3] - 10 <= r.y0 <= w[3] + 5]
            if not band:            # 帯がない（日曜日）＝収集なし。表の曜日と見くらべるので、読みちがえれば見くらべで止まる
                band = ["#ffffff"]
            if len(band) > 1 and band[-1] == "#ffffff":   # 「休」の日は、帯の上に白いマスを重ねてある（あとに描いたものが見える）
                band = band[-1:]
            if len(band) != 1 or band[0] not in BAND:
                raise ValueError(f"{path.name}：{d} の帯の色が読めません（{band}）")
            out[d.isoformat()] = [BAND[band[0]]] if BAND[band[0]] else []
        if bi != 3:
            raise ValueError(f"{path.name}：{ci + 1}列目の月が4つありません")
    n_days = (dt.date(year + 1, 3, 31) - dt.date(year, 4, 1)).days + 1
    if len(out) != n_days:
        raise ValueError(f"{path.name}：日付が {len(out)} 日分です（{n_days} のはず）")
    return dict(sorted(out.items()))


def zip_yomi():
    """郵便番号一覧の町名の読み {町名: よみ}"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "12203" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    idx = web.text(web.get(INDEX))
    reiwa = year - 2018
    found = [u for u, label in web.links(idx, INDEX) if f"令和{reiwa}年度版" in label]
    if not found:
        plan.problem(f"{INDEX} に「令和{reiwa}年度版はこちら」がまだありません")
        return
    page = web.text(web.get(found[0]))
    plan.add(found[0], dest / "ごみ収集日カレンダー.html", page.encode("utf-8"))
    i = page.find("地区別一覧")
    for u in re.findall(r'href="([^"]*attachment/\d+\.pdf)"', page[i:page.find("</table>", i)]):
        plan.add(urljoin(found[0], u), dest / u.split("/")[-1])


def make_calendar(folder, year):
    folder = Path(folder)
    districts, towns = read_page(folder)
    zy = zip_yomi()
    schedules, areas, diffs = {}, [], []
    which, drule = {}, {}
    for no, names, pdf in sorted(districts):
        for nm in names:
            which[nm] = no
        cal = read_pdf(folder / pdf.split("/")[-1], year)
        mine = [r for n, r in towns if all(which.get(p) == no for p in town_parts(n)) or which.get(n) == no]
        if not mine or any(r != mine[0] for r in mine):
            raise ValueError(f"［{no}］の町の曜日が1つにそろいません")
        rule = drule[no] = mine[0]
        for k, v in cal.items():
            d = dt.date.fromisoformat(k)
            want = [c for c in CATS if WD[d.weekday()] in rule[c]]
            if v != want and not (v == [] and (f"{year}-12-31" <= k <= f"{year + 1}-01-02")):
                diffs.append(f"［{no}］{k}（{WD[d.weekday()]}）：カレンダー {v}・表 {want}")
        rules = {c: "毎週" + "・".join(rule[c]) + "曜日" for c in CATS}
        schedules[str(no)] = {"rules": rules, "days": {k: v for k, v in cal.items() if v}, "moved": {}}
    if diffs:
        raise ValueError("カレンダーと地区名の表が合いません：\n  " + "\n  ".join(diffs[:30]))
    for name, rule in towns:
        nos = {which.get(p) for p in town_parts(name)}
        if len(nos) != 1 or None in nos:
            raise ValueError(f"{name} が地区別一覧にありません")
        no = nos.pop()
        if rule != drule[no]:
            raise ValueError(f"{name} の曜日が［{no}］とちがいます")
        base = re.sub(r"[\d・]+丁目$", "", name)
        areas.append({"n": name, "s": str(no), "y": zy.get(base) or kana.yomi(base)})
    names = [a["n"] for a in areas]
    if len(names) != len(set(names)):
        raise ValueError("同じ名前の町があります")
    listed = {n for _, ns, _ in districts for n in ns}
    used = {p for n in names for p in town_parts(n)}
    if listed != used:
        raise ValueError(f"地区別一覧と地区名の表の町がちがいます：{sorted(listed ^ used)}")
    print(f"市川市：地区（町名）{len(areas)}・対象地区 {len(schedules)}（カレンダーの帯の色と表の曜日は 12/31〜1/2 のほか一致）")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-02"], "tentative": False}}
