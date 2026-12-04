"""神奈川県 川崎市（14130）：市のページ「収集日一覧」（生活環境事業所ごとの4ページ、区ごとの表）と「年末年始の資源物と普通ごみの収集日程」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

川崎市の収集日は、町名（丁目・団地の号棟で分かれるところもある）ごとに曜日で決まっている（政令指定都市。区は city.js の regions）。
  普通ごみ 週2回・空き缶・ペットボトル・空きびん・使用済み乾電池 週1回・ミックスペーパー 週1回・プラスチック資源 週1回・
  粗大ごみ・小物金属 月2回（「第1・3回目　水曜」＝その月の1回目と3回目の水曜日）。
  日曜日と1月1日〜3日は収集しない（祝日も収集する。年末年始のお知らせ「毎年、日曜日と1月1日から3日は資源物とごみの収集を行いません」）。
  ・曜日：「収集日一覧（川崎区）」「（幸区・中原区）」「（高津区・宮前区）」「（多摩区・麻生区）」の HTML の表。区は表の前の見出し（h2）。
  ・年末年始：「令和○年度　年末年始の資源物と普通ごみの収集日程」の2つの表（資源物・普通ごみ／小物金属・粗大ごみ）の「収集はありません」の行。
    区分によって休みがちがう（令和8年度：資源物・普通ごみは 1/1〜1/3、小物金属・粗大ごみは 12/29〜1/3）。
    書いてある曜日がその年の日付と合うかで、前の年度のお知らせかを見分ける。

フォルダ（元データ/14_神奈川県/14130_川崎市/<年度>年度/）に置くもの:
  収集日一覧_12570.html（川崎区）・収集日一覧_12568.html（幸区・中原区）・収集日一覧_12561.html（高津区・宮前区）・収集日一覧_12577.html（多摩区・麻生区）
    … https://www.city.kawasaki.jp/300/page/00000<番号>.html
  年末年始.html … 「収集日」の分類のページ https://www.city.kawasaki.jp/kurashi/category/261-1-6-0-0-0-0-0-0-0.html から、その年度の年末年始のお知らせ（例年12月はじめ）
"""
import datetime as dt
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.kawasaki.jp"
PAGES = {"12570": "川崎区", "12568": "幸区・中原区", "12561": "高津区・宮前区", "12577": "多摩区・麻生区"}
CATEGORY = SITE + "/kurashi/category/261-1-6-0-0-0-0-0-0-0.html"
NEED = [f"収集日一覧_{k}.html" for k in PAGES] + ["年末年始.html"]
PERENNIAL = True
CATS = ["普通", "缶びん", "MP", "プラ", "小物"]
HEAD = ["普通ごみ", "空き缶ペットボトル空きびん使用済み乾電池", "ミックスペーパー", "プラスチック資源", "粗大ごみ小物金属"]
SAY = {"普通": "普通", "缶びん": "缶びん", "MP": "MP", "プラ": "プラ", "小物": "小物"}
WD = "月火水木金土日"
WARDS = ["川崎区", "幸区", "中原区", "高津区", "宮前区", "多摩区", "麻生区"]
WARD_CODE = {"川崎区": "14131", "幸区": "14132", "中原区": "14133", "高津区": "14134", "多摩区": "14135", "宮前区": "14136", "麻生区": "14137"}
# 年末年始の表の名前 → 区分
YE_TABLE = {"資源物と普通ごみ": ["普通", "缶びん", "MP", "プラ"], "小物金属・粗大ごみ": ["小物"]}

# 町名の読み（pykakasi では読みちがえるもの）。郵便番号一覧の読みにない町だけ書く
YOMI = {}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    return H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "", c))).replace("　", " ").strip()


# ---------------- 曜日の表 ----------------
def parse_rule(cat, text):
    """「月曜・木曜」→ {"w": [0, 3]}、「第1・3回目　水曜」→ {"w": [2], "n": [1, 3]}"""
    t = re.sub(r"\s", "", nfkc(text))
    m = re.fullmatch(r"第(\d)・(\d)回目([月火水木金土])曜", t)
    if m:
        return {"w": [WD.index(m[3])], "n": [int(m[1]), int(m[2])]}
    if re.fullmatch(r"[月火水木金土]曜(・[月火水木金土]曜)*", t):
        return {"w": [WD.index(x) for x in re.findall(r"([月火水木金土])曜", t)]}
    raise ValueError(f"{cat} の曜日が読めません：「{text}」")


def say(rule):
    ws = "・".join(WD[w] for w in rule["w"])
    return f"毎月第{rule['n'][0]}・第{rule['n'][1]}{ws}曜日" if "n" in rule else f"毎週{ws}曜日"


def hits(rule, d):
    return d.weekday() in rule["w"] and ("n" not in rule or (d.day - 1) // 7 + 1 in rule["n"])


def read_pages(folder):
    """収集日一覧の4ページ → [{"r": 区, "n": 町名, "vals": [5つの曜日の文]}]"""
    rows = []
    for k in PAGES:
        t = (folder / f"収集日一覧_{k}.html").read_text(encoding="utf-8")
        ward = None
        for m in re.finditer(r"<h2[^>]*>(.*?)</h2>|<table.*?</table>", t, re.S):
            if m.group(0).startswith("<h2"):
                h = cell_text(m.group(1))
                ward = h if h in WARDS else ward
                continue
            got = 0
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S):
                cells = [cell_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                if len(cells) != 7:
                    raise ValueError(f"収集日一覧_{k}.html の行が読めません：{cells}")
                if cells[1] == "町名":
                    heads = [re.sub(r"[\s／]", "", nfkc(x)).replace("ぺ", "ペ") for x in cells[2:]]
                    if heads != HEAD:
                        raise ValueError(f"収集日一覧_{k}.html の表の見出しがちがいます：{cells}")
                    continue
                if not ward:
                    raise ValueError(f"収集日一覧_{k}.html の表の区がわかりません")
                rows.append({"r": ward, "n": cells[1], "vals": cells[2:], "file": f"収集日一覧_{k}.html"})
                got += 1
            if got:
                ward = None
    return rows


def zip_yomi():
    """郵便番号一覧の町名の読み（区のコード → {町名: よみ}）"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out.setdefault(r["c"], {})[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def town_base(n):
    """「小倉1～5丁目」「河原町団地1～3号棟」→ 町名（読みのため）"""
    return re.split(r"[0-9（(※\s]|団地", nfkc(n))[0]


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせの2つの表 → {区分: (休みの最初の日, 最後の日)}。その年度のお知らせでなければ None"""
    t = Path(path).read_text(encoding="utf-8")
    out = {}
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        cap = nfkc(cell_text((re.search(r"<caption>(.*?)</caption>", tb, re.S) or [None, ""])[1]))
        m = re.match(r"令和(\d+)年度 ?年末年始の(.+)の収集日程", cap)
        if not m:
            continue
        if int(m[1]) + 2018 != year:
            return None
        cats = YE_TABLE.get(m[2])
        if not cats:
            raise ValueError(f"年末年始の表の名前が読めません：{cap}")
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            cells = [nfkc(cell_text(c)) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(cells) == 2 and "収集はありません" in cells[1]:
                ds = re.findall(r"(\d+)月(\d+)日\((.)\)", cells[0])
                if len(ds) != 2:
                    raise ValueError(f"年末年始の休みの日が読めません：{cells}")
                got = []
                for mo, da, w in ds:
                    d = dt.date(year if int(mo) >= 4 else year + 1, int(mo), int(da))
                    if w != "祝" and WD[d.weekday()] != w:
                        raise ValueError(f"年末年始のお知らせの曜日が日付と合いません：{cells[0]}")
                    got.append(d.isoformat())
                for c in cats:
                    out[c] = tuple(got)
    if set(out) != set(CATS):
        raise ValueError(f"年末年始の表が読めません（読めた区分：{sorted(out)}）")
    return out


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    for k in PAGES:
        u = f"{SITE}/300/page/00000{k}.html"
        page = web.text(web.get(u))
        if "収集日一覧" not in page:
            plan.problem(f"{u} の収集日一覧が見つかりません（ページがかわった？）")
        plan.add(u, dest / f"収集日一覧_{k}.html", page.encode("utf-8"))
    cat = web.text(web.get(CATEGORY))
    want = f"令和{year - 2018}年度"
    found = [u for u, label in web.links(cat, CATEGORY) if "年末年始" in label and want in nfkc(label)]
    if not found:
        plan.problem(f"{CATEGORY} に{want}の年末年始のお知らせがまだありません（例年12月はじめ）")
        return
    plan.add(found[0], dest / "年末年始.html", web.get(found[0]))


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    off = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = off is None
    if tentative:
        # まだ発表されていないときは、毎年の決まり（1月1日〜3日は収集しない）のほかに、12月29日〜1月3日を「未定」にする
        off = {c: (f"{year + 1}-01-01", f"{year + 1}-01-03") for c in CATS}
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。1/1〜1/3 を休み、12/29〜1/3 を未定として作ります")
    zy = zip_yomi()
    rows = read_pages(folder)
    problems, schedules, areas, names = [], {}, [], set()
    for r in rows:
        rules = {c: parse_rule(c, v) for c, v in zip(CATS, r["vals"])}
        n_times = [len(rules[c]["w"]) for c in CATS]
        if n_times != [2, 1, 1, 1, 1] or "n" not in rules["小物"]:
            problems.append(f"{r['r']} {r['n']}：回数がいつもとちがう {r['vals']}")
        name = "／".join(f"{SAY[c]}:{say(rules[c]).replace('毎週', '').replace('毎月', '').replace('曜日', '')}" for c in CATS)
        if name not in schedules:
            days = {}
            x, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
            while x <= end:
                k = x.isoformat()
                cs = [c for c in CATS if hits(rules[c], x) and not (off[c][0] <= k <= off[c][1])]
                if cs:
                    days[k] = cs
                x += dt.timedelta(days=1)
            schedules[name] = {"rules": {c: say(rules[c]) for c in CATS}, "days": days, "moved": {}}
        if (r["r"], r["n"]) in names:
            problems.append(f"{r['r']}に同じ名前の行：{r['n']}")
        names.add((r["r"], r["n"]))
        base = town_base(r["n"])
        y = YOMI.get(base) or zy.get(WARD_CODE[r["r"]], {}).get(base) or kana.yomi(base)
        areas.append({"r": r["r"], "n": r["n"], "s": name, "y": y})
    got = {w: sum(1 for a in areas if a["r"] == w) for w in WARDS}
    if min(got.values()) == 0:
        problems.append(f"地区のない区があります：{got}")
    print(f"川崎市：地区 {len(areas)}（{got}）・収集日の組み合わせ {len(schedules)}")
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    lo = min(v[0] for v in off.values())
    hi = max(v[1] for v in off.values())
    if tentative:
        lo = f"{year}-12-29"
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [lo, hi], "tentative": tentative}}
