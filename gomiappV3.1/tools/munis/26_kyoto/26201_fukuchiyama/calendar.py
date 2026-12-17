"""京都府 福知山市（26201）：「家庭ごみの収集日程表」のページと、自治会のまとまりごとの「家庭ごみ・資源物収集カレンダー」（PDF）から収集日を作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

福知山市は、市を地区（惇明・昭和・大正…夜久野・大江の23）に分け、自治会のまとまり（26。昭和・大正・雀部は2〜3つ）ごとに収集日が決まっている。
「家庭ごみの収集日程表」のページの表に「地区名｜自治会名（PDF へのリンク）｜燃やすごみ｜燃やさないごみ｜容器包装プラスチック｜空き缶｜空きビン・蛍光管｜ペットボトル」
の曜日（「月曜日・木曜日」「2・4回目の水曜日」）があり、自治会名のリンクが、そのまとまりの1年分のカレンダー（PDF、A4横1枚。文字入り）。
PDF は「月｜燃やすごみ（月曜・木曜日）｜燃やさないごみ（8・22日）｜…」の表なので、月の行と列の位置で読む。
毎週の区分は「月曜・木曜日」とあり、年末年始に休む日は「(12月31日(木)を除く)」と書いてある。○回目の区分は日付が書いてある。
読んだ日付の曜日が、ページの表の曜日と合わなければ止まる。

フォルダ（元データ/26_京都府/26201_福知山市/<年度>年度/）に置くもの:
  家庭ごみの収集日程表.html … 「令和○年度 家庭ごみの収集日程表」のページ
  カレンダー_01.pdf 〜 カレンダー_26.pdf … ページの表の上から順に、自治会のまとまりごとのカレンダー
"""
import datetime as dt
import html as H
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.fukuchiyama.lg.jp"
LIST = SITE + "/life/1/5/20/"          # 「ごみの出し方」の一覧
N = 26
NEED = ["家庭ごみの収集日程表.html"] + [f"カレンダー_{i:02d}.pdf" for i in range(1, N + 1)]
CATS = ["燃やす", "燃やさない", "プラ", "缶", "ビン", "ペット"]     # ページの表・PDF の列の順
WD = "月火水木金土日"


def clean(t):
    return re.sub(r"[\s　]+", "", unicodedata.normalize("NFKC", t))


def split_top(s):
    """「上町（板生）・南山（東部・西部）」をかっこの外の「・」で分ける"""
    out, depth, buf = [], 0, ""
    for ch in s:
        if ch in "(（":
            depth += 1
        elif ch in ")）":
            depth -= 1
        if ch == "・" and depth == 0:
            out.append(buf)
            buf = ""
        else:
            buf += ch
    return [x for x in out + [buf] if x]


# ページの表の自治会名を、同じまとまりのカレンダー（PDF）の書き方に合わせるもの（地区, 表の名前）→ PDF の名前
#   大江の「美鈴新蓼原」は表で「・」が抜けている（PDF は「美鈴新・蓼原」。国勢調査の町名も美鈴新と蓼原）
#   夜久野の「高内大油子」も表で「・」が抜けている（PDF は「高内・大油子」。国勢調査の町名も字高内と字大油子）
#   夜久野の「上町」は額田の上町（PDF は「上町（額田）」。もう1つの「上町（板生）」と分けるため）
FIX = {("大江", "美鈴新蓼原"): ["美鈴新", "蓼原"], ("夜久野", "高内大油子"): ["高内", "大油子"], ("夜久野", "上町"): ["上町（額田）"]}


def read_table(path):
    """ページの表 → [{"region": 地区名, "names": [自治会名…], "pdf": 添付の番号, "rules": {区分: 「2・4回目の水曜日」…}}]"""
    s = Path(path).read_text(encoding="utf-8", errors="replace")
    i = s.find("<table")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", s[i:s.find("</table>", i)], re.S)[1:]
    out, reg = [], None
    for r in rows:
        cells = re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", r, re.S)
        if 'scope="row"' in cells[0][0]:
            reg = clean(H.unescape(re.sub(r"<[^>]+>", "", cells[0][1])))
            cells = cells[1:]
        if len(cells) != 7:
            raise ValueError(f"{path}：{reg} の行のマスが {len(cells)} こです（7こあるはず）")
        pdfs = re.findall(r"attachment/(\d+)\.pdf", cells[0][1])
        names = clean(H.unescape(re.sub(r"<[^>]+>", "", cells[0][1])))
        names = re.sub(r"\[PDFファイル.*$", "", names)
        rules = [clean(H.unescape(re.sub(r"<[^>]+>", "", c[1]))) for c in cells[1:]]
        names = [x for n in split_top(names) for x in FIX.get((reg, n), [n])]
        out.append({"region": reg, "names": names, "pdf": pdfs[-1], "rules": dict(zip(CATS, rules))})
    if len(out) != N:
        raise ValueError(f"{path}：自治会のまとまりが {len(out)} です（{N} のはず）")
    return out


def rule_days(rule):
    """「月曜日・木曜日」→ ({0, 3}, None)、「2・4回目の水曜日」→ ({2}, {2, 4})"""
    m = re.fullmatch(r"([\d・]+)回目の(.)曜日", rule)
    if m:
        return {WD.index(m[2])}, {int(x) for x in m[1].split("・")}
    ws = re.findall(r"(?<!曜)[月火水木金土日](?=曜|$)", rule)      # 「火曜日・金」（ページの表で「曜日」が切れている所）も読む
    if not ws or any(w not in WD for w in ws):
        raise ValueError(f"曜日が読めません：{rule}")
    return {WD.index(w) for w in ws}, None


def read_pdf(path, year, rules):
    """カレンダーの PDF → {日付: [区分…]}"""
    page = pymupdf.open(path)[0]
    ws = page.get_text("words")
    heads = {w[4]: (w[0] + w[2]) / 2 for w in ws if w[4] in ("燃やすごみ", "燃やさないごみ", "容器包装", "空きビン・蛍光管", "ペットボトル")}
    if len(heads) != 5:
        raise ValueError(f"{path}：列の見出しが読めません：{heads}")
    xs = [heads["燃やすごみ"], heads["燃やさないごみ"], heads["容器包装"], 0, heads["空きビン・蛍光管"], heads["ペットボトル"]]
    xs[3] = (xs[2] + xs[4]) / 2
    bounds = [xs[0] - 60] + [(a + b) / 2 for a, b in zip(xs, xs[1:])] + [xs[-1] + 60]
    months = sorted((((w[1] + w[3]) / 2, int(clean(w[4])[:-1])) for w in ws if re.fullmatch(r"\d{1,2}月", clean(w[4])) and w[0] < bounds[0]), key=lambda m: m[0])
    if [m for _, m in months] != [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]:
        raise ValueError(f"{path}：月の行が読めません：{months}")
    days = {}
    for k, (y0, mo) in enumerate(months):
        # 行の境目は、となりの月の見出しとのまん中（月の見出しより少し上に書いてある文字があるので、文字のまん中の高さでくらべる）
        top = (months[k - 1][0] + y0) / 2 if k else y0 - 12
        bot = (y0 + months[k + 1][0]) / 2 if k + 1 < len(months) else y0 + 12
        yr = year if mo >= 4 else year + 1
        row = [w for w in ws if top <= (w[1] + w[3]) / 2 < bot]
        for c, cat in enumerate(CATS):
            cell = sorted((w for w in row if bounds[c] <= (w[0] + w[2]) / 2 < bounds[c + 1]), key=lambda w: (round(w[1]), w[0]))
            spaced = " ".join(unicodedata.normalize("NFKC", w[4]) for w in cell)     # 日付の数字は1語ずつ（「12」「26」をつなげない）
            text = clean(spaced)
            wds, nth = rule_days(rules[cat])
            got = []
            if nth is None:
                # 毎週：「月曜・木曜日」＋「(12月31日(木)を除く)」
                # 「(12月29(火)を除く)」のように「日」が抜けている PDF もある
                skip = {dt.date(yr, int(a), int(b)) for a, b in re.findall(r"\((\d+)月(\d+)日?\(.\)を除く\)", text)}
                if text.count("除く") != len(skip):
                    raise ValueError(f"{path}：{mo}月の{cat}の「除く」が読めません：{text}")
                cw = {WD.index(x) for x in re.findall(r"(.)曜", re.sub(r"\(.*?\)", "", text))}
                if cw != wds:
                    raise ValueError(f"{path}：{mo}月の{cat}「{text}」がページの表（{rules[cat]}）と合いません")
                d = dt.date(yr, mo, 1)
                while d.month == mo:
                    if d.weekday() in wds and d not in skip:
                        got.append(d)
                    d += dt.timedelta(days=1)
                if any(x.month != mo for x in skip):
                    raise ValueError(f"{path}：{mo}月の{cat}の「除く」の月がちがいます：{text}")
            else:
                nums = [int(x) for x in re.findall(r"\d+", re.sub(r"\(.*?\)", "", spaced))]
                if not nums:
                    raise ValueError(f"{path}：{mo}月の{cat}に日付がありません")
                for n in nums:
                    try:
                        d = dt.date(yr, mo, n)
                    except ValueError:
                        raise ValueError(f"{path}：{mo}月の{cat}「{text}」の日付が読めません") from None
                    if d.weekday() not in wds:
                        raise ValueError(f"{path}：{d} の曜日が、ページの表（{rules[cat]}）と合いません")
                    got.append(d)
            for d in got:
                days.setdefault(d.isoformat(), []).append(cat)
    return {k: sorted(v, key=CATS.index) for k, v in sorted(days.items())}


def rule_text(rule):
    m = re.fullmatch(r"([\d・]+)回目の(.)曜日", rule)
    if m:
        return "第" + "・第".join(m[1].split("・")) + f"{m[2]}曜日"
    wds, _ = rule_days(rule)
    return "毎週" + "・".join(WD[i] for i in sorted(wds)) + "曜日"


# ---------- ダウンロード ----------
def download(year, dest, web, plan):
    dest = Path(dest)
    reiwa = year - 2018
    page = web.text(web.get(LIST))
    u = next((u for u, l in web.links(page, LIST) if f"令和{reiwa}年度" in clean(l) and "家庭ごみの収集日程表" in clean(l)), None)
    if not u:
        plan.problem(f"「令和{reiwa}年度 家庭ごみの収集日程表」のページが見つかりません（{LIST}。例年3月末ごろに出る）")
        return
    raw = web.get(u)
    plan.add(u, dest / "家庭ごみの収集日程表.html", raw)
    s = web.text(raw)
    i = s.find("<table")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", s[i:s.find("</table>", i)], re.S)[1:]
    for k, r in enumerate(rows, 1):
        pdfs = re.findall(r'href="([^"]*attachment/\d+\.pdf)"', r)
        if pdfs:
            plan.add(SITE + pdfs[-1] if pdfs[-1].startswith("/") else pdfs[-1], dest / f"カレンダー_{k:02d}.pdf")
        else:
            plan.problem(f"表の {k} 行目に PDF がありません")
    if len(rows) != N:
        plan.problem(f"表の行が {len(rows)} です（{N} のはず。自治会のまとまりが変わったら calendar.py の N を直す）")


# ---------- 収集日を作る ----------
def make_calendar(folder, year):
    folder = Path(folder)
    table = read_table(folder / "家庭ごみの収集日程表.html")
    schedules, areas, regions = {}, [], []
    for k, t in enumerate(table, 1):
        reg = t["region"]
        if reg not in regions:
            regions.append(reg)
        same = [x for x in table if x["region"] == reg]
        sid = reg if len(same) == 1 else f"{reg}{same.index(t) + 1}"
        days = read_pdf(folder / f"カレンダー_{k:02d}.pdf", year, t["rules"])
        rules = {c: rule_text(t["rules"][c]) for c in CATS}
        schedules[sid] = {"rules": rules, "days": days, "moved": {}}
        for n in t["names"]:
            areas.append({"n": n, "r": reg, "s": sid, "y": kana.yomi(re.sub(r"[(（].*?[)）]", "", n))})
        print(f"  {sid}：自治会 {len(t['names'])}・{len(days)}日  " + "、".join(f"{c} {r}" for c, r in rules.items()))
    print(f"福知山市：地区 {len(regions)}・日程 {len(schedules)}・自治会 {len(areas)}")
    return {"year": year, "schedules": schedules, "areas": areas}
