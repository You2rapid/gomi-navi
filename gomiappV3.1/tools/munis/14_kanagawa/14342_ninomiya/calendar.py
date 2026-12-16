"""神奈川県 二宮町（14342）：「ごみ収集カレンダー」（令和8年度。地区ごとの PDF 5枚。文字）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

二宮町のカレンダーは地区（ごみ置場の住所）ごとの PDF（r08<地区>_1.pdf。2ページ、1ページに6か月：4〜9月・10〜3月）。
日付の数字の下に区分の名前（「可燃ごみ」「廃食用油」「剪定枝」「新聞・チラシ」…）が文字で書いてある。収集のない日は「−」。
  ・月の箱は曜日の見出し（日〜土）の位置で決める。日付の数字の行でマスの上下を決め、マスの中の区分の字を読む（read_pdf）。
  ・「24／31」（日曜）のように、下の日をマスの中に別に書いたマスは、下の日は収集なし（日曜なのでどちらも収集なし）。
  ・区分はカレンダーの下の凡例のまとまり（色が同じもの）：可燃ごみ・廃食用油、金属・寝具類、新聞・チラシ・雑誌・雑紙、
    段ボール・紙パック・布類、家電類・有害ごみ・蛍光管類。
  ・年末年始：マスの「※」は「この日は剪定枝の収集なし」（下の注意書き）、「金属(※)」は振替収集の印。どちらもマスに書いてあるとおりにする。
  ・凡例の曜日（「毎週火・金曜日」「第１・３木曜日」）と、読んだ日から出した曜日が同じことを確かめる（make_calendar）。
"""
import collections
import datetime as dt
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.town.ninomiya.kanagawa.jp"
PAGE = SITE + "/mirai_dukuri/0000001968.html"
PDF = SITE + "/mirai_dukuri/cmsfiles/contents/0000001/1968/"
# 地区（町のページの名前）→ (PDF のファイル名の地区の部分, 読み)
AREAS = {
    "一色・緑が丘": ("iishiki", "いっしき・みどりがおか"),
    "中里": ("nakazato", "なかざと"),
    "百合が丘・松根・二宮（JR北側）": ("yurigaoka", "ゆりがおか・まつね・にのみや（じぇいあーるきたがわ）"),
    "富士見が丘・二宮（JR南側）": ("fujimigaoka", "ふじみがおか・にのみや（じぇいあーるみなみがわ）"),
    "山西・川匂": ("yamanishi", "やまにし・かわわ"),
}
CATS = ["可燃", "剪定", "容器プラ", "ペット", "破砕", "金属寝具", "新聞雑誌", "段ボール", "ビン", "缶", "家電有害"]
# カレンダーのマスの字 → 区分
WORD = {"可燃ごみ": "可燃", "廃食用油": "可燃", "剪定枝": "剪定", "容器プラ": "容器プラ", "ペットボトル": "ペット",
        "破砕ごみ": "破砕", "金属": "金属寝具", "寝具類": "金属寝具", "新聞・チラシ": "新聞雑誌", "雑誌・雑紙": "新聞雑誌",
        "段ボール": "段ボール", "紙パック": "段ボール", "布類": "段ボール", "ビン": "ビン", "空き缶類": "缶",
        "家電類": "家電有害", "有害ごみ": "家電有害", "蛍光管類": "家電有害"}
# 凡例の名前 → 区分
LEGEND = {"可燃ごみ、廃食用油": "可燃", "剪定枝": "剪定", "容器プラ": "容器プラ", "ペットボトル": "ペット", "破砕ごみ": "破砕",
          "金属、寝具類": "金属寝具", "新聞・チラシ、雑誌・雑紙": "新聞雑誌", "段ボール、紙パック、布類": "段ボール",
          "ビン": "ビン", "空き缶類": "缶", "家電類、有害ごみ、蛍光管類": "家電有害"}
HEAD = "日月火水木金土"
WD = "月火水木金土日"


def fname(year, key):
    return f"r{year - 2018:02d}{key}_1.pdf"


NEED = [fname(2026, k) for k, y in AREAS.values()]


def spans_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                t = re.sub(r"[\s\x08]+", "", unicodedata.normalize("NFKC", sp["text"]))
                if t:
                    x0, y0, x1, y1 = sp["bbox"]
                    out.append((t, (x0 + x1) / 2, (y0 + y1) / 2, sp["size"], x0, x1))
    return out


def read_legend(path):
    """凡例（1ページ目の上）→ {区分: 曜日の文}"""
    sp = spans_of(pymupdf.open(path)[0])
    out = {}
    for t, *_ in sp:
        m = re.fullmatch(r"(.+?)ʜ+((?:毎週|第).+曜日)", t)
        if m and m[1] in LEGEND:
            out[LEGEND[m[1]]] = m[2]
    # 「金属、寝具類」「家電類、…」は名前と曜日が別の字のかたまり
    for t, x, y, *_ in sp:
        if t in LEGEND and LEGEND[t] not in out:
            near = [s for s in sp if abs(s[2] - y) < 3 and s[1] > x and re.fullmatch(r"ʜ*((?:毎週|第).+曜日)", s[0])]
            if near:
                out[LEGEND[t]] = re.sub("ʜ", "", min(near, key=lambda s: s[1])[0])
    if sorted(out) != sorted(CATS):
        raise ValueError(f"{path.name}：凡例が読めません {out}")
    return out


def read_pdf(path, year):
    """→ {日付: set(区分)}（1年分すべての日）"""
    doc = pymupdf.open(path)
    if len(doc) != 2:
        raise ValueError(f"{path.name}：ページが {len(doc)} です（2 のはず）")
    out = {}
    for pi, page in enumerate(doc):
        sp = spans_of(page)
        mons = {}
        for s in sp:   # 月の見出し（大きな数字。同じものが2つ重なっていることがある）
            if s[0].isdigit() and s[3] > 25:
                mons[(round(s[1]), round(s[2]))] = s
        mons = list(mons.values())
        heads = [s for s in sp if s[0] == "日" and 13.5 < s[3] < 14.6]
        if len(heads) != 6 or len(mons) != 6:
            raise ValueError(f"{path.name} {pi + 1}ページ：月が {len(mons)}・曜日の見出しが {len(heads)}（6 のはず）")
        for h in heads:
            cols = [h]
            for ch in HEAD[1:]:
                cand = [s for s in sp if s[0] == ch and abs(s[2] - h[2]) < 2 and s[1] > cols[-1][1] and s[1] - cols[-1][1] < 80]
                if not cand:
                    raise ValueError(f"{path.name} {pi + 1}ページ：曜日の見出し「{ch}」が見つかりません")
                cols.append(min(cand, key=lambda s: s[1]))
            cx = [c[1] for c in cols]
            w = cx[2] - cx[1]
            lo_x, hi_x = cx[0] - 25, cx[6] + w / 2
            mon = min([s for s in mons if s[2] < h[2] and lo_x < s[1] < hi_x], key=lambda s: h[2] - s[2])
            m = int(mon[0])
            y = year if m >= 4 else year + 1
            below = [s[2] for s in mons if s[2] > h[2] + 50 and lo_x < s[1] < hi_x]
            bot = min(below) - 25 if below else h[2] + 330
            nums = [s for s in sp if re.fullmatch(r"\d+", s[0]) and 14.5 < s[3] < 15.5
                    and lo_x < s[1] < hi_x and h[2] + 5 < s[2] < bot]
            rows = []
            for r in sorted({round(s[2]) for s in nums}):
                if not rows or r - rows[-1] > 40:   # 「24／31」の 31 は同じ行（行の間は約51）
                    rows.append(r)
            cells, sub = {}, set()
            for s in nums:
                ci = sum(1 for i in range(1, 7) if s[4] >= cx[i] - w / 2 - 3)
                ri = max(i for i, r in enumerate(rows) if r <= s[2] + 3)
                d = dt.date(y, m, int(s[0]))
                if (d.weekday() + 1) % 7 != ci:
                    raise ValueError(f"{path.name} {m}月{s[0]}日：曜日の列が合いません（列 {ci}）")
                cells.setdefault((ri, ci), []).append(d)
                if s[2] > rows[ri] + 8:
                    sub.add(d)
            got = sorted(d for ds in cells.values() for d in ds)
            n_days = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
            if [d.day for d in got] != list(range(1, n_days + 1)):
                raise ValueError(f"{path.name} {m}月：日付が {[d.day for d in got]}")
            for (ri, ci), ds in cells.items():
                top = rows[ri]
                btm = rows[ri + 1] - 3 if ri + 1 < len(rows) else top + 50
                lo = cx[ci] - w / 2 if ci else lo_x
                hi = cx[1] - w / 2 if ci == 0 else cx[ci] + w / 2
                words = [s for s in sp if lo < s[1] < hi and top + 8 < s[2] < btm and s[3] < 12
                         and not re.fullmatch(r"[\d*＊−-]+", s[0])]
                txt = "".join(s[0] for s in sorted(words, key=lambda s: (round(s[2]), s[1])))
                if "振替" in txt:   # 「金属・寝具類は12月24日に振替」（振替のもとの日のお知らせ。この日は収集なし）
                    print(f"  {path.name} {ds[0]}：お知らせ「{txt}」→ 収集なし")
                    txt = re.sub(r"(金属・寝具類|[^\d]+?)は\d+月\d+日に振替\S*$", "", txt)
                txt = txt.replace("(※)", "").replace("※", "")   # 年末の「※（この日は剪定枝なし）」「（※）振替収集」の印
                cs, rest = set(), txt
                for wd, c in sorted(WORD.items(), key=lambda kv: -len(kv[0])):
                    if wd in rest:
                        cs.add(c)
                        rest = rest.replace(wd, "", 1)
                if rest:
                    raise ValueError(f"{path.name} {ds[0]}：区分の字「{rest}」がわかりません（{txt}）")
                for d in ds:
                    out[d.isoformat()] = set() if d in sub else cs
    return out


def rule(dates):
    ws = collections.Counter(d.weekday() for d in dates)
    for w, v in list(ws.items()):
        if v <= 2 and len(ws) > 1:   # 振替収集の日（百合が丘の 1/2 の金属・寝具類 → 12/24 など）
            dates = [d for d in dates if d.weekday() != w]
            del ws[w]
    if min(ws.values()) > 40:
        if len(ws) > 2:
            raise ValueError(f"曜日が {ws}")
        return f"毎週{'・'.join(WD[w] for w in sorted(ws))}曜日"
    if len(ws) > 1:
        raise ValueError(f"曜日が {ws}")
    w = next(iter(ws))
    nth = collections.Counter((d.day - 1) // 7 + 1 for d in dates)
    k = 2 if len(dates) > 15 else 1
    top = sorted(x for x, v in nth.most_common(k))
    odd = [d for d in dates if (d.day - 1) // 7 + 1 not in top]
    if len(odd) > 2:
        raise ValueError(f"第n が続きません {nth}")
    return f"第{'・'.join(map(str, top))}{WD[w]}曜日"


def download(year, dest, web, plan):
    plan.add(PAGE, dest / "ごみ収集カレンダー.html")
    for k, y in AREAS.values():
        plan.add(PDF + fname(year, k), dest / fname(year, k))


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas = {}, []
    for name, (key, yomi) in AREAS.items():
        path = folder / fname(year, key)
        legend = read_legend(path)
        cal = read_pdf(path, year)
        n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
        if len(cal) != n:
            raise ValueError(f"{name}：日付が {len(cal)} 日分（{n} のはず）")
        rules = {}
        for c in CATS:
            ds = [dt.date.fromisoformat(k) for k, v in cal.items() if c in v]
            rules[c] = rule(ds)
            want = unicodedata.normalize("NFKC", legend[c]).replace(" ", "").replace("　", "")
            if rules[c] != want:
                raise ValueError(f"{name} {c}：カレンダーの日は「{rules[c]}」、凡例は「{want}」")
        days = {k: sorted(v, key=CATS.index) for k, v in sorted(cal.items()) if v}
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": yomi})
        off = [k for k in sorted(cal) if f"{year}-12-25" <= k <= f"{year + 1}-01-07" and not cal[k]]
        print(f"二宮町 {name}：{len(days)}日 {rules}\n  年末年始の収集なしの日：{off}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
