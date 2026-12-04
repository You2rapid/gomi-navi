"""山口県 上関町（35341）：地区ごとの「ごみ収集カレンダー」（令和8年度、PDF 6件。画像）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

町のサイトのつくり（令和8年度）:
  「ごみ」 https://www.town.kaminoseki.lg.jp/ごみ.html の「ごみカレンダー」の表に、年度ごとの地区のカレンダー（PDF）6件
  （1.上関・戸津・中の浦地区、2.蒲井・四代地区、3.白井田地区、4.室津地区、5.祝島地区、6.八島地区）と「ごみ分別裏カレンダー」がある。

PDF の形（1ページ。A4 横の画像 3507×2480。文字は取り出せない）:
  下に 4月〜3月のカレンダー（6か月×2段）。日付の数字のマスが、区分の色でぬってある（カレンダーの見方のとおり）：
    黄の帯＝燃えるごみ、緑の四角＝空缶・金属類、青の四角＝リサイクルビン、赤の丸（ぬり）＝ガラス・灰類、ピンク＝古紙・紙パック。
    祝島地区は、黄＝燃えるごみ、赤い丸のわく＝古紙・紙パック、青い四角のわく＝小型家電（空缶・金属類・ビン・ガラスは「随時収集」）。
    八島地区は、黄のわく＝燃えるごみ、ピンクの丸＝古紙・紙パック（空缶・金属類・ビン・ガラスは「年1回収集」で、日はカレンダーにない）。
    白井田地区は、黄＝燃えるごみ、ピンク＝古紙・紙パック（空缶・金属類・ビン・ガラスは「随時収集」）。
  月の見出しの曜日の行の「日」（赤い字）の位置から、6か月ぶんの列と段の位置を決め（6つが同じ間かくでならぶところ）、マスのまん中のまわりの色の点の数で読む。
  6週目の日（「24/31」など）は、5段目のマスに2つの日が入る。マスの色は2日とも同じ（令和8年度は 8/24・8/31 の月曜日だけ。どの地区も2日とも収集）。
  読んだ日の数を表示するので、画像と見くらべる。

フォルダ（元データ/35_山口県/35341_上関町/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー_1_上関・戸津・中の浦.pdf … カレンダー_6_八島.pdf
"""
import collections
import datetime as dt
from collections import deque
from pathlib import Path

import numpy as np
import pymupdf

PAGE = "https://www.town.kaminoseki.lg.jp/%e3%81%94%e3%81%bf.html"
# (ファイル名, ページのリンクの番号, 地区の名前, 読み, 地区の説明)
AREAS = [
    ("1_上関・戸津・中の浦", "1.", "上関・戸津・中ノ浦地区", "かみのせき・とつ・なかのうらちく", "出す時刻：4〜10月は午前7時30分まで、11〜3月は午前8時まで"),
    ("2_蒲井・四代", "2.", "蒲井・四代地区", "かまい・しだいちく", "出す時刻：4〜10月は午前7時30分まで、11〜3月は午前8時まで"),
    ("3_白井田", "3.", "白井田地区", "しろいだちく", "出す時刻：4〜10月は午前7時30分まで、11〜3月は午前8時まで。空缶・金属類・ビン・ガラスは随時収集"),
    ("4_室津", "4.", "室津地区", "むろつちく", "出す時刻：午前8時まで"),
    ("5_祝島", "5.", "祝島地区", "いわいしまちく", "出す時刻：午前8時まで。空缶・金属類・ビン・ガラスは随時収集、金属類は有料で祝島自治会へ"),
    ("6_八島", "6.", "八島地区", "やしまちく", "出す時刻：午前10時〜11時（中止のときは放送）。空缶・金属類・ビン・ガラスは年1回収集（日はカレンダーにない）"),
]
NEED = ["カレンダーのページ.html"] + [f"カレンダー_{f}.pdf" for f, *_ in AREAS]
# 色（RGB）→ 区分。地区ごとに読む色と区分
COLORS = {"Y": (253, 209, 0), "G": (0, 165, 115), "B": (0, 100, 175), "R": (230, 40, 70), "P": (240, 170, 200)}
RING = (215, 5, 5)          # 祝島の古紙・紙パック（赤い丸のわく）
TH = {"Y": 250, "G": 800, "B": 300, "R": 300, "P": 300, "r": 180}
CAT = {"Y": "燃える", "G": "缶金属", "B": "ビン", "R": "ガラス", "P": "古紙"}
CAT_IWAI = {"Y": "燃える", "B": "小型家電", "r": "古紙"}
ORDER = ["燃える", "缶金属", "ビン", "ガラス", "古紙", "小型家電"]
# カレンダーに日がない区分（地区のカレンダーの文）
NODAY = {"3_白井田": {"缶金属": "随時収集（決まった日はない）", "ビン": "随時収集（決まった日はない）", "ガラス": "随時収集（決まった日はない）"},
         "5_祝島": {"缶金属": "随時収集（空缶は缶・ビン置き場。金属類は有料で祝島自治会へ）", "ビン": "随時収集（缶・ビン置き場）",
                   "ガラス": "随時収集（缶・ビン置き場）"},
         "6_八島": {"缶金属": "年1回収集（空缶・金属類。日はカレンダーにない）", "ビン": "年1回収集（日はカレンダーにない）",
                   "ガラス": "年1回収集（日はカレンダーにない）"}}
CW, RH, PITCH, BROW = 56.8, 47.7, 467.8, 422      # マスの幅・高さ、月の間かく（横・縦）
WD = "月火水木金土日"


def page_image(path):
    doc = pymupdf.open(path)
    imgs = doc[0].get_images()
    if len(doc) != 1 or len(imgs) != 1:
        raise SystemExit(f"{path.name}：1ページ・画像1つの形ではありません（PDF の形が変わった）")
    pix = pymupdf.Pixmap(doc, imgs[0][0])
    if pix.n > 3 or pix.alpha:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    if (pix.width, pix.height) != (3507, 2480):
        raise SystemExit(f"{path.name}：画像の大きさが {pix.width}×{pix.height}（前は 3507×2480）")
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype(int)


def blobs(mask, minpx):
    H, W = mask.shape
    lab = np.zeros(mask.shape, np.int32)
    out, n = [], 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if lab[y0, x0]:
            continue
        n += 1
        q = deque([(y0, x0)])
        lab[y0, x0] = n
        box = [y0, x0, y0, x0]
        c = 0
        while q:
            y, x = q.popleft()
            c += 1
            box = [min(box[0], y), min(box[1], x), max(box[2], y), max(box[3], x)]
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < H and 0 <= xx < W and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n
                    q.append((yy, xx))
        if c >= minpx:
            out.append((box[1], box[0], box[3], box[2]))
    return out


def header(a, name):
    """1段目の月（4〜9月）の曜日の行の「日」の位置（左の月の「日」のまん中）"""
    y0 = 1350
    sub = a[y0:2450:2, 0:3400:2]
    red = (sub[:, :, 0] > 200) & (sub[:, :, 1] < 70) & (sub[:, :, 2] < 90)
    hs = [(x * 2, y * 2 + y0, X * 2, Y * 2 + y0) for x, y, X, Y in blobs(red, 40)]
    hs = [b for b in hs if 18 <= b[2] - b[0] <= 30 and 22 <= b[3] - b[1] <= 32]
    for yc in sorted({round(b[1] / 4) * 4 for b in hs}):
        row = sorted(b for b in hs if abs(b[1] - yc) < 6)
        ok = [t for t in row if all(any(abs(u[0] - (t[0] + k * PITCH)) < 8 for u in row) for k in range(6))]
        if ok:
            x, y = ok[0][0] + 12, (ok[0][1] + ok[0][3]) / 2
            return x, (y - BROW if y > 1850 else y)
    raise SystemExit(f"{name}：月の見出しの「日」の行が見つかりません（カレンダーの形が変わった）")


def read_calendar(path, year, iwai):
    a = page_image(path)
    hx, hy = header(a, path.name)
    masks = {k: np.abs(a - np.array(c)).sum(axis=2) < 70 for k, c in COLORS.items()}
    ring = np.abs(a - np.array(RING)).sum(axis=2) < 70
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    out = {}
    for k, (y, m) in enumerate(months):
        bx, by = hx + (k % 6) * PITCH, hy + (k // 6) * BROW + 46.5
        d = dt.date(y, m, 1)
        off = (d.weekday() + 1) % 7
        while d.month == m:
            r, c = divmod(d.day - 1 + off, 7)
            cx, cy = int(bx + c * CW), int(by + min(r, 4) * RH)     # 6週目は5段目のマス（2日で1つ）
            got = [key for key, mk in masks.items() if mk[cy - 21:cy + 21, cx - 25:cx + 25].sum() > TH[key]]
            if iwai:
                best = 0
                for oy in range(-4, 5, 2):
                    for ox in range(-4, 5, 2):
                        yy, xx = cy + oy, cx + ox
                        v = (ring[yy - 23:yy - 15, xx - 8:xx + 8].sum() + ring[yy + 15:yy + 23, xx - 8:xx + 8].sum()
                             + ring[yy - 8:yy + 8, xx - 25:xx - 17].sum() + ring[yy - 8:yy + 8, xx + 17:xx + 25].sum())
                        best = max(best, v)
                if best > TH["r"]:
                    got.append("r")
            table = CAT_IWAI if iwai else CAT
            bad = [g for g in got if g not in table]
            if bad:
                raise SystemExit(f"{path.name} {d}：この地区にない色 {bad} があります（画像で確かめる）")
            cats = [table[g] for g in got]
            if cats:
                if d.weekday() == 6:
                    raise SystemExit(f"{path.name} {d}：日曜日に {cats} があります（位置がずれた？画像で確かめる）")
                out[d] = cats
            d += dt.timedelta(days=1)
    return out


def describe(days):
    ds = sorted(days)
    if not ds:
        return ""
    wd = collections.Counter(d.weekday() for d in ds)
    main = [w for w, n in sorted(wd.items()) if n >= 30]
    if main:
        return "毎週" + "・".join(WD[w] for w in main) + "曜日（祝日などで変わる日はカレンダーのとおり）"
    per = collections.Counter((d.year, d.month) for d in ds)
    if len(per) == 12 and set(per.values()) == {1}:
        return "月1回（日はカレンダーのとおり）"
    if len(per) == 12 and set(per.values()) == {2}:
        return "月2回（日はカレンダーのとおり）"
    return f"年{len(ds)}回（日はカレンダーのとおり）"


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas = {}, []
    for f, _, name, yomi, desc in AREAS:
        days = read_calendar(folder / f"カレンダー_{f}.pdf", year, iwai=f == "5_祝島")
        rules = {k: describe([d for d, cs in days.items() if k in cs]) for k in ORDER if any(k in cs for cs in days.values())}
        for k, txt in NODAY.get(f, {}).items():
            if k in rules:
                raise SystemExit(f"{name}：{k} は「{txt}」のはずが、カレンダーに日があります（画像で確かめる）")
            rules[k] = txt
        key = name.removesuffix("地区")
        schedules[key] = {"rules": rules, "days": {d.isoformat(): sorted(set(cs), key=ORDER.index) for d, cs in sorted(days.items())},
                          "moved": {}}
        areas.append({"n": name, "s": key, "r": key, "y": yomi, "d": desc})
        print(f"上関町 {name}：" + "、".join(f"{k} {sum(1 for cs in days.values() if k in cs)}回" for k in ORDER if any(k in cs for cs in days.values())))
    return {"year": year, "schedules": schedules, "areas": areas}


def download(year, dest, web, plan):
    """ページの「ごみカレンダー」の表から、その年度の地区のカレンダー（リンクの文字が「1.上関・戸津・中の浦地区」など）。
    表は「令和7年度・令和8年度」の2列で、同じ番号のリンクが2つずつある。アップロードの年月（/uploads/<年>/）が新しいほうをとる"""
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    if f"令和{year - 2018}年度" not in page:
        plan.problem(f"{PAGE} に「令和{year - 2018}年度」のカレンダーがありません（まだ出ていないか、ページが変わった）")
        return
    links = web.links(page, PAGE)
    for f, num, *_ in AREAS:
        found = sorted(u for u, label in links if u.endswith(".pdf") and label.replace(" ", "").startswith(num))
        if found:
            plan.add(found[-1], dest / f"カレンダー_{f}.pdf")
        else:
            plan.problem(f"{PAGE} に「{num}…地区」のカレンダーの PDF が見つかりません")
