"""神奈川県 座間市（14216）：地区別の「資源物とごみの分別収集カレンダー」（5つの地区）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

座間市の収集日は5つの地区（町名のまとまり）ごとに曜日で決まる（月〜土。祝日も収集）。
  燃やすごみ・草木類 週2回、プラスチック製容器包装・ペットボトル・缶・ビン・紙・服・布・廃食用油 週1回。
  缶・ビン…の曜日のうち、毎月最後の週だけ燃えないごみ（その日は缶・ビン…はない）。
  ・カレンダー（PDF。1ページ目に12か月）は文字で読め、日付のマスの色が区分（下の COLOR。カレンダーの下の色の見本と同じ色）。
    日付の数字のすぐ左の色を見て、その日の区分にする（read_pdf）。年末年始（12/30・12/31・1/1 などの「この日は収集しません」）もカレンダーのとおり。
  ・市のページ「ごみの出し方と分け方」の「ごみ出しの日程表」（曜日の表）も読み、カレンダーの色と1日ずつ合うか確かめる（合わなければ止める）。
    合わなくてよいのは、年末年始（12/20〜1/8）と、最後の週の燃えないごみの日だけ。
  ・年末年始は、市のページ「年末年始のごみなどの収集日程」の区分ごとの「年末最終の収集日」「年始最初の収集日」とも合うか確かめる（read_year_end）。
★ 座間市のカレンダーは「10月〜翌年9月」の区切り（年度の4〜3月とちがう）。
  町田市と同じ決まり（手順書 AGENT.md の決まり D4）：令和8年度は、今のカレンダー（2026年10月〜2027年9月）の
  **2026年10月1日〜2027年3月31日だけ**を入れる（PERIODS）。4〜9月は空（もう過ぎた。古いカレンダーは市のページにない）。
"""
import datetime as dt
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.zama.kanagawa.jp"
CAL_PAGE = SITE + "/kurashi/gomi/shushu/1012440.html"
DAY_PAGE = SITE + "/kurashi/gomi/bunbetsu/1009937.html"
YE_PAGE = SITE + "/kurashi/gomi/shushu/1009436.html"
# カレンダーの PDF（市のページのリンクの名前）→ 地区（町名）。曜日の表の行と同じ町名
FILES = {"sagamigaoka.pdf": "相模が丘", "hibarigaoka.pdf": "ひばりが丘・小松原・広野台・さがみ野",
         "zama.pdf": "座間・新田宿・四ツ谷・明王・緑ケ丘・相武台・栗原", "iriya.pdf": "入谷東・入谷西・立野台",
         "higashihara.pdf": "東原・南栗原・西栗原・栗原中央"}
NEED = list(FILES) + ["出し方と分け方.html", "年末年始.html"]
PERIODS = {2026: ("2026-10-01", "2027-03-31")}
WD = "月火水木金土日"
CATS = ["もえる", "プラ", "ペット", "資源", "もえない"]
# カレンダーのマスの色（下の色の見本の色。画面に描いた色で、少しずれてよい）
COLOR = {"もえる": (0xff, 0xf5, 0x6d), "プラ": (0xf6, 0x97, 0x88), "ペット": (0x6d, 0xcf, 0xf6), "資源": (0xb9, 0xd9, 0x89),
         "もえない": (0xbc, 0xbe, 0xc0), "": (0xff, 0xff, 0xff)}
WORD = {"燃やすごみ、草木類": "もえる", "プラスチック製容器包装": "プラ", "ペットボトル": "ペット",
        "缶、ビン、紙、服、布、廃食油（毎月最終週のみ、燃えないごみ）": "資源", "無し": ""}
RULE = {"もえる": "毎週{}曜日", "プラ": "毎週{}曜日", "ペット": "毎週{}曜日", "資源": "毎週{}曜日（その月の最後の{}曜日は燃えないごみ）",
        "もえない": "毎月最後の{}曜日"}


def read_table(folder):
    """「ごみ出しの日程表」→ {地区（・でつなぐ）: {曜日: 区分}}"""
    s = (Path(folder) / "出し方と分け方.html").read_text(encoding="utf-8")
    i = s.find("ごみ出しの日程表")
    t = s[i:s.find("</table>", i)]
    rows = [[H.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            for tr in re.findall(r"<tr.*?</tr>", t, re.S)]
    if not rows or rows[0][1:] != [w + "曜日" for w in WD[:6]]:
        raise ValueError(f"「ごみ出しの日程表」の見出しが読めません：{rows[:1]}")
    out = {}
    for r in rows[1:]:
        towns = r[0].split("、")
        name = next((v for v in FILES.values() if set(v.split("・")) == set(towns)), None)
        if not name:
            raise ValueError(f"日程表の地区「{r[0]}」がカレンダーの地区と合いません")
        if any(c not in WORD for c in r[1:]):
            raise ValueError(f"日程表の「{r}」に知らない区分があります")
        out[name] = {WD[i]: WORD[c] for i, c in enumerate(r[1:]) if WORD[c]}
    if len(out) != len(FILES):
        raise ValueError(f"日程表の地区が {len(out)} です（{len(FILES)} のはず）")
    return out


def near(px):
    k = min(COLOR, key=lambda c: sum((a - b) ** 2 for a, b in zip(COLOR[c], px)))
    if sum((a - b) ** 2 for a, b in zip(COLOR[k], px)) > 30 ** 2:
        return None
    return k


def tokens(page):
    """文字のかたまり（空白で分ける。「23     24」が1つの span になっていることがあるため）→ (文字, 位置, 大きさ)"""
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                cur = []
                for ch in sp["chars"] + [{"c": " ", "bbox": None}]:
                    if ch["c"].strip():
                        cur.append(ch)
                    elif cur:
                        bb = (cur[0]["bbox"][0], min(c["bbox"][1] for c in cur), cur[-1]["bbox"][2], max(c["bbox"][3] for c in cur))
                        yield unicodedata.normalize("NFKC", "".join(c["c"] for c in cur)), bb, sp["size"]
                        cur = []


def read_pdf(path):
    """カレンダーの1ページ目 → {日付: 区分 or ""}（2026年10月〜2027年9月）"""
    import pymupdf
    page = pymupdf.open(path)[0]
    z = 2
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z))
    nums, months = [], []
    for t, (x0, y0, x1, y1), size in tokens(page):
        if not t.isdigit():
            continue
        if size > 20 and int(t) <= 12:
            months.append((int(t), x0, y0))
        elif 10 < size < 14 and int(t) <= 31:
            nums.append((int(t), x0, y0, x1, y1, size))
    if sorted(m for m, _, _ in months) != list(range(1, 13)):
        raise ValueError(f"{path.name}：月の見出しが12ではありません：{months}")
    out = {}
    for n, x0, y0, x1, y1, size in nums:
        # その日の月：見出し（月の数字）が上にあって、いちばん近いもの（同じ列）。
        # 月の見出しは、その月の表の右上（表の左はしは見出しの約 205pt 左）。同じ段の見出しは高さが 1pt ちがうことがある
        cand = [(m, mx, my) for m, mx, my in months if my < y0 and mx - 215 <= x0]
        if not cand:
            continue
        m, _, _ = max(cand, key=lambda c: (round(c[2] / 20), c[1]))
        year = 2026 if m >= 10 else 2027
        try:
            d = dt.date(year, m, n).isoformat()
        except ValueError:
            raise ValueError(f"{path.name}：{year}年{m}月{n}日はありません")
        ym = (y0 + y1) / 2
        if size < 12:   # 2つに分けたマス（「24/31」など。上の日は左上、下の日は右下）：数字の左（と上の日は上）の点で、いちばん多い色
            upper = any(sz < 12 and 5 < ny0 - y0 < 30 and abs(nx0 - x0) < 30 for _, nx0, ny0, _, _, sz in nums)
            if upper:
                pts = [(x0 - 1.5, y) for y in (y0 + 3, ym)] + [(x, y0 - 1.5) for x in (x0 + 3, (x0 + x1) / 2, x1 - 3)]
            else:
                pts = [(x0 - 1.5, y) for y in (ym, ym + 3, y1 - 3)]
        else:
            pts = [(x0 - 2.5, ym)]
        cs = [near(pix.pixel(int(x * z), int(y * z))) for x, y in pts]
        cs = [c for c in cs if c is not None]
        px = pix.pixel(int(pts[0][0] * z), int(pts[0][1] * z))
        c = max(cs, key=cs.count) if cs else None
        if c is None:
            raise ValueError(f"{path.name}：{d} のマスの色 {px} がどの区分にも近くありません")
        if d in out and out[d] != c:
            raise ValueError(f"{path.name}：{d} が2つあります")
        out[d] = c
    n_days = (dt.date(2027, 9, 30) - dt.date(2026, 10, 1)).days + 1
    if len(out) != n_days:
        raise ValueError(f"{path.name}：日付が {len(out)} 日分です（{n_days} のはず）")
    return out


YE_WORD = {"燃やすごみ・草木類": "もえる", "缶・ビン・紙・服・布・廃食用油": "資源", "ペットボトル": "ペット", "プラスチック製容器包装": "プラ",
           "燃えないごみ": "もえない"}


def read_year_end(folder, year):
    """「年末年始のごみなどの収集日程」→ {地区: {区分: (年末最終の日, 年始最初の日)}}"""
    s = (Path(folder) / "年末年始.html").read_text(encoding="utf-8")
    out = {}
    for h, t in re.findall(r"<h2[^>]*>(.*?)</h2>(.*?)(?=<h2|\Z)", s, re.S):
        towns = set(re.sub(r"<[^>]+>", "", h).strip().split("、"))
        name = next((v for v in FILES.values() if set(v.split("・")) == towns), None)
        if not name:
            continue
        out[name] = {}
        for tr in re.findall(r"<tr.*?</tr>", t, re.S)[1:]:
            c = [H.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            ds = []
            for x in c[1:3]:
                m = re.match(r"令和(\d+)年(\d+)月(\d+)日", x)
                ds.append(dt.date(int(m[1]) + 2018, int(m[2]), int(m[3])).isoformat())
            out[name][YE_WORD[c[0]]] = tuple(ds)
    if len(out) != len(FILES) or any(len(v) != len(YE_WORD) for v in out.values()):
        raise ValueError(f"年末年始のページが読めません：{out}")
    return out


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"zips": {}}
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14216" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"]).replace("ヶ", "ケ")
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ン" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    raw = web.get(CAL_PAGE)
    plan.add(CAL_PAGE, dest / "カレンダー.html", raw)
    base = SITE + "/_res/projects/default_project/_page_/001/012/440/"
    for f in FILES:
        plan.add(base + "08-09" + f, dest / f)
    plan.add(DAY_PAGE, dest / "出し方と分け方.html")
    plan.add(YE_PAGE, dest / "年末年始.html")


def make_calendar(folder, year):
    folder = Path(folder)
    if year not in PERIODS:
        raise ValueError(f"{year}年度に入れる期間が PERIODS にありません（座間市のカレンダーは10月〜翌9月。calendar.py の説明を読む）")
    p0, p1 = PERIODS[year]
    table = read_table(folder)
    ye = read_year_end(folder, year)
    zy = zip_yomi()
    schedules, areas, diffs = {}, [], []
    for f, name in FILES.items():
        cal = read_pdf(folder / f)
        week = table[name]
        days = {}
        for k, c in sorted(cal.items()):
            d = dt.date.fromisoformat(k)
            w = WD[d.weekday()]
            want = week.get(w, "")
            last = (d + dt.timedelta(days=7)).month != d.month
            if want == "資源" and last:
                want = "もえない"
            if c != want and not ("12-20" <= k[5:] or k[5:] <= "01-08"):
                diffs.append(f"{name} {k}（{w}）：カレンダー「{c}」・日程表「{want}」")
            if c and p0 <= k <= p1:
                days[k] = [c]
        rules = {}
        for c in CATS:
            ws = [w for w in WD if week.get(w) == c]
            if c == "もえない":
                ws = [w for w in WD if week.get(w) == "資源"]
            if ws:
                rules[c] = RULE[c].format("・".join(ws), "・".join(ws))
        for c, (last, first) in ye[name].items():
            got = (max(k for k, v in cal.items() if v == c and k <= f"{year}-12-31"), min(k for k, v in cal.items() if v == c and k >= f"{year + 1}-01-01"))
            if got != (last, first):
                diffs.append(f"{name} {c}：年末年始のページ {last}・{first}、カレンダー {got[0]}・{got[1]}")
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        for t in name.split("・"):
            areas.append({"n": t, "s": name, "y": zy.get(t) or kana.yomi(t)})
    if diffs:
        raise ValueError("カレンダーの色と日程表が合いません：\n  " + "\n  ".join(diffs[:30]))
    print(f"座間市：地区 {len(areas)}・日程 {len(schedules)}・期間 {p0}〜{p1}（カレンダーの色と、日程表・年末年始のページが一致）")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": ["2026-12-31", "2027-01-03"], "tentative": False}}
