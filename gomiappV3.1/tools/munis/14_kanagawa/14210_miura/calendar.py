"""神奈川県 三浦市（14210）：「ごみと資源の分別収集カレンダー」（三崎・南下浦・初声・南下浦・初声の4地区）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

三浦市の収集日は地区ごとに曜日で決まる（月〜金。祝日も収集）。曜日（RULES）は冊子「ごみと資源物の分け方・出し方」の
「収集日一覧表」（P45-P46.pdf の3ページ目。初声地区と南下浦・初声地区は同じ列）のとおり。
  ・カレンダーは1月〜12月の区切りで、半年ごとの PDF（R8_<地区>_1-6.pdf・R8_<地区>_7-12.pdf）と、令和9年1〜3月の PDF（R9_<地区>_1-3.pdf）。
  ・R8 の PDF は図形（ベクトル）で、日付のマスが区分の色でぬってある（上半分・下半分）。この色（COLOR）を1日ずつ読み、
    RULES から作った日と合うことを確かめる（ちがってよいのは年末年始 12/29〜1/3 だけ。年末年始はカレンダーのとおり）。
  ・R9（2027年1〜3月）の PDF は白黒の画像で色がないので、RULES から作り、1月1日（「収集はありません」）を休みにする。
    画像は目で見て RULES と同じことを確かめた（README）。
"""
import datetime as dt
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))

SITE = "https://www.city.miura.kanagawa.jp"
PAGE = SITE + "/soshiki/haikibutsutaisakuka/gomi_katei/3007.html"
PDF = SITE + "/material/files/group/39/"
AREAS = {"三崎地区": "misaki", "南下浦地区": "minamisitaura", "初声地区": "hasse", "南下浦・初声地区": "minamihasse"}
YOMI = {"三崎地区": "みさきちく", "南下浦地区": "みなみしたうらちく", "初声地区": "はっせちく", "南下浦・初声地区": "みなみしたうら・はっせちく"}
NEED = ["P45-P46.pdf"] + [f"R8_{s}_{h}.pdf" for s in AREAS.values() for h in ("1-6", "7-12")] + [f"R9_{s}_1-3.pdf" for s in AREAS.values()]
CATS = ["もえる", "びん", "紙", "プラ", "ペット", "枝", "不燃", "古着"]
WD = "月火水木金土日"
# 収集日一覧表（曜日, 第何週（None は毎週））
_HASSE = {"もえる": ("月木", None), "びん": ("火", None), "紙": ("火", None), "プラ": ("水", None), "古着": ("水", (2, 4)),
          "枝": ("金", (1, 3, 5)), "不燃": ("金", (2, 4)), "ペット": ("金", None)}
RULES = {
    "三崎地区": {"びん": ("月", None), "紙": ("月", None), "もえる": ("火金", None), "枝": ("水", (1, 3, 5)), "不燃": ("水", (2, 4)),
              "古着": ("水", (1, 3)), "プラ": ("木", None), "ペット": ("木", None)},
    "南下浦地区": {"もえる": ("月木", None), "プラ": ("火", None), "ペット": ("火", None), "びん": ("水", None), "古着": ("水", (2, 4)),
               "枝": ("金", (1, 3, 5)), "不燃": ("金", (2, 4)), "紙": ("金", None)},
    "初声地区": _HASSE,
    "南下浦・初声地区": _HASSE,
}
# カレンダーのマスの色（区分の見出しの色と同じ）
COLOR = {"#f2f09b": "びん", "#bab395": "紙", "#e3c1dc": "もえる", "#ece94e": "枝", "#f79147": "古着", "#82c44c": "不燃",
         "#7ccfd8": "プラ", "#80aad7": "ペット"}


def hexc(f):
    return "#%02x%02x%02x" % tuple(round(x * 255) for x in f[:3])


def cat_of(f):
    """ぬりの色 → 区分（地区の PDF ごとに少しずつ色がちがうので、いちばん近い色。はなれていれば None）"""
    rgb = [round(x * 255) for x in f[:3]]
    best = min(COLOR, key=lambda k: max(abs(int(k[i * 2 + 1:i * 2 + 3], 16) - rgb[i]) for i in range(3)))
    return COLOR[best] if max(abs(int(best[i * 2 + 1:i * 2 + 3], 16) - rgb[i]) for i in range(3)) <= 8 else None


def is_line(f):
    return max(f[:3]) < 0.2   # マスの線（黒に近い色）


def read_pdf(path, year, months):
    """ベクトルのカレンダー（6か月）→ {日付: set(区分)}"""
    page = pymupdf.open(path)[0]
    H, V, fills = [], [], []
    rot = page.rotation_matrix   # 7-12 の PDF はページが180度まわしてある。図形の位置を見た目の位置にする
    for g in page.get_drawings():
        r, f = g["rect"] * rot, g.get("fill")
        if not f:
            continue
        if is_line(f) and r.height < 1.5 and r.width > 300:
            H.append((r.x0, r.y0))
        elif is_line(f) and r.width < 1.5 and r.height > 150:
            V.append((r.x0, r.y0, r.y1))
        elif 45 < r.width < 52 and 15 < r.height < 40 and cat_of(f):
            fills.append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, cat_of(f)))
    # 月のかたまり：縦線の上下の位置で6つ（左の列の上から下、右の列の上から下）
    blocks = {}
    for x, y0, y1 in V:
        key = (0 if x < page.rect.width / 2 else 1, round(y0 / 20))
        blocks.setdefault(key, []).append((x, y0, y1))
    blocks = {k: v for k, v in blocks.items() if len({round(x) for x, _, _ in v}) >= 8}   # マスの縦線が8本以上あるものだけ
    if len(blocks) != 6:
        raise ValueError(f"{path.name}：月のかたまりが {len(blocks)} です（6 のはず）")
    out = {}
    for k, key in enumerate(sorted(blocks)):
        y, m = months[k]
        xs = sorted({round(x, 0) for x, _, _ in blocks[key]})
        cols = next(xs[i:i + 8] for i in range(len(xs) - 7) if all(45 < xs[i + j + 1] - xs[i + j] < 52 for j in range(7)))
        top = min(v[1] for v in blocks[key]); bot = max(v[2] for v in blocks[key])
        ys = []
        for hy in sorted(hy for hx, hy in H if abs(hx - cols[0]) < 25 and top - 2 <= hy <= bot + 2):
            if not ys or hy - ys[-1] > 1.5:
                ys.append(hy)
        if ys[1] - ys[0] < 25:   # 上に曜日の見出しの行（高さ18）がある版
            ys = ys[1:]
        first = (dt.date(y, m, 1).weekday() + 1) % 7
        n = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
        for day in range(1, n + 1):
            out.setdefault(dt.date(y, m, day).isoformat(), set())
        for fx, fy, cat in fills:
            if not (cols[0] < fx < cols[7] and ys[0] < fy < ys[-1]):
                continue
            ci = next(i for i in range(7) if cols[i] < fx < cols[i + 1])
            ri = next(i for i in range(len(ys) - 1) if ys[i] < fy < ys[i + 1])
            # 1日が土曜の月（2026年8月）は、1日を最初の行の土曜のマスに8日といっしょに入れて、最初の行を2日（日曜）から始めている
            day = ri * 7 + ci + 2 if first == 6 else ri * 7 + ci - first + 1
            if not 1 <= day <= n:
                raise ValueError(f"{path.name} {m}月：色のマス（{ri}行 {ci}列）が日付になりません")
            out[dt.date(y, m, day).isoformat()].add(cat)
    return out


def by_rule(name, d):
    if (d.month, d.day) in ((12, 31), (1, 1), (1, 2), (1, 3)):
        return []
    return sorted((c for c, (wds, nth) in RULES[name].items()
                   if WD[d.weekday()] in wds and (not nth or (d.day - 1) // 7 + 1 in nth)), key=CATS.index)


def download(year, dest, web, plan):
    for f in NEED:
        plan.add(PDF + f, dest / f)


def make_calendar(folder, year):
    folder = Path(folder)
    if year != 2026:
        raise ValueError("三浦市のカレンダーのファイル名（R8・R9）は2026年度用。新しい年度にあわせて直す")
    schedules, areas = {}, []
    for name, slug in AREAS.items():
        cal = {}
        cal.update({k: v for k, v in read_pdf(folder / f"R8_{slug}_1-6.pdf", year, [(year, m) for m in range(1, 7)]).items() if k >= f"{year}-04-01"})
        cal.update(read_pdf(folder / f"R8_{slug}_7-12.pdf", year, [(year, m) for m in range(7, 13)]))
        diff = []
        for iso, got in sorted(cal.items()):
            want = by_rule(name, dt.date.fromisoformat(iso))
            if set(want) != got:
                diff.append((iso, want, sorted(got, key=CATS.index)))
        bad = [x for x in diff if not f"{year}-12-29" <= x[0]]
        if bad:
            raise ValueError(f"{name}：カレンダーの色と収集日一覧表が合わない日があります {bad}")
        for x in diff:
            print(f"  {name} 年末：{x[0]} 一覧表 {x[1]} → カレンダー {x[2]}")
        days = {k: sorted(v, key=CATS.index) for k, v in cal.items() if v}
        d = dt.date(year + 1, 1, 1)
        while d <= dt.date(year + 1, 3, 31):   # 2027年1〜3月（白黒の画像）は一覧表の曜日から。1/1〜1/3 は休み
            cs = by_rule(name, d)
            if cs:
                days[d.isoformat()] = cs
            d += dt.timedelta(days=1)
        rules = {}
        for c in CATS:
            wds, nth = RULES[name][c]
            w = "・".join(wds)
            rules[c] = f"第{'・'.join(map(str, nth))}{w}曜日" if nth else f"毎週{w}曜日"
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": YOMI[name]})
        print(f"三浦市 {name}：{len(days)}日（2026年4〜12月はカレンダーの色と1日ずつ合う）")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
