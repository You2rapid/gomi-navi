"""千葉県 木更津市（12206）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

木更津市の収集日は、市内を14の「収集地区」（1〜14）に分けて決まる。
  ・「ごみ出しカレンダー」のページ https://www.city.kisarazu.lg.jp/kurashi/gomi_recycle/gominodashikata/12026.html （12026.html）
    に、収集地区ごとの町名（「祇園1・2・3・4丁目、清川1・2丁目、…」）と、地区ごとのカレンダー PDF（2026_calender_area01.pdf〜14）がある。
    収集地区は、ごみステーションの場所が基準（ページの注意）。
  ・カレンダー PDF：上の「ごみの分別と収集曜日」に区分ごとの曜日（例：燃やせるごみ 火・土曜日、燃やせないごみ 第1・3の水曜日）。
    12か月のマスは日付が文字、区分はマスの背景の色（図形）：ピンク＝燃やせるごみ、水色＝燃やせないごみ、黄＝プラスチック資源、
    緑＝びん・かん・ペットボトル、茶＝紙類、灰＝紙類（段ボール除く）・衣類。紙類の日は、マスの左半分が緑、右半分が茶か灰。
    月末の「24／31」などは1つのマスを斜めに分けてある。収集のない日は白（祝日などで休みの日は「収集なし」と書いてある）。
    マスの色は、ページを絵にして（144dpi）マスの四すみの色を読む（read_pdf）。
  ・アプリの収集日は PDF のマスの色のとおり。見くらべ：上の曜日の決まりから作った1年分とくらべ、ちがう日がすべて
    「収集なし」と書いてあるマスか、年末年始（12/31〜1/3）か、祝日に一部の区分だけ休みの日（祝日の月曜日の燃やせないごみなど。
    燃やせるごみは収集）であることを確かめる（そうでなければ止まる）。祝日は 元データ/全国/<年度>年度/syukujitsu.csv。
  ・粗大ごみ（予約制）の収集曜日も地区ごとに書いてある（地区の説明に入れる）。
"""
import datetime as dt
import html as H
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

PAGE = "https://www.city.kisarazu.lg.jp/kurashi/gomi_recycle/gominodashikata/12026.html"
N = 14
NEED = ["12026.html"] + [f"2026_calender_area{i:02d}.pdf" for i in range(1, N + 1)]
WD = "月火水木金土日"
ORDER = ["燃やせるごみ", "燃やせないごみ", "プラスチック資源", "びん・かん・ペットボトル", "紙類", "紙類・衣類"]
PALETTE = {"燃やせるごみ": (243, 133, 155), "燃やせないごみ": (32, 196, 244), "プラスチック資源": (255, 242, 0),
           "びん・かん・ペットボトル": (113, 191, 68), "紙類": (162, 85, 52), "紙類・衣類": (180, 187, 191),
           None: (255, 255, 255)}
# 「ごみの分別と収集曜日」の文の位置（行の左上、ポイント）→ 区分
LEGEND = {(166, 315): "燃やせるごみ", (212, 315): "燃やせないごみ", (257, 315): "プラスチック資源",
          (303, 315): "びん・かん・ペットボトル", (156, 779): "紙類", (212, 779): "紙類・衣類", (284, 779): "粗大ごみ"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def file_name(i, year):
    return f"{year}_calender_area{i:02d}.pdf"


def read_page(path):
    """ページ → {地区番号: [町名の書き方, …]}"""
    t = Path(path).read_text(encoding="utf-8")
    out = {}
    for n, body in re.findall(r"収集地区番号：(\d+)\s*</span></span></h2>.*?<h3>収集地区</h3>\s*<p>(.*?)</p>", t, re.S):
        towns = [nfkc(H.unescape(x)) for x in re.split(r"、|<br\s*/?>", body)]
        out[int(n)] = [x for x in towns if x]
    if sorted(out) != list(range(1, N + 1)):
        raise ValueError(f"ページの収集地区が読めません：{sorted(out)}")
    return out


def parse_rule(text):
    """「火・土曜日」「第1・3の水曜日」→ ("w", [曜日]) / ("n", [何回目], 曜日)"""
    s = nfkc(text).replace("（要予約）", "").replace("(要予約)", "")
    m = re.fullmatch(r"第([\d・]+)の([月火水木金土])曜日", s)
    if m:
        return ("n", [int(x) for x in m[1].split("・")], WD.index(m[2]))
    m = re.fullmatch(r"([月火水木金土](?:・[月火水木金土])*)曜日", s)
    if m:
        return ("w", [WD.index(x) for x in m[1].split("・")])
    raise ValueError(f"曜日が読めません：{text}")


def on(rule, d):
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "第" + "・".join(str(n) for n in rule[1]) + WD[rule[2]] + "曜日"


def nearest(rgb):
    best = min(PALETTE, key=lambda k: sum((a - b) ** 2 for a, b in zip(PALETTE[k], rgb)))
    if sum((a - b) ** 2 for a, b in zip(PALETTE[best], rgb)) > 40 ** 2:
        return "?"
    return best


def read_pdf(path, year, num):
    """地区の PDF → (区分ごとの曜日の決まり, {日付: set(区分)}, 「収集なし」の日の集合)"""
    import pymupdf
    page = pymupdf.open(path)[0]
    rules = {}
    head = None
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"]).strip()
            x0, y0 = ln["bbox"][:2]
            if y0 < 60 and x0 > 800 and re.fullmatch(r"\d{1,2}", t):
                head = int(t)
            for (ly, lx), cat in LEGEND.items():
                if abs(y0 - ly) < 4 and abs(x0 - lx) < 4:
                    rules[cat] = (t, parse_rule(t))
    if head != num:
        raise ValueError(f"{Path(path).name}：右上の収集地区の番号が {head}（{num} のはず）")
    if set(rules) != set(LEGEND.values()):
        raise ValueError(f"{Path(path).name}：収集曜日が読めません：{list(rules)}")
    if f"{year}年度版" not in page.get_text().replace(" ", ""):
        raise ValueError(f"{Path(path).name}：{year}年度版ではありません")
    ws = page.get_text("words")
    # 月の見出し（「4月」など）：数字と「月」が別の字のことがあるので、日付のマスから月を決める
    nums = []
    for w in ws:
        if w[1] < 380 or w[1] > 1310 or w[0] > 940 or not re.fullmatch(r"\d{1,2}", w[4]):
            continue
        if any(abs(w[0] - a[0]) < 1 and abs(w[1] - a[1]) < 1 and w[4] == a[4] for a in nums):
            continue                                           # 同じ数字が2回重ねて書いてある
        nums.append(w)
    # 月のブロック：横に3つ（x）・縦に4段（y）。左上から 4,5,6 / 7,8,9 / 10,11,12 / 1,2,3
    blocks = {}
    for w in nums:
        cx = (w[0] + w[2]) / 2
        col = 0 if cx < 320 else 1 if cx < 625 else 2
        cy = (w[1] + w[3]) / 2
        row = 0 if cy < 620 else 1 if cy < 860 else 2 if cy < 1100 else 3
        blocks.setdefault((row, col), []).append(w)
    pm = page.get_pixmap(dpi=144)
    sc = 2.0

    def px(x, y):
        return nearest(pm.pixel(int(x * sc), int(y * sc))[:3])

    nashi = []                                                 # 「収集なし」（となりの日とつながって1語のこともある）
    for w in ws:
        k = w[4].count("収集なし")
        if k and w[4] == "収集なし" * k:
            step = (w[2] - w[0]) / k
            nashi += [(w[0] + step * (j + 0.5), (w[1] + w[3]) / 2) for j in range(k)]
    days, off = {}, set()
    total = 0
    for (row, col), group in blocks.items():
        mon = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3][row * 3 + col]
        y = year + 1 if mon <= 3 else year
        ndays = ((dt.date(y + (mon == 12), mon % 12 + 1, 1)) - dt.date(y, mon, 1)).days
        got = sorted({int(w[4]) for w in group})
        if got != list(range(1, ndays + 1)):
            raise ValueError(f"{Path(path).name}：{mon}月の日付が読めません：{got}")
        for w in group:
            d = int(w[4])
            k = dt.date(y, mon, d).isoformat()
            small = w[3] - w[1] < 25
            if not small:
                cx = (w[0] + w[2]) / 2
                x0, y0, x1, y1 = cx - 20.5, w[1] + 3.8, cx + 20.5, w[1] + 37.6
                # 上の左右のすみだけを見る（下には「収集なし」の字がある。紙類の日は左右に分けてある）
                pts = [(x0 + 4, y0 + 4), (x1 - 4, y0 + 4)]
            else:                                              # 「24／31」：1つのマスを斜めに分けてある
                other = [o for o in group if o is not w and o[3] - o[1] < 25 and abs(o[0] - w[0]) < 20 and abs(o[1] - w[1]) < 25]
                if not other:
                    raise ValueError(f"{Path(path).name}：{k} の斜めのマスが読めません")
                up = w if w[1] < other[0][1] else other[0]
                x0, y0 = up[0] - 2.4, up[1] + 2.6
                x1, y1 = x0 + 41.1, y0 + 35
                # 斜めの線は左下から右上へ。上の三角は上の辺の左と中ほど、下の三角は下の辺の中ほどと右
                pts = [(x0 + 4, y0 + 4), (x0 + 26, y0 + 4)] if w is up else [(x0 + 16, y1 - 4), (x1 - 4, y1 - 4)]
            cats = set()
            for p in pts:                                      # すみの線（角の丸い外わく）にかからないよう、少し内側も見る
                sx = 1 if p[0] < (x0 + x1) / 2 else -1
                sy = 1 if p[1] < (y0 + y1) / 2 else -1
                vs = [px(p[0] + sx * a, p[1] + sy * b) for a in (0, 1.5, 3) for b in (0, 1.5, 3)]
                vs = [v for v in vs if v != "?"]
                if not vs:
                    raise ValueError(f"{Path(path).name}：{k} のマスの色が読めません")
                cats.add(max(set(vs), key=vs.count))                # 線のにじみに引っぱられないよう、多いほう
            cats -= {None}
            if cats:
                days[k] = cats
            elif any(x0 <= nx <= x1 and y0 <= ny <= y1 + 4 for nx, ny in nashi):
                off.add(k)
            total += 1
    n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
    if total != n:
        raise ValueError(f"{Path(path).name}：日付が {total} しか読めません（{n} のはず）")
    return rules, days, off


def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    if f"{year}年度版" not in page:
        plan.problem(f"{PAGE} がまだ {year} 年度になっていないかもしれません")
    plan.add(PAGE, dest / "12026.html", page.encode("utf-8"))
    for i in range(1, N + 1):
        name = file_name(i, year)
        for u, label in web.links(page, PAGE):
            if u.endswith(name):
                plan.add(u, dest / name)
                break
        else:
            plan.problem(f"{name} が見つかりません")


def make_calendar(folder, year):
    folder = Path(folder)
    towns = read_page(folder / "12026.html")
    import csv
    import io
    hol = set()
    for row in csv.reader(io.StringIO(M.holiday_csv(year).read_bytes().decode("cp932"))):
        m = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", row[0] if row else "")
        if m:
            hol.add(dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat())
    schedules, areas, offs, part = {}, [], set(), set()
    for i in range(1, N + 1):
        rules, days, off = read_pdf(folder / file_name(i, year), year, i)
        want, d, last = {}, dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
        while d <= last:
            got = {c for c in ORDER if on(rules[c][1], d)}
            if got:
                want[d.isoformat()] = got
            d += dt.timedelta(days=1)
        bad = []
        for k in sorted(set(want) | set(days)):
            a, b = want.get(k, set()), days.get(k, set())
            if a == b:
                continue
            ye = k[5:] in ("12-31", "01-01", "01-02", "01-03")
            if not b and (k in off or ye):
                continue                                       # 「収集なし」・年末年始
            if b and b < a and k in hol:
                part.add(k)
                continue                                       # 祝日に一部の区分だけ休み（燃やせるごみは収集）
            bad.append(f"{k} 曜日{sorted(a)}・カレンダー{sorted(b)}")
        if bad:
            raise ValueError(f"収集地区{i}：曜日の決まりとカレンダーが合いません：" + "、".join(bad[:10]))
        offs |= {k for k in want if k not in days}
        s = str(i)
        schedules[s] = {"rules": {c: rule_text(rules[c][1]) for c in ORDER},
                        "days": {k: [c for c in ORDER if c in v] for k, v in sorted(days.items())}, "moved": {}}
        sodai = rule_text(rules["粗大ごみ"][1])
        for t in towns[i]:
            base = re.split(r"[\d（(]|住居表示外", t)[0]
            areas.append({"n": t, "s": s, "y": kana.yomi(base),
                          "d": f"収集地区{i}。粗大ごみ（予約制）の収集は{sodai}"})
    ye = sorted(k for k in offs if k[5:] in ("12-29", "12-30", "12-31", "01-01", "01-02", "01-03"))
    print(f"木更津市：収集地区 {N}・地区（町名）{len(areas)}（カレンダーの色と曜日の決まりが、収集なしの日・年末年始・祝日のほか一致）。"
          f"休みの日 {sorted(offs)}、祝日で一部の区分だけ休みの日 {sorted(part)}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [ye[0], ye[-1]] if ye else [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
