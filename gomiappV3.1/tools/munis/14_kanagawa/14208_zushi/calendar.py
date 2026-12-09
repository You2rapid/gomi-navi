"""神奈川県 逗子市（14208）：「ごみと資源物の収集カレンダー」（北・東地区／南・西地区）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

逗子市は市を2つの地区（北・東／南・西）に分けて、曜日で収集する（祝日も収集。12/31〜1/3 は休み）。
  ・曜日（RULES）は、市のページ「ごみと資源物の収集日(カレンダー)」の表（10月まで）と、カレンダーの11月からの生ごみ（燃やすごみと同じ日）。
  ・カレンダー（26-27kita.pdf・26-27minami.pdf）は月ごとの1ページが画像（文字なし）。日付のマスの下の区分の札の色（LABEL）を
    1日ずつ読み、RULES から作った日と合うことを確かめる（合わなければ止める）。
  ・カレンダーは 2026年10月〜2027年9月の区切りなので、町田市・座間市と同じく、2026年10月〜2027年3月だけ入れる
    （2026年4〜9月は前のカレンダーの期間で、もう過ぎている）。
  ・集団資源回収（紙・布など。地域の団体が集める）は、カレンダーの「第1」などの印だけで地域ごとの曜日がちがうので入れない。
"""
import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))

SITE = "https://www.city.zushi.kanagawa.jp"
PAGE = SITE + "/kurashi/gomirecycle/1002014/1002016.html"
PDF = SITE + "/_res/projects/default_project/_page_/001/002/016/"
FILES = {"北・東地区": "26-27kita.pdf", "南・西地区": "26-27minami.pdf"}
NEED = ["収集日.html"] + list(FILES.values())
CATS = ["もえる", "生", "不燃", "ペット", "プラ", "びん", "草", "有害", "小型"]
WD = "月火水木金土日"
# (曜日, 第何週（None は毎週）)
RULES = {
    "北・東地区": {"もえる": ("火金", None), "生": ("火金", None), "不燃": ("木", None), "ペット": ("木", None), "プラ": ("水", None),
                "びん": ("水", (2, 4)), "草": ("月", (1, 3, 5)), "有害": ("月", (2, 4)), "小型": ("月", (2, 4))},
    "南・西地区": {"もえる": ("月木", None), "生": ("月木", None), "不燃": ("金", None), "ペット": ("金", None), "プラ": ("水", None),
                "びん": ("水", (1, 3)), "草": ("火", (1, 3, 5)), "有害": ("火", (2, 4)), "小型": ("火", (2, 4))},
}
# 曜日の決まりとちがう日（カレンダーのとおりにする）。南・西地区の 2026-12-29（第5火曜）は草・葉・植木ごみではなく危険有害ごみ・小型家電
KNOWN = {("南・西地区", "2026-12-29"): ["有害", "小型"]}
NAMA_FROM = "2026-11-01"   # 生ごみの分別収集のはじまり（カレンダーの11月のページ）
# カレンダーの札の色（16ずつに丸めた RGB）
LABEL = {(0xd0, 0x10, 0x10): "もえる", (0x10, 0x70, 0xb0): "生", (0x10, 0x90, 0x90): "不燃", (0xe0, 0x70, 0x00): "ペット",
         (0x20, 0x90, 0x30): "プラ", (0x90, 0x40, 0x80): "びん", (0x20, 0xa0, 0xd0): "草", (0xd0, 0x30, 0x80): "有害",
         (0xd0, 0x40, 0x80): "有害", (0x70, 0x50, 0x50): "小型"}
# マスの線（ページの幅を 1052 にしたときの位置）。2026年10月〜12月の版と、2027年1月からの版で少しちがう
LAY = {"A": ([35, 99, 262, 425, 588, 750, 913, 1016], [241, 333, 425, 517, 609, 701]),
       "B": ([9, 74, 240, 408, 576, 742, 910, 1015], [250, 344, 438, 532, 625, 718])}
MONTHS = [(2026, 10), (2026, 11), (2026, 12), (2027, 1), (2027, 2), (2027, 3)]   # PDF の4〜9ページ目（0から 3〜8）


def read_pdf(path):
    """→ {日付: set(区分)}（カレンダーの札の色から）"""
    doc = pymupdf.open(path)
    out = {}
    for k, (y, m) in enumerate(MONTHS):
        page = doc[3 + k]
        s = 1052 / page.rect.width
        pm = page.get_pixmap(matrix=pymupdf.Matrix(s, s))
        a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, pm.n)[:, :, :3].astype(int)
        dark = (a[:, :, 2] > 120) & (a[:, :, 0] < 80) & (a[:, :, 1] < 120)
        hy = [yy for yy, v in enumerate(dark.sum(1)) if v > 600]
        if not hy:
            raise ValueError(f"{path.name} の{m}月のページで曜日の見出しが見つかりません")
        xs, ys = LAY["A" if hy[0] < 223 else "B"]
        first = (dt.date(y, m, 1).weekday() + 1) % 7   # 日曜を 0
        d = dt.date(y, m, 1)
        while d.month == m:
            ri, ci = divmod(d.day - 1 + first, 7)
            split = ri >= 5 or (ri == 4 and (d + dt.timedelta(days=7)).month == m)
            if split:   # 「24/31」のように2つに分けたマス（日曜。下の半分に矢印がある）。日曜は収集なし
                if d.weekday() != 6:
                    raise ValueError(f"{path.name} {d}：2つに分けたマスの日が日曜ではありません")
                out[d.isoformat()] = set()
            else:
                sub = a[ys[ri + 1] - 27:ys[ri + 1] - 3, xs[ci] + 4:xs[ci + 1] - 4].reshape(-1, 3) // 16 * 16
                found = {}
                for rgb, cat in LABEL.items():
                    n = int((np.abs(sub - np.array(rgb)).max(1) <= 16).sum())
                    found[cat] = found.get(cat, 0) + n
                out[d.isoformat()] = {c for c, n in found.items() if n > 150}
            d += dt.timedelta(days=1)
    return out


def by_rule(name, d):
    cs = []
    if (d.month, d.day) in ((12, 31), (1, 1), (1, 2), (1, 3)):
        return cs
    for c, (wds, nth) in RULES[name].items():
        if WD[d.weekday()] not in wds or (nth and (d.day - 1) // 7 + 1 not in nth):
            continue
        if c == "生" and d.isoformat() < NAMA_FROM:
            continue
        cs.append(c)
    return cs


def download(year, dest, web, plan):
    plan.add(PAGE, dest / "収集日.html")
    for f in FILES.values():
        plan.add(PDF + f, dest / f)


def make_calendar(folder, year):
    folder = Path(folder)
    if year != 2026:
        raise ValueError("逗子市のカレンダーのファイル名・ページ（MONTHS）は2026年度用。新しいカレンダーにあわせて直す")
    schedules, areas = {}, []
    for name, f in FILES.items():
        pdf = read_pdf(folder / f)
        days, bad = {}, []
        for iso, got in sorted(pdf.items()):
            want = KNOWN.get((name, iso)) or by_rule(name, dt.date.fromisoformat(iso))
            if set(want) != got:
                bad.append(f"{iso} 曜日の決まり {want} ／ カレンダー {sorted(got, key=CATS.index)}")
            if want:
                days[iso] = sorted(want, key=CATS.index)
        if bad:
            raise ValueError(f"{name}：カレンダーと曜日の決まりが合わない日があります\n  " + "\n  ".join(bad))
        rules = {}
        for c, (wds, nth) in RULES[name].items():
            w = "・".join(wds)
            rules[c] = (f"第{'・'.join(map(str, nth))}{w}曜日" if nth else f"毎週{w}曜日") + ("（2026年11月から）" if c == "生" else "")
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": {"北・東地区": "きた・ひがしちく", "南・西地区": "みなみ・にしちく"}[name]})
        print(f"逗子市 {name}：{len(days)}日（カレンダーの札の色と1日ずつ合う）")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
