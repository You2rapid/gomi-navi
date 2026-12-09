"""千葉県 松戸市（12207）：市のページ「ごみ出しカレンダー」（集積所の場所ごとの12区分の地区と、区分ごとの月間カレンダー PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

松戸市の収集日は、ごみ集積所の場所ごとに12区分（A－月〜A－土、B－月〜B－土）。
  区分の名前の曜日は、不燃ごみ・有害ごみ・資源ごみの曜日。A と B は資源ごみの（1）紙類・布類と（2）ビン類・缶類の交互の順番がちがう。
  可燃ごみ 週3回（月水金か火木土）、不燃ごみ・有害ごみ 週1回、資源ごみ 週1回（紙類・布類とビン類・缶類が1週間ごとに交互）、
  リサイクルするプラスチック 週1回、その他のプラスチックなどのごみ 週1回。祝日も収集。休みは日曜日・5月3日〜5日・12月31日〜1月3日。
  ・地区は、市のページ「ごみ出しカレンダー」の区分ごとの見出し（h3「A－月」）の下の箇条書き（li）。1行を1つの地区にする（書き方は市のページのまま）。
  ・収集日は、区分ごとの「（2）月間カレンダー」（PDF。12ページ。文字で読める）の日付のマスの「可燃」「不燃」「有害」「資源-紙・布」「資源-ビン・缶」
    「リプラ」「他プラ」を読む（read_pdf）。休み（㊡）のマスには何も書いてない。
  ・見くらべ：市のページ「地区割表一覧（字名50音別）」の曜日（可燃・不燃有害・資源・リプラ・他プラ）と、区分ごとに1日ずつ合うか確かめる
    （合わなくてよいのは、日曜日・5/3〜5/5・12/31〜1/3 の休みだけ）。

フォルダ（元データ/12_千葉県/12207_松戸市/<年度>年度/）に置くもの:
  ごみ出しカレンダー.html … https://www.city.matsudo.chiba.jp/kurashi/gomi_shinyou/shuushuubi/gomikalendar.html
  地区割表一覧.html       … https://www.city.matsudo.chiba.jp/kurashi/gomi_shinyou/shuushuubi/tiiki-kijyun.html
  monthly.<年>.<a|b>_<曜日>.pdf … ページの「（2）月間カレンダー」（12個。名前は市のページのリンクのまま。a_sut・b_wen のような書き方もある）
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

SITE = "https://www.city.matsudo.chiba.jp"
PAGE = SITE + "/kurashi/gomi_shinyou/shuushuubi/gomikalendar.html"
TIIKI = SITE + "/kurashi/gomi_shinyou/shuushuubi/tiiki-kijyun.html"
NEED = ["ごみ出しカレンダー.html", "地区割表一覧.html"]
WD = "月火水木金土日"
CATS = ["可燃", "不燃", "有害", "紙布", "ビン缶", "リプラ", "他プラ"]
LABEL = {"可燃": "可燃", "不燃": "不燃", "有害": "有害", "資源-紙・布": "紙布", "資源-ビン・缶": "ビン缶", "リプラ": "リプラ", "他プラ": "他プラ"}
SCHEDS = [f"{ab}-{w}" for ab in "AB" for w in "月火水木金土"]


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def sched_name(s):
    """「A－月」「Aー土」「B-月曜日」→「A-月」"""
    m = re.fullmatch(r"([AB])\s*[-－ー―‐]\s*([月火水木金土])(?:曜日)?", nfkc(s).replace("ー", "-"))
    if not m:
        return None
    return f"{m[1]}-{m[2]}"


def cell_text(c):
    s = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", c)))
    return re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("　", " ")).strip()


def read_page(folder):
    """ごみ出しカレンダー.html → ([(区分, 地区名)], {区分: 月間カレンダーの PDF の名前})"""
    t = (Path(folder) / "ごみ出しカレンダー.html").read_text(encoding="utf-8")
    parts = re.split(r"<h3[^>]*>(.*?)</h3>", t, flags=re.S)
    rows, pdfs = [], {}
    for head, body in zip(parts[1::2], parts[2::2]):
        s = sched_name(cell_text(head))
        if not s:
            continue
        ul = re.search(r"<ul>(.*?)</ul>", body, re.S)
        for li in re.findall(r"<li>(.*?)</li>", ul[1] if ul else "", re.S):
            rows.append((s, cell_text(li)))
        m = re.search(r'href="([^"]*monthly\.[^"]+\.pdf)"', body)
        if m:
            pdfs[s] = m[1].split("/")[-1]
    if sorted({s for s, _ in rows}) != sorted(SCHEDS) or sorted(pdfs) != sorted(SCHEDS):
        raise ValueError(f"ごみ出しカレンダーのページの区分が12ではありません（地区 {sorted({s for s, _ in rows})}・PDF {sorted(pdfs)}）")
    return rows, pdfs


def read_tiiki(folder):
    """地区割表一覧.html → {区分: {区分の名前: 曜日の一覧}}（見くらべ用）"""
    t = (Path(folder) / "地区割表一覧.html").read_text(encoding="utf-8")
    out = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        c = [cell_text(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        c = c[-6:]
        if len(c) < 6 or not sched_name(c[3]):
            continue
        s = sched_name(c[3])
        rule = {"可燃": c[1], "不燃": c[2], "有害": c[2], "資源": s[-1], "リプラ": c[4], "他プラ": c[5]}
        rule = {k: [w for w in nfkc(v) if w in WD] for k, v in rule.items()}
        if s in out and out[s] != rule:
            raise ValueError(f"地区割表で、同じ区分 {s} の曜日がちがう行があります：{c}")
        out[s] = rule
    return out


def read_pdf(path, year):
    """月間カレンダー（12ページ）→ {日付: [区分]}"""
    import pymupdf
    out = {}
    doc = pymupdf.open(path)
    if len(doc) != 12:
        raise ValueError(f"{path.name}：ページが12ではありません（{len(doc)}）")
    for pi, page in enumerate(doc):
        words = page.get_text("words")
        text = nfkc(page.get_text())
        m = re.search(r"(\d{4})年\s*(\d{1,2})月", text)
        if not m:
            raise ValueError(f"{path.name} {pi + 1}ページ：年月が読めません")
        y, mon = int(m[1]), int(m[2])
        if (y, mon) != ((year, pi + 4) if pi < 9 else (year + 1, pi - 8)):
            raise ValueError(f"{path.name} {pi + 1}ページ：{y}年{mon}月（{year}年度の順番とちがう）")
        heads = {}
        for w in words:
            k = nfkc(w[4])[:1]
            if 105 < w[1] < 135 and k in "日月火水木金土" and re.search(r"(SUN|MON|TUE|WED|THU|FRI|SAT)$", w[4]):
                heads[k] = w[0]
        if len(heads) != 7:
            raise ValueError(f"{path.name} {pi + 1}ページ：曜日の見出しが7つではありません")
        nums = [(w[0], w[1], int(w[4])) for w in words if w[1] > 135 and w[3] - w[1] > 15 and w[4].isdigit()]
        last = (dt.date(y + (mon == 12), mon % 12 + 1, 1) - dt.timedelta(days=1)).day
        if sorted(n for _, _, n in nums) != list(range(1, last + 1)):
            raise ValueError(f"{path.name} {mon}月：日付の数字が1〜{last}日になっていません")
        for x0, y0, n in nums:
            d = dt.date(y, mon, n)
            col = "月火水木金土日"[d.weekday()]
            if not (heads[col] - 40 < x0 < heads[col] + 40):
                raise ValueError(f"{path.name}：{d} の曜日がカレンダーの列とちがいます")
            out[d.isoformat()] = []
        for w in words:
            lab = LABEL.get(nfkc(w[4]))
            if not lab or w[1] < 135:
                continue
            # 同じ列（日付の数字の左はしより右で、いちばん近いもの）の、上にあるいちばん近い日付
            cands = [v for v in nums if v[0] - 12 <= w[0] and v[1] <= w[1] + 2]
            if not cands:
                raise ValueError(f"{path.name} {mon}月：「{w[4]}」の日付がわかりません")
            cx = max(v[0] for v in cands)
            x0, y0, n = max((v for v in cands if v[0] == cx), key=lambda v: v[1])
            if w[1] - y0 > 66:      # 日付のないマス（月の終わりのあと）に残った札。日付がないので読まない
                print(f"  ・{path.name} {mon}月：日付のないマスの「{w[4]}」は読まない")
                continue
            out[dt.date(y, mon, n).isoformat()].append(lab)
    n_days = (dt.date(year + 1, 3, 31) - dt.date(year, 4, 1)).days + 1
    if len(out) != n_days:
        raise ValueError(f"{path.name}：日付が {len(out)} 日分です（{n_days} のはず）")
    return {k: [c for c in CATS if c in v] for k, v in sorted(out.items())}


def zip_yomi():
    """郵便番号一覧の町名の読み {町名: よみ}"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "12207" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def town_base(n):
    """「上本郷1344から1481…」「日暮の一部（825）」「松戸（常磐線西側）」→ 町名（読みのため）"""
    s = re.split(r"[0-9０-９（(【の]", nfkc(n))[0]
    return s.replace("無番地付近", "")


def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    if f"monthly.{year}." not in page:
        plan.problem(f"{PAGE} に {year}年度の月間カレンダーがまだありません")
        return
    plan.add(PAGE, dest / "ごみ出しカレンダー.html", page.encode("utf-8"))
    plan.add(TIIKI, dest / "地区割表一覧.html", web.text(web.get(TIIKI)).encode("utf-8"))
    for u in sorted(set(re.findall(r'href="([^"]*monthly\.\d{4}\.[a-z_]+\.pdf)"', page))):
        plan.add(urljoin(PAGE, u), dest / u.split("/")[-1])


def make_calendar(folder, year):
    folder = Path(folder)
    rows, pdfs = read_page(folder)
    tiiki = read_tiiki(folder)
    zy = zip_yomi()
    schedules, areas, diffs = {}, [], []
    off = {f"{year}-05-03", f"{year}-05-04", f"{year}-05-05"} | {f"{year}-12-31"} | {f"{year + 1}-01-0{i}" for i in (1, 2, 3)}
    for s in SCHEDS:
        cal = read_pdf(folder / pdfs[s], year)
        rule = tiiki.get(s)
        if not rule:
            raise ValueError(f"地区割表に {s} の行がありません")
        res = sorted({WD[dt.date.fromisoformat(k).weekday()] for k, v in cal.items() if "紙布" in v or "ビン缶" in v})
        if res != rule["資源"]:
            raise ValueError(f"{s}：資源ごみの曜日がカレンダー {res} と地区割表 {rule['資源']} でちがいます")
        last = None
        for k, v in cal.items():
            d = dt.date.fromisoformat(k)
            w = WD[d.weekday()]
            want = [c for c in CATS if w in rule["資源" if c in ("紙布", "ビン缶") else c]]
            got = v
            if "紙布" in got or "ビン缶" in got:   # 交互：前の資源ごみの日と反対のはず
                now = "紙布" if "紙布" in got else "ビン缶"
                if now == last:
                    diffs.append(f"{s} {k}：資源ごみが2回つづけて{now}")
                last = now
                want = [c for c in want if c not in ("紙布", "ビン缶") or c == now]
            if w == "日" or k in off:
                want = []
            if got != want:
                diffs.append(f"{s} {k}（{w}）：カレンダー {got}・地区割表 {want}")
        ws = lambda c: "・".join(rule[c])
        rules = {"可燃": f"毎週{ws('可燃')}曜日", "不燃": f"毎週{ws('不燃')}曜日", "有害": f"毎週{ws('有害')}曜日",
                 "紙布": f"{s[-1]}曜日（ビン類・缶類と1週間ごとに交互）", "ビン缶": f"{s[-1]}曜日（紙類・布類と1週間ごとに交互）",
                 "リプラ": f"毎週{ws('リプラ')}曜日", "他プラ": f"毎週{ws('他プラ')}曜日"}
        schedules[s] = {"rules": rules, "days": {k: v for k, v in cal.items() if v}, "moved": {}}
    if diffs:
        raise ValueError("月間カレンダーと地区割表が合いません：\n  " + "\n  ".join(diffs[:30]))
    names = set()
    for s, n in rows:
        if n in names:
            raise ValueError(f"同じ名前の地区：{n}")
        names.add(n)
        base = town_base(n)
        a = {"n": n, "s": s, "y": zy.get(base) or kana.yomi(base)}
        if NOTES.get(n):
            a["d"] = NOTES[n]
        areas.append(a)
    print(f"松戸市：地区 {len(areas)}・区分 {len(schedules)}（月間カレンダーと地区割表の曜日は、休みの日のほか一致）")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}


# 市のページの箇条書きと、月間カレンダーの「該当地区」の書き方がちがうところ（地区の説明に書く）
NOTES = {
    "上本郷1344から1481、3372から4670": "月間カレンダー（A-月曜日）の「該当地区」には、上本郷2729 もこの区分と書いてあります（市のページの A－火 の「2729を除く」）。",
}
