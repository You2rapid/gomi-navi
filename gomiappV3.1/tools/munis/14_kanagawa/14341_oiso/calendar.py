"""神奈川県 大磯町（14341）：「ごみ収集カレンダー」（令和8年度。地区ごとの PDF 8枚。文字）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 町のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

大磯町のカレンダーは地区ごとの PDF（2ページ。1ページに6か月：4〜9月・10〜3月）。日付の数字の下に区分の名前の札
（「可燃ごみ」「容器プラ」「古紙・古布」「ビン」「廃食用油」…）が文字で書いてある。
  ・月の箱は曜日の見出し（日〜土）の位置で決める。日付の数字の行でマスの上下を決め、マスの中の区分の字を読む（read_pdf）。
  ・「24／31」「23／30」は1つのマスに2つの日。高麗・東町などの版は「24 ／31」と1行に書いてあり、区分は両方の日に同じ（月曜の可燃ごみ）。
    西小磯などの版は下の日（31）をマスの左下に別に書いていて、区分の札は上の日（24）のもの。下の日は収集なし（sub）。
  ・マスの中にあるお知らせの文（12/31 の「年内の収集は30日まで！」など）は区分ではないので読まない（WORD にない字）。
  ・祝日も収集。年末年始（12/31〜1/3）は収集なし（カレンダーのとおり）。
  ・読んだ日は、区分ごとに同じ曜日（毎週・第n）が続くこと（とぎれるのは年末年始だけ）を確かめる（rule）。
"""
import collections
import datetime as dt
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.town.oiso.kanagawa.jp"
PAGE = SITE + "/kurashi/gomi/14180.html"
PDF = SITE + "/material/files/group/5/"
# 地区（カレンダーの名前）→ (PDF のファイル名の後ろ, 読み)
AREAS = {
    "高麗・東町": ("01_calender_koma-higashicho", "こま・ひがしちょう"),
    "長者町・山王町・神明町": ("02_calender_tyojamachi-sannocho-shinmeicho", "ちょうじゃまち・さんのうちょう・しんめいちょう"),
    "北本町・北下町・南本町・南下町・茶屋町": ("03_calender_kitahon-kitashita-minamihon-minamishita-tyaya",
                                 "きたほんちょう・きたしたまち・みなみほんちょう・みなみしたまち・ちゃやまち"),
    "裡道・台町": ("04_calender_rido-daimachi", "うらみち・だいまち"),
    "西小磯東・西小磯西": ("05_calender_nishikoisohigasi-nishikoisonishi", "にしこいそひがし・にしこいそにし"),
    "国府新宿・月京・虫窪・黒岩・西久保": ("06_calender_kokuhushinshuku-gakkyo-mushikubo-kuroiwa-nishikubo",
                             "こくふしんしゅく・がっきょう・むしくぼ・くろいわ・にしくぼ"),
    "馬場・生沢・寺坂": ("07_calender_banba-ikusawa-terasaka", "ばば・いくさわ・てらさか"),
    "中丸・石神台": ("08_calender_nakamaru-ishigamidai", "なかまる・いしがみだい"),
}
CATS = ["可燃", "剪定", "容器プラ", "古紙", "ペット", "ビン油", "缶不燃", "金属有害"]
# カレンダーの札の字 → 区分（札の色が同じものは1つの区分：ビンと廃食用油、空き缶類と不燃ごみ、金属類と有害ごみ）
WORD = {"可燃ごみ": "可燃", "剪定枝": "剪定", "容器プラ": "容器プラ", "古紙・古布": "古紙", "ペットボトル": "ペット",
        "ビン": "ビン油", "廃食用油": "ビン油", "空き缶類": "缶不燃", "不燃ごみ": "缶不燃", "金属類": "金属有害", "有害ごみ": "金属有害"}
HEAD = "日月火水木金土"
WD = "月火水木金土日"


def fname(year, key):
    return f"R{year - 2018:02d}-{key}.pdf"


def spans_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                t = re.sub(r"\s+", "", unicodedata.normalize("NFKC", sp["text"]))
                if t:
                    x0, y0, x1, y1 = sp["bbox"]
                    out.append((t, (x0 + x1) / 2, (y0 + y1) / 2, sp["size"], x0, x1))
    return out


def read_pdf(path, year):
    """→ {日付: set(区分)}（1年分すべての日）"""
    doc = pymupdf.open(path)
    if len(doc) != 2:
        raise ValueError(f"{path.name}：ページが {len(doc)} です（2 のはず）")
    out = {}
    for pi, page in enumerate(doc):
        sp = spans_of(page)
        # 月の見出し（大きな数字）
        mons = [s for s in sp if s[0].isdigit() and s[3] > 25]
        heads = [s for s in sp if s[0] == "日" and 11 < s[3] < 13]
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
            mon = min([s for s in mons if s[2] < h[2] and abs(s[1] - (cx[0] + 10)) < 40], key=lambda s: h[2] - s[2])
            m = int(mon[0])
            y = year if m >= 4 else year + 1
            # この月の箱の下：次の月の見出しの上（なければ 330 下まで）
            below = [s[2] for s in mons if s[2] > h[2] + 50 and abs(s[1] - mon[1]) < 40]
            bot = min(below) - 25 if below else h[2] + 330
            nums = [s for s in sp if re.fullmatch(r"\d+(?:/\d+)?|/?\d+", s[0]) and 11 < s[3] < 13
                    and lo_x < s[1] < hi_x and h[2] + 5 < s[2] < bot]
            # 行：月〜土の列の数字の高さ
            rows = []
            for r in sorted({round(s[2]) for s in nums}):
                if not rows or r - rows[-1] > 45:   # 「23／30」の下の「30」は同じ行（行の間は約51）
                    rows.append(r)
            cells = {}   # (行, 列) → [日]
            sub = set()  # マスの下のほうに別に書いた日（「23／30」の 30 など）。区分の札は上の日のもの
            for s in nums:
                ci = sum(1 for i in range(1, 7) if s[4] >= cx[i] - w / 2 - 3)
                ri = max(i for i, r in enumerate(rows) if r <= s[2] + 3)
                for v in re.findall(r"\d+", s[0]):
                    d = dt.date(y, m, int(v))
                    if (d.weekday() + 1) % 7 != ci:
                        raise ValueError(f"{path.name} {m}月{v}日：曜日の列が合いません（列 {ci}）")
                    cells.setdefault((ri, ci), []).append(d)
                    if s[2] > rows[ri] + 10:
                        sub.add(d)
            got = sorted(d for ds in cells.values() for d in ds)
            n_days = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
            if [d.day for d in got] != list(range(1, n_days + 1)):
                raise ValueError(f"{path.name} {m}月：日付が {[d.day for d in got]}")
            for (ri, ci), ds in cells.items():
                top = rows[ri]
                btm = rows[ri + 1] - 3 if ri + 1 < len(rows) else top + 50
                lo = cx[ci] - w / 2 if ci else lo_x
                if ci == 0:
                    hi = cx[1] - w / 2
                else:
                    hi = cx[ci] + w / 2
                words = [s for s in sp if lo < s[1] < hi and top + 8 < s[2] < btm and s[3] < 12.5
                         and not re.fullmatch(r"[\d/]+", s[0])]
                txt = "".join(s[0] for s in sorted(words, key=lambda s: (round(s[2]), s[1])))
                cs, rest = set(), txt
                for wd, c in sorted(WORD.items(), key=lambda kv: -len(kv[0])):
                    if wd in rest:
                        cs.add(c)
                        rest = rest.replace(wd, "", 1)
                if rest and not re.search(r"収集|年内|年始|注意", rest):
                    raise ValueError(f"{path.name} {ds[0]}：区分の字「{rest}」がわかりません（{txt}）")
                for d in ds:
                    out[d.isoformat()] = set() if d in sub else cs
    return out


def rule(dates):
    ws = collections.Counter(d.weekday() for d in dates)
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


NEED = [fname(2026, k) for k, y in AREAS.values()]


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas = {}, []
    for name, (key, yomi) in AREAS.items():
        cal = read_pdf(folder / fname(year, key), year)
        n = (dt.date(year + 1, 4, 1) - dt.date(year, 4, 1)).days
        if len(cal) != n:
            raise ValueError(f"{name}：日付が {len(cal)} 日分（{n} のはず）")
        rules = {}
        for c in CATS:
            ds = [dt.date.fromisoformat(k) for k, v in cal.items() if c in v]
            if not ds:
                raise ValueError(f"{name}：{c} の日がありません")
            rules[c] = rule(ds)
        off = [k for k in cal if f"{year}-12-31" <= k <= f"{year + 1}-01-03" and cal[k]]
        if off:
            raise ValueError(f"{name}：年末年始に収集日 {off}")
        days = {k: sorted(v, key=CATS.index) for k, v in sorted(cal.items()) if v}
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": yomi})
        print(f"大磯町 {name}：{len(days)}日 {rules}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
