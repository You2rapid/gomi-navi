"""東京都 府中市（13206）：市の「ごみ・資源物の出し方カレンダー」（地域 A1〜D4 の16の PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

府中市の収集日は、市を16の地域（A1〜A4・B1〜B4・C1〜C4・D1〜D4）に分けた、地域ごとの年度のカレンダー（PDF、1か月1ページ）で決まる。
  ・地区：市のページ「令和○年度ごみ・資源物の出し方カレンダー」の「A1　対象地域：府中町1・2丁目、宮西町、宮町」の町名（56）。
  ・PDF は**文字のない画像**（1ページ 1790×1276 の絵）。日付のマスに、区分ごとの絵（袋・びん・かん・ペットボトル・段ボールなど）がある。
    A1 の4月のページから区分ごとの絵を切り出し（TEMPLATES。マスの中の位置）、全部のページで同じ絵を探す（正規化相互相関＋色）。
    見つかった絵の真ん中がどのマスにあるかで日付を決める。マスの線は画像の濃い線で見つけ、週は日曜はじまり。
  ・ページは4月〜3月の順（月の数字は読まない）。週の数（線の数）がその月の週の数と合うかで確かめる。
  ・祝日も収集する。年末年始（12/31〜1/3）の休みもカレンダーに入っている（カレンダーのとおりに作る）。
  ・「家庭廃食用油」（日曜日、文化センターへの持ちこみ）は収集ではないので入れない。

フォルダ（元データ/13_東京都/13206_府中市/<年度>年度/）に置くもの:
  カレンダー.html        … https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/bunbetu_calendar/gomicalendar/gomicalender.html
  カレンダー/<地域>.pdf  … 地域ごとの「【A1】収集カレンダー」PDF（A1〜D4）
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

SITE = "https://www.city.fuchu.tokyo.jp"
PAGE = SITE + "/kurashi/gomirisaikuru/bunbetu_calendar/gomicalendar/gomicalender.html"
INDEX = SITE + "/kurashi/gomirisaikuru/bunbetu_calendar/gomicalendar/index.html"
AREAS = [f"{x}{i}" for x in "ABCD" for i in range(1, 5)]
NEED = ["カレンダー.html"] + [f"カレンダー/{a}.pdf" for a in AREAS]
WD = "月火水木金土日"

# 袋の絵（燃やすごみ＝緑・燃やさないごみ＝オレンジ・容器包装プラスチック＝ピンクの袋）は、マスの中の袋の色の画素の数で見る。
# 袋の絵は、ほかの絵といっしょのマスでは小さく、1つだけのマスでは大きいので、絵の形ではくらべない。
BAGS = {"燃やす": (145, 195, 135), "燃やさない": (225, 105, 25), "プラ": (225, 150, 165)}
BAG_NEAR = 28      # 色の近さ（R・G・B のちがいの最大）
BAG_MIN = 800      # この画素の数より多ければ袋がある（小さい袋で 1500 ほど、ない日は 100 より少ない）

# ほかの区分は、絵のそばの区分の名前の文字（「びん」「かん」「段ボール」…。どのマスでも同じ大きさ）を探す。
# A1 の4月のページの、マス（4月の日付）の左上からの位置 x0, y0, x1, y1（画像の画素）→ アプリの区分
TEMPLATES = {
    "びん": (6, 145, 28, 185, 50),
    "スプレー": (6, 183, 74, 218, 92),
    "有害": (20, 189, 80, 266, 100),
    "リチウム": (6, 183, 129, 272, 151),
    "かん": (13, 208, 25, 250, 47),
    "雑誌": (1, 78, 8, 187, 32),
    "新聞": (1, 214, 9, 257, 31),
    "古布": (1, 105, 112, 150, 136),
    "紙パック": (1, 195, 105, 272, 130),
    "段ボール": (8, 106, 9, 185, 31),
    "ペット": (9, 148, 89, 250, 113),
}
SCORE = 0.70       # この値より似ていれば「ある」（ある文字はほとんど 0.85 より上・重なった絵で 0.73、ちがう文字は 0.62 より下だった）
COLOR = 40         # 色の平均のちがい（0〜255）がこれより大きければ別のもの
CATS = ["燃やす", "燃やさない", "プラ", "びん", "かん", "ペット", "有害", "スプレー", "リチウム",
        "段ボール", "新聞", "雑誌", "紙パック", "古布"]
F = 1              # 画像の大きさのままくらべる（小さい字なので）

# 地区の読み（pykakasi では読みちがえる町名。郵便番号一覧の読みで確かめた）
YOMI = {
    "府中町": "ふちゅうちょう", "本町": "ほんまち", "南町": "みなみちょう", "矢崎町": "やざきちょう", "分梅町": "ぶばいちょう",
    "天神町": "てんじんちょう", "緑町": "みどりちょう", "栄町": "さかえちょう", "浅間町": "せんげんちょう", "晴見町": "はるみちょう",
    "紅葉丘": "もみじがおか", "朝日町": "あさひちょう", "多磨町": "たまちょう", "日鋼町": "にっこうちょう", "美好町": "みよしちょう",
    "北山町": "きたやまちょう", "西原町": "にしはらちょう", "本宿町": "ほんしゅくちょう", "西府町": "にしふちょう",
    "日新町": "にっしんちょう", "小柳町": "こやなぎちょう", "八幡町": "はちまんちょう", "押立町": "おしたてちょう",
    "車返団地": "くるまがえしだんち",
}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).replace("～", "〜").strip()


# ---------------- 市のページを読む ----------------
def read_page(path, year):
    """カレンダーのページ → [(町名, 地域)]（地域の順）"""
    t = Path(path).read_text(encoding="utf-8")
    text = nfkc(html.unescape(re.sub(r"<[^>]+>", "", t)))
    reiwa = year - 2018
    if f"令和{reiwa}年度ごみ・資源物の出し方カレンダー" not in text:
        raise ValueError(f"{Path(path).name} は令和{reiwa}年度のカレンダーのページではありません")
    out = []
    for a, body in re.findall(r"([A-D][1-4])\s*対象地域:([^\n]+)", text):
        body = re.sub(r"\([ぁ-ん]+\)", "", body)                 # 「府中町(ふちゅうちょう)」の読みをのぞく
        for n in re.split(r"、(?![^()]*\))", body.strip()):
            out.append((n.strip(), a))
    if sorted({a for _, a in out}) != AREAS:
        raise ValueError(f"対象地域の地域が {sorted({a for _, a in out})}（A1〜D4 のはず）")
    return out


# ---------------- カレンダー PDF（画像）を読む ----------------
def page_img(doc, i):
    import numpy as np
    import pymupdf
    imgs = doc[i].get_images()
    if len(imgs) != 1:
        raise ValueError(f"{i + 1}ページ目の画像が {len(imgs)}（1 のはず）")
    pix = pymupdf.Pixmap(doc, imgs[0][0])
    if pix.n < 3 or pix.colorspace.n != 3:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
    return a[:, :, :3].astype(float)


def grid(a):
    """マスの線 → (横の線の y の一覧（見出しの下から）, 縦の線の x の一覧)"""
    import numpy as np
    g = a.sum(2)
    dark = (g[:, 70:a.shape[1] - 70] < 330).sum(1)
    ys = _groups([y for y in range(a.shape[0]) if dark[y] > (a.shape[1] - 140) * 0.66])
    dc = (g[int(a.shape[0] * 0.3):int(a.shape[0] * 0.9)] < 330).sum(0)
    xs = _groups([x for x in range(a.shape[1]) if dc[x] > a.shape[0] * 0.39])
    if len(xs) != 8:
        raise ValueError(f"縦の線が {len(xs)}（8 のはず）")
    # 曜日の見出しの行（高さ 40〜80）の下の線から下が、日付のマス
    head = [i for i in range(len(ys) - 1) if 40 <= ys[i + 1] - ys[i] <= 80 and ys[i] > a.shape[0] * 0.2]
    if not head:
        raise ValueError("曜日の見出しの行が見つかりません")
    del np
    return ys[head[0] + 1:], xs


def _groups(v):
    out = []
    for y in v:
        if out and y - out[-1][-1] <= 3:
            out[-1].append(y)
        else:
            out.append([y])
    return [g[0] for g in out]


def month_cells(first, ys, xs):
    """その月の日付 → マス (x0, y0, x1, y1)。週は日曜はじまり"""
    days = (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - first
    off = (first.weekday() + 1) % 7                 # 日曜=0
    weeks = (off + days.days + 6) // 7
    if len(ys) - 1 != weeks:
        raise ValueError(f"{first:%Y年%m月}：週の行が {len(ys) - 1}（{weeks} のはず。ページの順がちがう？）")
    out = {}
    for d in range(days.days):
        k = off + d
        r, c = divmod(k, 7)
        out[first + dt.timedelta(days=d)] = (xs[c], ys[r], xs[c + 1], ys[r + 1])
    return out


def down(a):
    h, w = a.shape[0] // F * F, a.shape[1] // F * F
    return a[:h, :w].reshape(h // F, F, w // F, F, -1).mean((1, 3))


def gray(a):
    import numpy as np
    return a @ np.array([0.299, 0.587, 0.114])


def find(a, tmpls):
    """ページの画像から絵を探す → [(区分, 似ている度合い, 真ん中の x, y)]"""
    import numpy as np
    d = down(a)
    g = gray(d)
    H, W = g.shape
    mh = max(t[0].shape[0] for t in tmpls.values())
    mw = max(t[0].shape[1] for t in tmpls.values())
    sh = (H + mh, W + mw)
    Fi = np.fft.rfft2(g, sh)
    S = np.pad(g, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    S2 = np.pad(g ** 2, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    out = []
    for name, (tg, tc) in tmpls.items():
        h, w = tg.shape
        tz = tg - tg.mean()
        tn = np.sqrt((tz ** 2).sum())
        num = np.fft.irfft2(Fi * np.fft.rfft2(tz[::-1, ::-1], sh), sh)[h - 1:H, w - 1:W]

        def win(S):
            return S[h:, w:] - S[:-h, w:] - S[h:, :-w] + S[:-h, :-w]
        s1, s2 = win(S), win(S2)
        var = np.maximum(s2 - s1 ** 2 / (h * w), 1e-6)
        m = num / (np.sqrt(var) * tn + 1e-6)
        while True:
            i = int(np.argmax(m))
            y, x = divmod(i, m.shape[1])
            s = m[y, x]
            if s < SCORE - 0.1:
                break
            cdiff = np.abs(d[y:y + h, x:x + w].reshape(-1, 3).mean(0) - tc).max()
            if cdiff <= COLOR:
                out.append((name, float(s), (x + w / 2) * F, (y + h / 2) * F))
            m[max(0, y - h // 2):y + h // 2 + 1, max(0, x - w // 2):x + w // 2 + 1] = -1
    return out


def load_templates(pdf, year):
    """A1 の4月のページから区分の絵を切り出す"""
    import pymupdf
    doc = pymupdf.open(pdf)
    a = page_img(doc, 0)
    ys, xs = grid(a)
    cells = month_cells(dt.date(year, 4, 1), ys, xs)
    out = {}
    for name, (day, x0, y0, x1, y1) in TEMPLATES.items():
        cx, cy = cells[dt.date(year, 4, day)][:2]
        t = down(a[cy + y0:cy + y1, cx + x0:cx + x1])
        out[name] = (gray(t), t.reshape(-1, 3).mean(0))
    return out


def bags(a, box):
    """マスの中の袋の色の画素の数 → {区分: 画素の数}"""
    import numpy as np
    x0, y0, x1, y1 = box
    c = a[y0 + 3:y1 - 3, x0 + 3:x1 - 3]
    return {k: int((np.abs(c - np.array(v)).max(2) < BAG_NEAR).sum()) for k, v in BAGS.items()}


def read_pdf(pdf, year, tmpls):
    """地域のカレンダー → ({日付: {区分}}, 決めにくかったもの（似ている度合い・袋の画素の数が境目に近い）, 日付のないマスの絵)"""
    import pymupdf
    doc = pymupdf.open(pdf)
    if len(doc) != 12:
        raise ValueError(f"{Path(pdf).name}：ページが {len(doc)}（12 のはず）")
    days, weak, stray = {}, [], []
    for i in range(12):
        y, m = (year, 4 + i) if i < 9 else (year + 1, i - 8)
        a = page_img(doc, i)
        ys, xs = grid(a)
        cells = month_cells(dt.date(y, m, 1), ys, xs)
        box = (xs[0], ys[0], xs[-1], ys[-1])
        for name, s, cx, cy in find(a[box[1]:box[3], box[0]:box[2]], tmpls):
            cx, cy = cx + box[0], cy + box[1]
            hit = [d for d, (x0, y0, x1, y1) in cells.items() if x0 <= cx < x1 and y0 <= cy < y1]
            if not hit:
                if s >= SCORE:
                    stray.append(f"{y}年{m}月 {name}（{s:.2f}）")
                continue
            if s < SCORE:
                if s >= SCORE - 0.1:
                    weak.append(f"{hit[0]} {name}（{s:.2f}）")
                continue
            days.setdefault(hit[0], set()).add(name)
        for d, b in cells.items():
            for k, n in bags(a, b).items():
                if n >= BAG_MIN:
                    days.setdefault(d, set()).add(k)
                if BAG_MIN / 4 <= n < BAG_MIN * 1.5:
                    weak.append(f"{d} {k}の袋の色 {n}")
    return days, weak, stray


# ---------------- 収集日の決まりの説明 ----------------
def say_rules(days, year):
    """例：「毎週月曜日」「2週に1回 木曜日（7〜9月は4週に1回）」"""
    first, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    yend = {dt.date(year, 12, 31) + dt.timedelta(days=i) for i in range(4)}

    def freq(cat, w, months):
        ds = [first + dt.timedelta(days=i) for i in range((last - first).days + 1)]
        ds = [d for d in ds if d.weekday() == w and d.month in months and d not in yend]
        n = sum(1 for d in ds if cat in days.get(d, ()))
        r = n / len(ds) if ds else 0
        for k, word in ((1, "毎週"), (0.75, "4週に3回"), (0.5, "2週に1回"), (0.25, "4週に1回")):
            if abs(r - k) < 0.1:
                return word
        return None if r < 0.1 else f"{n}回"
    summer, rest = {7, 8, 9}, {4, 5, 6, 10, 11, 12, 1, 2, 3}
    out = {}
    for cat in CATS:
        parts = []
        for w in range(7):
            a, b = freq(cat, w, rest), freq(cat, w, summer)
            if not a and not b:
                continue
            txt = f"{a or '収集なし'} {WD[w]}曜日"
            if a != b:
                txt += f"（7〜9月は{b or '収集なし'}）"
            parts.append(txt)
        if parts:
            out[cat] = "・".join(parts)
    return out


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    raw = web.get(PAGE)
    page = web.text(raw)
    reiwa = year - 2018
    if f"令和{reiwa}年度ごみ・資源物の出し方カレンダー" not in page:
        plan.problem(f"{PAGE} は令和{reiwa}年度ではありません（まだ出ていない？ {INDEX} を見る）")
        return
    plan.add(PAGE, dest / "カレンダー.html", raw)
    links = {}
    for u, t in web.links(page, PAGE):
        m = re.search(r"【([A-D][1-4])】収集カレンダー", t)
        if m and u.lower().endswith(".pdf"):
            links.setdefault(m[1], u)
    for a in AREAS:
        if a in links:
            plan.add(links[a], dest / "カレンダー" / f"{a}.pdf")
        else:
            plan.problem(f"{a} のカレンダーの PDF が {PAGE} にありません")


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    towns = read_page(folder / "カレンダー.html", year)
    tmpls = load_templates(folder / "カレンダー" / "A1.pdf", year)
    problems, notes = [], []
    schedules = {}
    for a in AREAS:
        days, weak, stray = read_pdf(folder / "カレンダー" / f"{a}.pdf", year, tmpls)
        notes += [f"{a} 似ている度合いが低めで数えなかった絵：{w}" for w in weak]
        problems += [f"{a} 日付のないマスに絵：{s}" for s in stray]
        # いっしょに出る組み合わせ（市の出し方一覧表）：びんの日はリチウムイオン電池と、有害ごみかスプレー缶・ライター
        for d, cs in sorted(days.items()):
            if ("びん" in cs) != ("リチウム" in cs) or ("びん" in cs) != (("有害" in cs) != ("スプレー" in cs)):
                problems.append(f"{a} {d}：びん・リチウムイオン電池・有害ごみ・スプレー缶の組み合わせがちがう（{sorted(cs)}）")
            if {"雑誌", "新聞", "段ボール"} & cs and not {"古布", "紙パック"} <= cs:
                problems.append(f"{a} {d}：紙類の日に古布・紙パックがない（{sorted(cs)}）")
            if d.weekday() == 6:              # 年末の日曜日に、かんの収集がある地域がある（カレンダーのとおり）
                notes.append(f"{a} {d}：日曜日に収集（{sorted(cs)}）")
        n = collections.Counter(c for cs in days.values() for c in cs)
        for c in CATS:
            if n[c] < 10:
                problems.append(f"{a} {c}：1年で {n[c]} 日しかない")
        schedules[a] = {"rules": say_rules(days, year),
                        "days": {d.isoformat(): [c for c in CATS if c in days[d]] for d in sorted(days)},
                        "moved": {}}
    areas = []
    for t, a in towns:
        town = re.sub(r"[\d・]+丁目.*$|\(.*\)$", "", t)
        areas.append({"n": t, "s": a, "y": YOMI.get(town) or kana.yomi(town), "d": f"地域 {a}"})
    off = sorted(d for d in (dt.date(year, 12, 31) + dt.timedelta(days=i) for i in range(4))
                 if all(d.isoformat() not in s["days"] for s in schedules.values()))
    print(f"府中市：地区 {len(areas)}・地域 {len(schedules)}・"
          f"収集日 {sum(len(s['days']) for s in schedules.values())}（地域ごとの日の合計）・メモ {len(notes)}")
    if "-v" in sys.argv:
        for s in notes:
            print("  ・", s)
    if problems:
        for p in problems[:40]:
            print("  ！", p)
        raise ValueError(f"読めないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [off[0].isoformat(), off[-1].isoformat()] if off else [], "tentative": False}}


if __name__ == "__main__":
    import json
    src = Path(__file__).resolve().parents[5] / "元データ" / "13_東京都" / "13206_府中市" / "2026年度"
    cal = make_calendar(src, 2026)
    json.dump(cal, open(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-v" else "fuchu_cal.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
