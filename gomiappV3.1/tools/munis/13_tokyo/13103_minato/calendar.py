"""東京都 港区（13103）：区の「ごみ・資源収集日カレンダー」（集積所の町名・丁目ごとの PDF 64枚。カレンダーの番号は1〜15）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 区のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

港区の収集日は、集積所の町名・丁目（番地で分かれるところもある）ごとに曜日で決まる。
区のページ「ごみ・資源収集日カレンダー（令和○年4月1日からの収集曜日）」に、町名・丁目ごとの PDF（64枚）がある。
PDF の左上の数字が「カレンダーの番号」（1〜15）で、同じ番号の PDF は同じカレンダー（日程）。
  ・PDF は1ページに12か月（4月〜3月）。日付のマスは区分の色でぬってあり、マスに区分の名前の文字がある
    （可燃＝黄・不燃＝水色・プラ＝オレンジ・資源＝うす緑）。1つのマスに2つの日（23/30・24/31）があるときは、上と下に半分ずつ。
  ・日付の数字のマスの色で区分を決め、マスの中の文字（「可燃」「可」「不燃」「プラ」「資源」）とも合うかを見る。
    前の月・次の月の日付は白い字なので数えない。
  ・日曜日と年末年始（12/31〜1/3）は収集しない（カレンダーのとおり）。祝日・土曜日も収集する。
  ・年末年始のお知らせのページ（「年内は12月30日（○曜日）まで、年始は1月4日（○曜日）から」）と、カレンダーの年末年始がくらべて合うかを見る。

フォルダ（元データ/13_東京都/13103_港区/<年度>年度/）に置くもの:
  カレンダー.html   … https://www.city.minato.tokyo.jp/unei/2025gomikarenda.html
  カレンダー/*.pdf  … 上のページの町名・丁目ごとの PDF（ファイルの名前は区のサイトの名前のまま）
  年末年始.html     … https://www.city.minato.tokyo.jp/seisoujigyou/r8nenmatunensi_tikibetunitteihyo.html（毎年アドレスがかわる）
"""
import collections
import datetime as dt
import html
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.minato.tokyo.jp"
PAGE = SITE + "/unei/2025gomikarenda.html"
GOMI = SITE + "/kurashi/gomi/index.html"
NEED = ["カレンダー.html"]
WD = "月火水木金土日"
# マスの色（PDF のぬりの色 R,G,B）→ 区分。台場（カレンダー15）だけ、黄が「瓶缶」・緑が「P紙」
FILL = {(1.0, 1.0, 0.0): "可燃", (0.77, 0.85, 0.94): "不燃", (1.0, 0.6, 0.2): "プラ", (0.8, 1.0, 0.8): "資源"}
FILL_DAIBA = {(1.0, 1.0, 0.0): "瓶缶", (0.77, 0.85, 0.94): "不燃", (1.0, 0.6, 0.2): "プラ", (0.8, 1.0, 0.8): "P紙"}
# マスの中の文字の頭 → 区分
HEAD = {"可": "可燃", "不": "不燃", "プ": "プラ", "資": "資源", "P": "P紙", "瓶": "瓶缶"}
CATS = ["可燃", "不燃", "プラ", "資源", "P紙", "瓶缶"]

# 地区の説明に足すこと（区の資料に書いてあること）
NOTE = {"台場1・2丁目": "可燃ごみは管路収集（管路に入れる。区の「資源とごみの分別ガイドブック」）。カレンダーに可燃ごみの日はない"}

# 地区の読み（pykakasi では読みちがえる町名。郵便番号一覧の読みで確かめた）
YOMI = {"白金": "しろかね", "白金台": "しろかねだい", "麻布狸穴町": "あざぶまみあなちょう"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).replace("～", "〜").replace("~", "〜").strip()


# ---------------- 区のページを読む ----------------
def read_page(path):
    """カレンダーのページ → [(地区名, PDF のファイルの名前)]"""
    t = Path(path).read_text(encoding="utf-8")
    out = []
    for u, s in re.findall(r'<a [^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a>', t, flags=re.S):
        s = nfkc(html.unescape(re.sub(r"<[^>]+>", "", s)))
        s = re.sub(r"\s*\(PDF[^)]*\)$", "", s).strip()
        out.append((s, u.rsplit("/", 1)[-1]))
    return out


def year_of_page(path):
    text = nfkc(html.unescape(re.sub(r"<[^>]+>", "", Path(path).read_text(encoding="utf-8"))))
    m = re.search(r"令和(\d+)年4月1日からの収集曜日", text)
    return 2018 + int(m[1]) if m else None


# ---------------- カレンダー PDF を読む ----------------
def read_pdf(pdf, year):
    """町名・丁目の PDF → (カレンダーの番号, {日付: 区分})"""
    import pymupdf
    page = pymupdf.open(pdf)[0]
    words = page.get_text("words")
    text = nfkc(page.get_text())
    if f"令和{year - 2018}年度版" not in text.replace(" ", ""):
        raise ValueError(f"{Path(pdf).name} は令和{year - 2018}年度版のカレンダーではありません")
    num = [w[4] for w in words if w[0] < 60 and w[1] < 60 and w[4].isdigit()]
    if len(num) != 1:
        raise ValueError(f"{Path(pdf).name}：左上のカレンダーの番号が読めません（{num}）")
    # ぬりの四角（日付のマス）。凡例に「P紙」があるのは台場のカレンダー
    fill = FILL_DAIBA if "P紙" in text else FILL
    rects = []
    for d in page.get_drawings():
        f = d.get("fill")
        r = d["rect"]
        k = fill.get(tuple(round(x, 2) for x in f)) if f else None
        white = f and min(f) > 0.99
        # 色のマスは1つずつのことも、同じ色が縦につづくと1本の四角のこともある
        if f and (k or white) and 12 < r.height < 400 and (30 < r.width < 36 or (white and 30 < r.width < 240)):
            rects.append((r, k))
    # 月の見出し「4 月」の位置 → 月のかたまり
    heads = []
    for i, w in enumerate(words):
        if w[4] == "月" and i and words[i - 1][4].isdigit() and words[i - 1][3] - words[i - 1][1] > 18:
            heads.append((int(words[i - 1][4]), words[i - 1][0], words[i - 1][1]))
    if sorted(m for m, _, _ in heads) != list(range(1, 13)):
        raise ValueError(f"{Path(pdf).name}：月の見出しが読めません（{sorted(m for m, _, _ in heads)}）")

    def month_of(x, y):
        c = [(m, hx, hy) for m, hx, hy in heads if hx - 15 <= x and hy < y]
        if not c:
            return None
        row = max(hy for _, _, hy in c)
        return max((t for t in c if t[2] == row), key=lambda t: t[1])[0]
    chars, nums = [], []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                run = None
                for ch in sp["chars"]:
                    c = ch["c"]
                    if c.strip():
                        chars.append((c, ch["bbox"], sp["color"], sp["size"]))
                    # 日付の数字（14pt ほど。白い字は前・次の月）。同じ span の中でつづく数字をつなぐ
                    if c.isdigit() and 9 < sp["size"] < 16:
                        if run:
                            run[0] += c
                            run[1] = (run[1][0], run[1][1], ch["bbox"][2], ch["bbox"][3])
                        else:
                            run = [c, tuple(ch["bbox"]), sp["color"]]
                            nums.append(run)
                    else:
                        run = None
    days, problems = {}, []
    for s, bb, col in nums:
        if col == 0xFFFFFF or len(s) > 2:          # 白い字（前・次の月）・「2026」などの年
            continue
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        m = month_of(bb[0], bb[1])
        if m is None:
            continue
        y = year if m >= 4 else year + 1
        try:
            d = dt.date(y, m, int(s))
        except ValueError:
            problems.append(f"{m}月{s}日がない日付")
            continue
        hit = [(r, k) for r, k in rects if r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1]
        k = min(hit, key=lambda t: t[0].width * t[0].height)[1] if hit else None
        # マスの文字：数字の右と下（同じ列のつぎの日付の数字の上まで。23/30・24/31 のマスは数字の右だけ）
        below = [b2[1] for _, b2, c2 in nums if abs(b2[0] - bb[0]) < 4 and b2[1] > bb[1] + 3]
        bottom = min([bb[3] + 16] + [t - 0.5 for t in below])
        label = "".join(c for c, cb, _, size in chars
                        if not c.isdigit() and bb[0] - 3 <= (cb[0] + cb[2]) / 2 <= bb[0] + 30
                        and bb[1] - 2 <= (cb[1] + cb[3]) / 2 <= bottom)
        want = HEAD.get(label[:1]) if label else None
        if k != want or (label and not want):
            problems.append(f"{d}：マスの色（{k}）と文字（{label}）が合いません")
            continue
        if d in days:
            problems.append(f"{d}：2回ある")
        days[d] = k
    if problems:
        raise ValueError(f"{Path(pdf).name}：" + "／".join(problems[:10]))
    n = len({(d.year, d.month) for d in days})
    if n != 12:
        raise ValueError(f"{Path(pdf).name}：日付のある月が {n}（12 のはず）")
    return num[0], {d: k for d, k in days.items() if k}


def say_rules(days, year):
    """例：「毎週月・木曜日」「第2・第4火曜日」"""
    out = {}
    first, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    yend = {dt.date(year, 12, 31) + dt.timedelta(days=i) for i in range(4)}
    allds = [first + dt.timedelta(days=i) for i in range((last - first).days + 1)]
    for cat in CATS:
        weekly, nth = [], collections.defaultdict(list)
        for w in range(7):
            ds = [d for d in allds if d.weekday() == w and d not in yend]
            hit = {d for d in ds if days.get(d) == cat}
            if not hit:
                continue
            if len(hit) >= len(ds) - 1:
                weekly.append(WD[w])
                continue
            ks = sorted({(d.day - 1) // 7 + 1 for d in hit})
            # 第○の決まりどおりか
            want = {d for d in ds if (d.day - 1) // 7 + 1 in ks}
            if len(want - hit) <= 1 and not hit - want:
                nth[tuple(ks)].append(WD[w])
            else:
                nth[("?",)].append(WD[w])
        parts = []
        if weekly:
            parts.append(f"毎週{'・'.join(weekly)}曜日")
        for ks, ws in nth.items():
            if ks == ("?",):
                parts.append(f"{'・'.join(ws)}曜日（カレンダーのとおり）")
            else:
                parts.append(f"{'・'.join(f'第{k}' for k in ks)}{'・'.join(ws)}曜日")
        if parts:
            out[cat] = "・".join(parts)
    return out


# ---------------- 区のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    raw = web.get(PAGE)
    page = web.text(raw)
    if f"令和{year - 2018}年4月1日からの収集曜日" not in page and f"令和{year - 2018}年度" not in page:
        plan.problem(f"{PAGE} は令和{year - 2018}年度ではありません（まだ出ていない？）")
        return
    plan.add(PAGE, dest / "カレンダー.html", raw)
    for u, t in web.links(page, PAGE):
        if u.lower().endswith(".pdf") and "/documents/" in u:
            plan.add(u, dest / "カレンダー" / u.rsplit("/", 1)[-1])
    # 年末年始のお知らせ（ごみ・リサイクルのページのリンク。毎年アドレスがかわる）
    top = web.text(web.get(GOMI))
    ye = [u for u, t in web.links(top, GOMI) if "年末年始ごみ収集" in t and "#" not in u]
    if ye:
        plan.add(ye[0], dest / "年末年始.html")


# ---------------- 収集日を作る ----------------
def year_end(folder, year):
    """年末年始のお知らせ → (年内の最後の日, 年始の最初の日)。その年度のものでなければ None"""
    p = Path(folder) / "年末年始.html"
    if not p.exists():
        return None
    text = nfkc(html.unescape(re.sub(r"<[^>]+>", "", p.read_text(encoding="utf-8"))))
    m = re.search(r"年内は(\d+)月(\d+)日\((.)曜日\)まで、年始は(\d+)月(\d+)日\((.)曜日\)から", text)
    if not m:
        return None
    a, b = dt.date(year, int(m[1]), int(m[2])), dt.date(year + 1, int(m[4]), int(m[5]))
    if WD[a.weekday()] != m[3] or WD[b.weekday()] != m[6]:
        return None           # 曜日が合わない：前の年度のお知らせ
    return a, b


def make_calendar(folder, year):
    folder = Path(folder)
    if year_of_page(folder / "カレンダー.html") != year:
        raise ValueError(f"カレンダー.html は令和{year - 2018}年4月からのページではありません")
    entries = [(n, f) for n, f in read_page(folder / "カレンダー.html") if (folder / "カレンダー" / f).exists()]
    if len(entries) < 50:
        raise ValueError(f"町名・丁目の PDF が {len(entries)}（64 ほどのはず）")
    schedules, areas, problems = {}, [], []
    for name, f in entries:
        no, days = read_pdf(folder / "カレンダー" / f, year)
        sd = {d.isoformat(): [k] for d, k in sorted(days.items())}
        if no in schedules:
            if schedules[no]["days"] != sd:
                problems.append(f"カレンダー{no}：{name} の PDF が同じ番号のほかの PDF とちがう")
        else:
            schedules[no] = {"rules": say_rules(days, year), "days": sd, "moved": {}}
        town = re.match(r"\D+", name)[0]
        areas.append({"n": name, "s": no, "y": YOMI.get(town) or kana.yomi(town), "d": "。".join(x for x in (f"カレンダー{no}", NOTE.get(name)) if x)})
        for d, k in days.items():
            if d.weekday() == 6:
                problems.append(f"カレンダー{no} {d}：日曜日に{k}")
    off = sorted(d for d in (dt.date(year, 12, 25) + dt.timedelta(days=i) for i in range(15))
                 if all(d.isoformat() not in s["days"] for s in schedules.values()) and d.weekday() != 6)
    ye = year_end(folder, year)
    tentative = False
    if ye:
        want = [d for d in (ye[0] + dt.timedelta(days=i) for i in range(1, (ye[1] - ye[0]).days)) if d.weekday() != 6]
        if off != want:
            problems.append(f"年末年始のお知らせ（{ye[0]}まで・{ye[1]}から）とカレンダーの休み（{off}）が合いません")
    else:
        print("  ・年末年始のお知らせがない（その年度のものでない）。カレンダーのとおりにする")
    areas.sort(key=lambda a: a["y"])
    print(f"港区：地区 {len(areas)}・カレンダー {len(schedules)}・年末年始の休み {off[0] if off else '-'}〜{off[-1] if off else '-'}"
          f"（お知らせ {'あり' if ye else 'なし'}）")
    if problems:
        for p in problems[:40]:
            print("  ！", p)
        raise ValueError(f"読めないところが {len(problems)} あります")
    return {"year": year, "schedules": dict(sorted(schedules.items(), key=lambda t: int(t[0]))), "areas": areas,
            "yearEnd": {"off": [off[0].isoformat(), off[-1].isoformat()] if off else [], "tentative": tentative}}


if __name__ == "__main__":
    import json
    src = Path(__file__).resolve().parents[5] / "元データ" / "13_東京都" / "13103_港区" / "2026年度"
    cal = make_calendar(src, 2026)
    json.dump(cal, open(sys.argv[1] if len(sys.argv) > 1 else "minato_cal.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
