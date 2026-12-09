"""神奈川県 伊勢原市（14214）：「令和8年度 ごみと資源収集カレンダー」（10種類）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

伊勢原市の収集日は、市のページ「令和8年度 地区別収集日一覧」の住所（50行）ごとに、10種類のカレンダー（PDF。2026-1〜10.pdf）のどれかで決まる。
  燃やすごみ 週2回（そのうち1日は草木類も）、資源プラスチック 週1回、資源（古紙類・缶類・廃食用油・衣類・古布・ペットボトル）月2回（第1・3か第2・4の曜日）、
  不燃（不燃物・ガラスびん・有害物）月2回。祝日も収集。
  ・PDF は文字で読める（表が4〜9月・10〜3月の2ページ）。日付の数字の下の「可燃・草」「資プラ」「可 燃」「資 源」「不 燃」を読む（read_pdf）。
    年末年始（12/31〜1/3 の空いたマス）もカレンダーのとおり。
  ・住所と PDF の対応と曜日は、市のページの表（地区別収集日一覧.html）から読む。表の曜日とカレンダーが1日ずつ合うか確かめる
    （合わなくてよいのは 12/29〜1/3 と KNOWN の日だけ）。草木類の曜日は表にないので、カレンダーから決める。
    KNOWN：カレンダー④（大住台・笠窪ほか）の 2026-05-25（月）は「可 燃」だけで草木類がない。カレンダーのとおりにした。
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

SITE = "https://www.city.isehara.kanagawa.jp"
LIST_PAGE = SITE + "/docs/2026022800013/"
PDFS = [f"2026-{i}.pdf" for i in range(1, 11)]
NEED = ["地区別収集日一覧.html"] + PDFS
WD = "月火水木金土日"
CATS = ["もえる", "草木", "プラ", "資源", "不燃"]
# 表の曜日と合わないが、カレンダーのとおりにした日（README の「人がやること」で市に聞く）
KNOWN = {("2026-4.pdf", "2026-05-25"): "草木類がない（ほかの月曜日は「可燃・草」）"}
LABEL = {"可燃・草": ["もえる", "草木"], "可燃": ["もえる"], "資プラ": ["プラ"], "資源": ["資源"], "不燃": ["不燃"]}


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def read_list(folder):
    """市のページの表 → [(住所, PDF, {区分: (曜日の一覧, 第何週 or None)})]"""
    s = (Path(folder) / "地区別収集日一覧.html").read_text(encoding="utf-8")
    i = s.find("<table")
    t = s[i:s.find("</table>", i)]
    out = []
    for tr in re.findall(r"<tr.*?</tr>", t, re.S):
        f = re.findall(r"file_contents/([^\"]+\.pdf)", tr)
        c = [H.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
        if not f:
            continue
        c = c[-5:]
        name = re.sub(r"\[PDF：.*?\]", "", c[0]).strip()
        name = re.sub(r"\s*※丁目を除く", "（丁目を除く）", name).replace("）（", "。")
        rule = {"もえる": (list(c[1].replace("・", "")), None), "プラ": (list(c[2].replace("曜", "")), None)}
        for k, x in (("資源", c[3]), ("不燃", c[4])):
            m = re.fullmatch(r"第(\d)・(\d)(.)曜", x)
            if not m:
                raise ValueError(f"表の「{x}」が読めません（{name}）")
            rule[k] = ([m[3]], {int(m[1]), int(m[2])})
        out.append((name, f[0], rule))
    if len(out) < 40:
        raise ValueError(f"表の住所が {len(out)} 行しかありません")
    return out


def read_pdf(path, year):
    """カレンダー → {日付: [区分]}（2ページ。1ページ目 4〜9月、2ページ目 10〜3月）"""
    import pymupdf
    out = {}
    doc = pymupdf.open(path)
    for pi, page in enumerate(doc):
        spans = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    t = nfkc(sp["text"]).strip()
                    if t:
                        spans.append((t, sp["bbox"], sp["size"]))
        heads = [(t, b) for t, b, sz in spans if t in "日月火水木金土" and len(t) == 1 and 8 < sz < 9.5]
        sun = []   # 同じ文字が重ねて2回書いてあることがある
        for hy, hx in sorted((b[1], b[0]) for t, b in heads if t == "日"):
            if not any(abs(hy - y) < 3 and abs(hx - x) < 3 for y, x in sun):
                sun.append((hy, hx))
        marks = sorted((b[1], b[0], int(t)) for t, b, sz in spans if 16 < sz < 18 and t.isdigit())
        if len(sun) != 6 or len(marks) != 6:
            raise ValueError(f"{path.name} {pi + 1}ページ：月の表が6つ見つかりません（{len(sun)}・{len(marks)}）")
        blocks = []
        for hy, hx in sun:
            cols = []
            for x in sorted((b[0] + b[2]) / 2 for t, b in heads if abs(b[1] - hy) < 3 and hx - 5 <= b[0] < hx + 330):
                if not cols or x - cols[-1] > 5:
                    cols.append(x)
            if len(cols) != 7:
                raise ValueError(f"{path.name}：曜日の見出しが7つではありません")
            m = min((mk for mk in marks if abs(mk[1] - (hx - 30)) < 30 and mk[0] > hy), key=lambda mk: mk[0])[2]
            blocks.append({"y": hy, "x": hx, "cols": cols, "m": m})
        for t, b, sz in spans:
            if not (13 < sz < 15 or 10 < sz < 11) or not re.fullmatch(r"\d+(/\d+)?", t):
                continue
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            bl = max((k for k in blocks if k["y"] < b[1] and k["x"] - 10 <= cx <= k["x"] + 340), key=lambda k: k["y"], default=None)
            if bl is None:
                continue
            col = min(range(7), key=lambda i: abs(bl["cols"][i] - cx))
            w = bl["cols"][col]
            lab = "".join(tt for tt, bb, ss in sorted(spans, key=lambda s: s[1][0])
                          if 13 < ss < 15 and not re.fullmatch(r"\d+(/\d+)?", tt) and b[3] - 2 < (bb[1] + bb[3]) / 2 < b[3] + 25
                          and abs((bb[0] + bb[2]) / 2 - w) < 27)
            lab = lab.replace(" ", "")
            if lab and lab not in LABEL:
                raise ValueError(f"{path.name}：{bl['m']}月{t}日の「{lab}」がわかりません")
            y = year if bl["m"] >= 4 else year + 1
            for n in t.split("/"):
                d = dt.date(y, bl["m"], int(n)).isoformat()
                if WD[dt.date.fromisoformat(d).weekday()] != "日月火水木金土"[col]:
                    raise ValueError(f"{path.name}：{d} の曜日がカレンダーの列とちがいます")
                out[d] = LABEL.get(lab, [])
    n_days = (dt.date(year + 1, 3, 31) - dt.date(year, 4, 1)).days + 1
    if len(out) != n_days:
        raise ValueError(f"{path.name}：日付が {len(out)} 日分です（{n_days} のはず）")
    return out


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"zips": {}}
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14214" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ン" else ch for ch in k)
    return out


def download(year, dest, web, plan):
    raw = web.get(LIST_PAGE)
    plan.add(LIST_PAGE, dest / "地区別収集日一覧.html", raw)
    for f in PDFS:
        plan.add(LIST_PAGE + "file_contents/" + f, dest / f)


def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_list(folder)
    zy = zip_yomi()
    cals = {f: read_pdf(folder / f, year) for f in sorted({f for _, f, _ in rows})}
    schedules, areas, diffs = {}, [], []
    for f, cal in cals.items():
        mine = [r for r in rows if r[1] == f]
        sname = "・".join(n for n, _, _ in mine)
        kusa = sorted({WD[dt.date.fromisoformat(k).weekday()] for k, v in cal.items() if "草木" in v})
        for name, _, rule in mine:
            if rule != mine[0][2]:
                raise ValueError(f"{name} の曜日が、同じカレンダー（{f}）の {mine[0][0]} とちがいます")
        rule = dict(mine[0][2])
        rule["草木"] = (kusa, None)
        for k, v in sorted(cal.items()):
            d = dt.date.fromisoformat(k)
            w, nth = WD[d.weekday()], (d.day - 1) // 7 + 1
            want = [c for c in CATS if w in rule[c][0] and (rule[c][1] is None or nth in rule[c][1])]
            if want != v and not ("12-29" <= k[5:] or k[5:] <= "01-03") and (f, k) not in KNOWN:
                diffs.append(f"{f} {k}（{w}）：カレンダー {v}・表 {want}")
        rules = {}
        for c in CATS:
            ws, n = rule[c]
            rules[c] = (f"第{'・'.join(map(str, sorted(n)))}" if n else "毎週") + "・".join(ws) + "曜日"
        schedules[sname] = {"rules": rules, "days": {k: v for k, v in sorted(cal.items()) if v}, "moved": {}}
        for name, _, _ in mine:
            base = re.sub(r"[（\d].*", "", name)
            areas.append({"n": name, "s": sname, "y": zy.get(base) or kana.yomi(base)})
    if diffs:
        raise ValueError("カレンダーと市のページの表が合いません：\n  " + "\n  ".join(diffs[:30]))
    print(f"伊勢原市：地区 {len(areas)}・日程 {len(schedules)}（カレンダーと市のページの表は 12/29〜1/3 のほか一致）")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
