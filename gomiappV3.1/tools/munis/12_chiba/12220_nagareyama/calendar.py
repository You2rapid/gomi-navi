"""千葉県 流山市（12220）：市のオープンデータ「ごみの収集曜日」（CSV。CC BY 4.0）と、地区番号ごとの「ごみ収集曜日カレンダー」（PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

流山市の収集日は、町名（地域名）ごとの曜日で決まる（オープンデータ「ごみの収集曜日」141行：燃やすごみ・容器包装プラスチック類・
燃やさないごみ・ペットボトル・有害危険ごみ）。燃やすごみ週2回、容器包装プラスチック類週1回、燃やさないごみ・ペットボトル・有害危険ごみは月2回（第1・第3 か 第2・第4）。
  ・カレンダー（PDF。地区番号 1〜34。1ページに12か月）は、日付のマスの札の色で、その日に出すごみが分かる
    （緑 #86c883＝燃やすごみ、黄 #fff450＝容器包装プラスチック類、紫 #645faa＝燃やさないごみ、水色 #6dcff6＝ペットボトル、
      オレンジ #f69679＝有害危険ごみ。札の色はカレンダーの上の凡例の色と同じ）。祝日も収集。12/31〜1/2 は「休」。
    月曜日に2日入るマス（8月の「24｜31」など）は、マスを左右に分けて小さい札が入っている（札にいちばん近い日付の札にする）。
    「24/31」と1つの数字で書いてあるカレンダーは、札をその2日両方の札にする（どちらも曜日の表との見くらべで確かめる）。
    同じ数字が2回重ねて書いてある月がある（位置が同じ数字は1つにする）。
  ・地区番号と町名：市のページ「令和8年度ごみ収集曜日カレンダー あ行（地区名）」…「わ行」の見出し（町名）と、その下のカラー印刷用の PDF。
  ・見くらべ：町名ごとに、オープンデータの曜日から作った1年分と、その町のカレンダーの札を1日ずつくらべる
    （合わなくてよいのは、カレンダーが「休」の 12/31〜1/2 だけ）。

フォルダ（元データ/12_千葉県/12220_流山市/<年度>年度/）に置くもの:
  ごみの収集曜日.csv       … https://www.city.nagareyama.chiba.jp/life/1002401/1053010/1053011.html の CSV（Shift_JIS）
  1053013.html〜1053019.html … 「令和8年度ごみ収集曜日カレンダー あ行（地区名）」〜「わ行」のページ
  <名前>.pdf               … そのページのカラー印刷用の PDF（nagareyama_gomi_c_r8_20.pdf など）
"""
import csv
import datetime as dt
import html as H
import io
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.nagareyama.chiba.jp"
INDEX = SITE + "/life/1002401/1053010/index.html"
OPEN = SITE + "/life/1002401/1053010/1053011.html"
NEED = ["ごみの収集曜日.csv"]
WD = "月火水木金土日"
CATS = ["燃やすごみ", "容器包装プラスチック類", "燃やさないごみ", "ペットボトル", "有害危険ごみ"]
LABEL = {"#86c883": "燃やすごみ", "#fff450": "容器包装プラスチック類", "#645faa": "燃やさないごみ",
         "#6dcff6": "ペットボトル", "#f69679": "有害危険ごみ"}
COL_MONTHS = [[4, 7, 10, 1], [5, 8, 11, 2], [6, 9, 12, 3]]
KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
KN = "〇一二三四五六七八九十"


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def loose(s):
    return re.sub(r"\s+", "", nfkc(s).replace("ヶ", "ケ").replace("(", "（").replace(")", "）"))


def parse_rule(text):
    """「火曜日、金曜日」→ ("w", [1, 4])、「第1、第3木曜日」→ ("n", [1, 3], 3)"""
    t = nfkc(text)
    m = re.fullmatch(r"第(\d)、第(\d)([月火水木金土日])曜日", t)
    if m:
        return ("n", (int(m[1]), int(m[2])), WD.index(m[3]))
    ws = re.findall(r"([月火水木金土日])曜日", t)
    if not ws or "、".join(w + "曜日" for w in ws) != t:
        raise ValueError(f"曜日が読めません：{text}")
    return ("w", tuple(WD.index(w) for w in ws))


def on(rule, d):
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "第" + "・第".join(str(n) for n in rule[1]) + f"{WD[rule[2]]}曜日"


def read_csv(folder):
    b = (Path(folder) / "ごみの収集曜日.csv").read_bytes()
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = b.decode("cp932")
    rows = list(csv.reader(io.StringIO(t)))
    if [nfkc(x) for x in rows[0]] != ["地域名"] + CATS:
        raise ValueError(f"ごみの収集曜日.csv の見出しがちがいます：{rows[0]}")
    out = []
    for r in rows[1:]:
        if r and r[0].strip():
            out.append((nfkc(r[0]), {c: parse_rule(v) for c, v in zip(CATS, r[1:])}))
    return out


def kan(n):
    return KN[n] if n <= 10 else "十" + KN[n - 10]


def expand(head):
    """ページの見出し「（大字）加・加一丁目～六丁目」→ ["加", "加一丁目", …]"""
    h = loose(re.sub(r"^（大字）", "", head))
    if h.startswith("東深井A") or h.startswith("東深井B"):
        return [h[:4]]
    out = []
    for part in h.split("・"):
        m = re.fullmatch(r"(\D+?)([一二三四五六七八九十\d]+)丁目[~～]([一二三四五六七八九十\d]+)丁目", part)
        if not m:
            out.append(part)
            continue
        han = m[2].isdigit()
        a = int(m[2]) if han else KANJI.get(m[2], 0)
        b = int(m[3]) if han else KANJI.get(m[3], 0)
        for k in range(a, b + 1):
            out.append(f"{m[1]}{k if han else kan(k)}丁目")
    return out


def read_pages(folder):
    """地区名のページ → [(見出し, PDF の名前)]"""
    pairs = []
    for f in sorted(Path(folder).glob("10530[1-9][0-9].html")):
        t = f.read_text(encoding="utf-8")
        body = t[t.find("ここから本文"):t.find("ご意見をお聞かせください")]
        for m in re.finditer(r"<h[2-4][^>]*>(.*?)</h[2-4]>(.*?)(?=<h[2-4]|$)", body, re.S):
            head = H.unescape(re.sub(r"<[^>]+>", "", m[1])).strip()
            pdfs = re.findall(r'href="([^"]+\.pdf)"[^>]*>\s*カラー', m[2])
            if pdfs:
                pairs.append((head, pdfs[0].split("/")[-1]))
    if len(pairs) < 60:
        raise ValueError(f"地区名のページの見出しが少なすぎます（{len(pairs)}）")
    return pairs


def read_pdf(path, year):
    """カレンダー → (地区番号, {日付: [区分]})"""
    import pymupdf
    page = pymupdf.open(path)[0]
    hx = lambda c: "#%02x%02x%02x" % tuple(int(v * 255 + .5) for v in c[:3])  # noqa: E731
    big = [w[4] for w in page.get_text("words", clip=pymupdf.Rect(0, 0, 140, 120)) if w[4].isdigit()]
    m = re.search(r"r8_(\d+)|^0?(\d+)c", path.name)
    no = big[0] if big else (m[1] or m[2])
    if big and m and (m[1] or m[2]).lstrip("0") != big[0]:
        raise ValueError(f"{path.name}：地区番号 {big[0]} がファイルの名前とちがいます")
    boxes = [(dr["rect"], LABEL[hx(dr["fill"])]) for dr in page.get_drawings()
             if dr.get("fill") and hx(dr["fill"]) in LABEL and 8 < dr["rect"].width < 38 and 8 < dr["rect"].height < 21
             and dr["rect"].y0 > 480]
    nums = []
    for w in page.get_text("words"):        # 同じ数字が2回重ねて書いてある月がある（1つにする）
        if re.fullmatch(r"\d+(/\d+)?", w[4]) and w[1] > 480 and 12 < w[3] - w[1] < 16 and not any(
                v[4] == w[4] and abs(v[0] - w[0]) < 3 and abs(v[1] - w[1]) < 3 for v in nums):
            nums.append(w)
    cell, out = [], {}
    for ci, months in enumerate(COL_MONTHS):
        x0, x1 = [(0, 290), (290, 565), (565, 842)][ci]
        col = sorted((w for w in nums if x0 <= w[0] < x1), key=lambda w: w[1])
        rows, ys = [], []           # 同じ行の数字（y が数ポイントずれていることがある）をまとめてから、左から読む
        for w in col:
            if ys and w[1] - ys[-1] < 6:
                rows[-1].append(w)
            else:
                rows.append([w])
            ys.append(w[1])
        col = [w for r in rows for w in sorted(r, key=lambda w: w[0])]
        bi, months_w = -1, []
        for w in col:
            if w[4].split("/")[0] == "1":
                bi += 1
                if bi >= 4:
                    raise ValueError(f"{path.name}：{ci + 1}列目の月が4つより多い")
                months_w.append([])
            if bi < 0:
                raise ValueError(f"{path.name}：{ci + 1}列目の1日の前に数字があります")
            months_w[bi].append(w)
        for mon, ws in zip(months, months_w):
            y = year if mon >= 4 else year + 1
            last = (dt.date(y + (mon == 12), mon % 12 + 1, 1) - dt.timedelta(days=1)).day
            got = sorted(int(x) for w in ws for x in w[4].split("/"))
            if got != list(range(1, last + 1)):
                raise ValueError(f"{path.name}：{mon}月の日付が読めません（{got}）")
            xs = {}
            for w in ws:
                days = [dt.date(y, mon, int(x)) for x in w[4].split("/")]
                if len({d.weekday() for d in days}) != 1:
                    raise ValueError(f"{path.name}：{w[4]} の曜日がそろいません")
                xs.setdefault(days[0].weekday(), []).append((w[0] + w[2]) / 2)
                cell.append((w, days))
                for d in days:
                    out[d.isoformat()] = []
            for wd, v in xs.items():
                if max(v) - min(v) > 25:
                    raise ValueError(f"{path.name}：{mon}月の{WD[wd]}曜日の日付が同じ列にありません")
        if bi != 3:
            raise ValueError(f"{path.name}：{ci + 1}列目の月が4つありません")
    n_days = (dt.date(year + 1, 3, 31) - dt.date(year, 4, 1)).days + 1
    if len(out) != n_days:
        raise ValueError(f"{path.name}：日付が {len(out)} 日分です（{n_days} のはず）")
    for r, c in boxes:
        cx = (r.x0 + r.x1) / 2
        hit = [(abs(cx - (w[0] + w[2]) / 2), days) for w, days in cell
               if w[0] - 14 <= cx <= w[2] + 14 and -4 <= r.y0 - w[3] <= 12]
        if not hit:
            raise ValueError(f"{path.name}：{c} の札（{r}）の日付がわかりません")
        days = min(hit, key=lambda h: h[0])[1]
        for d in days:          # 「24/31」のように2日が1つのマスのときは、両方の日の札（曜日の表との見くらべで確かめる）
            if c not in out[d.isoformat()]:
                out[d.isoformat()].append(c)
    return no, {k: sorted(v, key=CATS.index) for k, v in sorted(out.items())}


def zip_yomi():
    """郵便番号一覧の町名の読み {町名: よみ}"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "12220" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[loose(t)] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(OPEN))
    csvs = [u for u, label in web.links(page, OPEN) if u.endswith(".csv")]
    if not csvs:
        plan.problem(f"{OPEN} に CSV が見つかりません")
    else:
        plan.add(csvs[0], dest / "ごみの収集曜日.csv")
    idx = web.text(web.get(INDEX))
    reiwa = year - 2018
    if f"令和{reiwa}年度" not in idx:
        plan.problem(f"{INDEX} がまだ令和{reiwa}年度になっていません")
    for u, label in web.links(idx, INDEX):
        if "地区名" in label and u.endswith(".html"):
            t = web.text(web.get(u))
            plan.add(u, dest / u.split("/")[-1], t.encode("utf-8"))
            for p in re.findall(r'href="([^"]+\.pdf)"[^>]*>\s*カラー', t):
                plan.add(urljoin(u, p), dest / p.split("/")[-1])


def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_csv(folder)
    pairs = read_pages(folder)
    zy = zip_yomi()
    by_name = {loose(n): (n, r) for n, r in rows}
    pdf_of = {}
    for head, pdf in pairs:
        for nm in expand(head):
            key = next((k for k in by_name if k == nm or (nm in ("東深井A", "東深井B") and k.startswith(nm))), None)
            if key is None:
                raise ValueError(f"見出し「{head}」の「{nm}」がオープンデータの地域名にありません")
            if pdf_of.get(key, pdf) != pdf:
                raise ValueError(f"{nm} のカレンダーが2つあります（{pdf_of[key]}・{pdf}）")
            pdf_of[key] = pdf
    miss = [n for n, _ in rows if loose(n) not in pdf_of]
    if miss:
        raise ValueError(f"カレンダーのない地域名：{miss}")
    cals = {}
    for pdf in sorted(set(pdf_of.values())):
        cals[pdf] = read_pdf(folder / pdf, year)
    start, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    off = (dt.date(year, 12, 31), dt.date(year + 1, 1, 2))
    schedules, rule_of, diffs, areas = {}, {}, [], []
    for name, rule in rows:
        no, cal = cals[pdf_of[loose(name)]]
        if no in rule_of and rule_of[no] != rule:
            raise ValueError(f"地区番号 {no} の町の曜日がそろいません（{name}）")
        rule_of[no] = rule
        d = start
        while d <= end:
            k = d.isoformat()
            want = [c for c in CATS if on(rule[c], d)]
            if cal[k] != want and not (cal[k] == [] and off[0] <= d <= off[1]):
                diffs.append(f"{name}（地区番号 {no}）{k}（{WD[d.weekday()]}）：カレンダー {cal[k]}・曜日の表 {want}")
            d += dt.timedelta(days=1)
        if no not in schedules:
            schedules[no] = {"rules": {c: rule_text(rule[c]) for c in CATS},
                             "days": {k: v for k, v in cal.items() if v}, "moved": {}}
        name = name.replace("(", "（").replace(")", "）")       # 表示は全角のかっこ
        base = re.sub(r"[A-ZＡ-Ｚ]?（.*", "", name)
        base = re.sub(r"([一二三四五六七八九十]+|\d+)丁目$", "", base)
        areas.append({"n": name, "s": no, "y": zy.get(loose(base)) or kana.yomi(base)})
    if diffs:
        raise ValueError("カレンダーとオープンデータの曜日が合いません：\n  " + "\n  ".join(diffs[:30]))
    print(f"流山市：地域 {len(areas)}・地区番号 {len(schedules)}（オープンデータの曜日とカレンダーの札は 12/31〜1/2 のほか一致）")
    schedules = dict(sorted(schedules.items(), key=lambda kv: int(kv[0])))
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [off[0].isoformat(), off[1].isoformat()], "tentative": False}}
