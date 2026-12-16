"""千葉県 佐倉市（12212）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

佐倉市の収集日は、市で1つ（地区の分けはない）。
  ・「佐倉市家庭ごみの分別一覧表」（令和8年度版、PDF。新聞折込で全戸に配る）https://www.city.sakura.lg.jp/soshiki/haikibutsutaisakuka/60/5296.html
    表面の「収集方法」：もやせるごみ 毎週月・水・金曜日、うめたてごみ 毎月1・3回目の木曜日、金属類・小型家電 毎月2・4回目の木曜日、
    カン 毎月1・3・5回目の火曜日、ビン 毎月2・4回目の火曜日、その他紙製容器包装 毎週火曜日、プラスチック製容器包装 毎週木曜日。
    裏面の「ごみ収集カレンダー」：日付ごとの印（図形）。〇橙＝もやせるごみ、△黄（青いふち）＝プラ・うめたてごみ、□黄＝プラ・金属類・小型家電、
    〇黄＝プラスチックのみ、◇白（赤いふち）＝その他紙・カン、▽白（緑のふち）＝その他紙・ビン。赤い〇に斜線＝収集なし（12/29・12/31・1/1）、ピンクの□＝もやせるごみの臨時収集（12/30）。
    祝日もふだんどおり収集する（カレンダーに祝日の休みはない）。
  ・1年分の日付は、表面の曜日の決まりから作り、年末年始の休み（カレンダーの赤い印の日）を抜く。
  ・見くらべ：曜日の決まりから作った1年分と、カレンダーの印を1日ずつくらべる（合わなければ止まる）。
"""
import datetime as dt
import re
from pathlib import Path

PAGE = "https://www.city.sakura.lg.jp/soshiki/haikibutsutaisakuka/60/5296.html"
NEED = ["bunbetsu_ichiran.pdf"]
WD = "月火水木金土日"
ORDER = ["もやせるごみ", "プラスチック製容器包装", "うめたてごみ", "金属類・小型家電", "その他紙製容器包装", "カン", "ビン"]
# 区分 → ("w", [曜日]) 毎週 / ("n", [何回目], 曜日) 毎月○回目
RULES = {
    "もやせるごみ": ("w", [0, 2, 4]),
    "プラスチック製容器包装": ("w", [3]),
    "うめたてごみ": ("n", [1, 3], 3),
    "金属類・小型家電": ("n", [2, 4], 3),
    "その他紙製容器包装": ("w", [1]),
    "カン": ("n", [1, 3, 5], 1),
    "ビン": ("n", [2, 4], 1),
}
# 表面の「収集方法」の列の文（上から もやせる・うめたて・金属類・カン・ビン・その他紙・プラの順）。毎年、表面がこのとおりか確かめる
RULE_TEXT = ("月・水・金毎月1・3回目の集積所収集木曜日毎月2・4回目の集積所収集木曜日毎月1・3・5回目の集積所収集火曜日"
             "毎月2・4回目の集積所収集火曜日毎週集積所収集火曜日毎週集積所収集木曜日")

Y = (1.0, 0.95, 0.0)        # 黄
ORANGE = (0.98, 0.65, 0.1)
WHITE = (1.0, 1.0, 1.0)
RED = (0.93, 0.11, 0.14)
BLUE = (0.08, 0.46, 0.74)
GREEN = (0.0, 0.65, 0.32)
PINK = (0.94, 0.36, 0.63)  # 12/30 の「もやせるごみ」の臨時収集（ピンクの四角）
MARK = {
    "もやせる": {"もやせるごみ"},
    "プラ・うめたて": {"プラスチック製容器包装", "うめたてごみ"},
    "プラ・金属類": {"プラスチック製容器包装", "金属類・小型家電"},
    "プラのみ": {"プラスチック製容器包装"},
    "その他紙・カン": {"その他紙製容器包装", "カン"},
    "その他紙・ビン": {"その他紙製容器包装", "ビン"},
}


def rgb(c):
    return tuple(round(v, 2) for v in c) if c else None


def on(rule, d):
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "毎月" + "・".join(str(n) for n in rule[1]) + "回目の" + WD[rule[2]] + "曜日"


def mark_kind(x):
    """カレンダーの図形 → 印の種類（ほかの図形は None）"""
    r, fill, col, items = x["rect"], rgb(x.get("fill")), rgb(x.get("color")), x["items"]
    if not (9 <= r.width <= 19 and 9 <= r.height <= 19):
        return None
    kinds = {it[0] for it in items}
    if fill == ORANGE and kinds == {"c"}:
        return "もやせる"
    if fill == Y and kinds == {"c"}:
        return "プラのみ"
    if fill == Y and kinds == {"re"}:
        return "プラ・金属類"
    if fill == Y and kinds == {"l"} and len(items) == 3:
        return "プラ・うめたて"
    if fill == WHITE and kinds == {"l"} and len(items) == 3 and col == GREEN:
        return "その他紙・ビン"
    if fill == WHITE and kinds == {"l"} and len(items) == 4:
        return "その他紙・カン?"              # 白い◇（赤いふちは別の図形）
    if fill == PINK and kinds == {"re"}:
        return "もやせる"
    if fill == RED and kinds == {"c"}:
        return "休み"
    return None


def read_pdf(path, year):
    """裏面のカレンダー → ({日付: 印の種類}, 休みの日の一覧)"""
    import pymupdf
    doc = pymupdf.open(path)
    page = doc[1]
    text = re.sub(r"\s", "", doc[0].get_text())
    if RULE_TEXT not in text:
        raise ValueError(f"表面の収集方法（{RULE_TEXT}）が見つかりません。曜日が変わったかもしれません")
    if f"令和{year - 2018}年度版" not in re.sub(r"\s", "", page.get_text()):
        raise ValueError(f"裏面のカレンダーが令和{year - 2018}年度版ではありません")
    # 月の並び：上の段 4〜9月、下の段 10〜3月。列は左から約159ずつ
    months = [[4, 5, 6, 7, 8, 9], [10, 11, 12, 1, 2, 3]]
    nums = []
    for w in page.get_text("words"):
        if w[1] > 335 or w[1] < 100 or w[3] - w[1] > 14 or not re.fullmatch(r"\d{1,2}", w[4]):
            continue                                           # 月の見出しの数字（大きい字）はとばす
        cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        col, row = int((cx - 40) // 159), 0 if cy < 212 else 1
        if not (0 <= col < 6):
            continue
        mon = months[row][col]
        y = year + 1 if mon <= 3 else year
        if any(abs(cx - a) < 1 and abs(cy - b) < 1 for a, b, _ in nums):
            continue                                           # 同じ数字が2回重ねて書いてある
        try:
            nums.append((cx, cy, dt.date(y, mon, int(w[4])).isoformat()))
        except ValueError:
            raise ValueError(f"日付が読めません：{mon}月{w[4]}日")
    n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
    if len(nums) != n or len({k for _, _, k in nums}) != n:
        raise ValueError(f"日付が {len(nums)} しか読めません（{n} のはず）")
    marks, off = {}, []
    for x in page.get_drawings():
        r = x["rect"]
        if r.y0 < 100 or r.y1 > 335:
            continue
        k = mark_kind(x)
        if not k:
            continue
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        near = min(nums, key=lambda t: (t[0] - cx) ** 2 + (t[1] - cy) ** 2)
        if (near[0] - cx) ** 2 + (near[1] - cy) ** 2 > 36:
            raise ValueError(f"印（{k}、{[round(v) for v in r]}）の日付が見つかりません")
        if k == "休み":
            off.append(near[2])
            continue
        if k == "その他紙・カン?":
            k = "その他紙・カン"
        if near[2] in marks and marks[near[2]] != k:
            raise ValueError(f"{near[2]} に印が2つあります：{marks[near[2]]}・{k}")
        marks[near[2]] = k
    return marks, sorted(set(off))


def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    if f"令和{year - 2018}年度版" not in page:
        plan.problem(f"{PAGE} がまだ令和{year - 2018}年度版になっていないかもしれません")
    for u, label in web.links(page, PAGE):
        if u.endswith(".pdf") and "日本語版" in label:
            plan.add(u, dest / "bunbetsu_ichiran.pdf")
            return
    plan.problem("分別一覧表（日本語版）の PDF が見つかりません")


def make_calendar(folder, year):
    marks, off = read_pdf(Path(folder) / "bunbetsu_ichiran.pdf", year)
    if not off or any(k[5:7] not in ("12", "01") for k in off):
        raise ValueError(f"年末年始の休みが読めません：{off}")
    days, d, last = {}, dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    while d <= last:
        k = d.isoformat()
        got = [c for c in ORDER if on(RULES[c], d)] if k not in off else []
        if got:
            days[k] = got
        d += dt.timedelta(days=1)
    bad = []
    for k in sorted(set(days) | set(marks)):
        want = set(days.get(k, []))
        pdf = MARK[marks[k]] if k in marks else set()
        if want != pdf:
            bad.append(f"{k} 曜日{sorted(want)}・カレンダー{sorted(pdf)}")
    if bad:
        raise ValueError("曜日の決まりとカレンダーが合いません：" + "、".join(bad[:10]))
    print(f"佐倉市：収集日 {len(days)} 日（曜日の決まりとカレンダーの印が1日ずつ一致）。年末年始の休み {off}")
    return {"year": year,
            "schedules": {"佐倉市": {"rules": {c: rule_text(RULES[c]) for c in ORDER}, "days": days, "moved": {}}},
            "areas": [{"n": "佐倉市（全域）", "s": "佐倉市", "y": "さくらし", "d": "市内はすべて同じ日（カレンダーは市で1つ）"}],
            "yearEnd": {"off": [off[0], off[-1]], "tentative": False}}
