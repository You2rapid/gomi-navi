"""千葉県 船橋市（12204）：市のページ「地域別収集日一覧」（町名・番地ごとの表）と「年末年始のごみ収集日等について」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

船橋市の収集日は、町名（丁目・番地・建物で分かれる行もある）ごとに曜日で決まっている。
  表の列：町名・可燃（「月木」と「(昼)」「(夜)」）・不燃（「2木」＝その月の2回目の木曜日）・資源 ペット（「水」）・有価物（「水」）・番地詳細。
  可燃ごみ 週2回、不燃ごみ 月1回、資源ごみ・ペットボトル 週1回、有価物 週1回。
  可燃ごみの昼間収集地区は午前8時30分まで、夜間収集地区は午後7時30分まで。ほかのごみは午前8時30分まで（ページの「ご注意」）。
  祝休日も収集する（「令和8年度の特別収集日」のページ「年末年始を除き、祝休日も実施」）。日曜日は収集なし。
  表の注：
    ・行田町「※50番台、60番台は クリーン推進課（047-436-2434）までお問い合わせください。」の行は、不燃の列が「※」→ 不燃ごみは入れず、説明に注を書く。
    ・有価物の列が「－」の行（習志野台4丁目 セントラルマンション・浜町2丁目 グランドホライゾン東京ベイ）→ 有価物は入れない。
  ・年末年始：お知らせのページの3つの表（可燃ごみ：曜日ごと、不燃ごみ：「1回目の月曜日」など、資源ごみ・ペットボトル・有価物：曜日ごと）の
    「年末」最終収集日・「年始」収集開始日。その間の収集日は入れない。収集開始日がふだんの収集日でないとき（令和8年度の不燃ごみ
    「1回目の金曜日」は 1月8日（※1日ではありません））は、その日を振替（moved）として入れる。
    不燃ごみの表は日付に曜日がないので、12月の「○回目の○曜日」の日付と合うかで、その年度のお知らせかを確かめる。

フォルダ（元データ/12_千葉県/12204_船橋市/<年度>年度/）に置くもの:
  地域別収集日一覧.html … https://www.city.funabashi.lg.jp/kurashi/gomi/001/p001523.html
  年末年始.html        … 「家庭ごみの出し方・収集日」の記事一覧 https://www.city.funabashi.lg.jp/kurashi/gomi/001/index.html から
                          「年末年始のごみ収集日等について」（令和8年度は p150729.html。例年11月ごろ）
  （見くらべ用：特別収集日.html … https://www.city.funabashi.lg.jp/kurashi/gomi/001/p060503.html、
                パンフレット R8_kateigomi.pdf … 「家庭ごみの出し方・リサちゃんだより」）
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

SITE = "https://www.city.funabashi.lg.jp"
PAGE = SITE + "/kurashi/gomi/001/p001523.html"
LIST = SITE + "/kurashi/gomi/001/index.html"
NEED = ["地域別収集日一覧.html", "年末年始.html"]
PERENNIAL = True
CATS = ["可燃", "不燃", "資源", "有価物"]
SAY = {"可燃": "可燃", "不燃": "不燃", "資源": "資源ペット", "有価物": "有価物"}
WD = "月火水木金土日"
ROWS = {"あ": "あ行", "か": "か行", "さ": "さ行", "た": "た行", "な": "な行", "は": "は行", "ま": "ま行", "や": "や・わ行"}
GYOU = "あいうえお|かきくけこがぎぐげご|さしすせそざじずぜぞ|たちつてとだぢづでど|なにぬねの|はひふへほばびぶべぼぱぴぷぺぽ|まみむめも|やゆよらりるれろわを"
# 表の注で、ふつうとちがう行（町名, 番地詳細の頭）→ 地区の説明
NOTES = {
    ("行田町", "※50番台"): "不燃ごみの収集日は、市の表で「※50番台、60番台は クリーン推進課（047-436-2434）までお問い合わせください。」とあります。",
}

# 町名の読み（pykakasi では読みちがえるもの）。郵便番号一覧の読みにない町だけ書く
YOMI = {}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    s = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", c)))
    return re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("　", " ")).strip()


def grid(table):
    """rowspan・colspan をひらいた表 → [[セル, …], …]"""
    rows, pend = [], {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S):
        cells = re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", tr, re.S)
        out, col, ci = {}, 0, 0
        while True:
            if col in pend:
                v, left = pend[col]
                out[col] = v
                if left <= 1:
                    del pend[col]
                else:
                    pend[col] = (v, left - 1)
                col += 1
                continue
            if ci >= len(cells):
                break
            a, c = cells[ci]
            ci += 1
            rs = int((re.search(r'rowspan="(\d+)"', a) or [0, 1])[1])
            cs = int((re.search(r'colspan="(\d+)"', a) or [0, 1])[1])
            for _ in range(cs):
                out[col] = cell_text(c)
                if rs > 1:
                    pend[col] = (out[col], rs - 1)
                col += 1
        rows.append([out[k] for k in sorted(out)])
    return rows


# ---------------- 曜日の表 ----------------
def parse_rule(cat, text):
    """「月木」→ {"w": [0, 3]}、「2木」→ {"w": [3], "n": [2]}、「※」「－」→ None（収集なし）"""
    t = nfkc(text).replace("－", "-")
    if t in ("※", "-", ""):
        return None
    m = re.fullmatch(r"(\d)([月火水木金土])", t)
    if m:
        return {"w": [WD.index(m[2])], "n": [int(m[1])]}
    if re.fullmatch(r"[月火水木金土]{1,2}", t):
        return {"w": [WD.index(x) for x in t]}
    raise ValueError(f"{cat} の曜日が読めません：「{text}」")


def say(rule):
    ws = "・".join(WD[w] for w in rule["w"])
    return f"毎月{rule['n'][0]}回目の{ws}曜日" if "n" in rule else f"毎週{ws}曜日"


def hits(rule, d):
    return d.weekday() in rule["w"] and ("n" not in rule or (d.day - 1) // 7 + 1 in rule["n"])


def read_page(folder):
    """地域別収集日一覧.html → [{"r": 行, "town": 町名, "detail": 番地詳細, "vals": [可燃, 昼夜, 不燃, 資源, 有価物]}]"""
    t = (folder / "地域別収集日一覧.html").read_text(encoding="utf-8")
    rows = []
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        g = grid(tb)
        heads = [r for r in g if "番地詳細" in r]
        if not heads:
            continue
        h = [re.sub(r"\s", "", x) for x in heads[0]]
        if h != ["町名", "町名", "可燃", "可燃", "不燃", "資源ペット", "有価物", "番地詳細"]:
            raise ValueError(f"表の見出しがちがいます：{heads[0]}")
        for r in g:
            if not r or "番地詳細" in r:
                continue
            if len(r) != 8:
                raise ValueError(f"表の行が読めません：{r}")
            k = r[0]
            if k not in GYOU.replace("|", ""):
                raise ValueError(f"五十音の列が読めません：{r}")
            gy = list(ROWS.values())[[i for i, s in enumerate(GYOU.split("|")) if k in s][0]]
            rows.append({"r": gy, "town": r[1].replace(" ", ""), "detail": r[7], "vals": r[2:7]})
    if len(rows) < 200:
        raise ValueError(f"表の行が少なすぎます（{len(rows)}）")
    return rows


def area_name(town, detail):
    d = re.sub(r"\s+", "", detail) if detail else ""          # 書き方は市の表のまま（すきまだけ消す）
    d = re.sub(r"^※?(\d+番台、\d+番台)は.*$", r"\1", d)          # 行田町「※50番台、60番台は クリーン推進課…」
    return f"{town}（{d}）" if d else town


def zip_yomi():
    """郵便番号一覧の町名の読み {町名: よみ}"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "12204" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def town_base(n):
    """「旭町2丁目」「大穴北1～3丁目」→ 町名（読みのため）"""
    return re.split(r"[0-9（(※\s]", nfkc(n))[0]


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせの3つの表 → {(区分, 鍵): (年末の最終収集日, 年始の収集開始日)}。鍵は 可燃「月木」、不燃 (回目, 曜日)、資源・有価物「月」。
    その年度のお知らせでなければ None"""
    t = Path(path).read_text(encoding="utf-8")
    tabs = [g for g in (grid(tb) for tb in re.findall(r"<table.*?</table>", t, re.S)) if any("「年末」最終収集日" in "".join(r) for r in g)]
    if len(tabs) != 3:
        raise ValueError(f"年末年始の表が3つありません（{len(tabs)}）")

    def day(s, mon):
        m = re.match(r"(\d+)月(\d+)日(?:\((.)曜日\))?", nfkc(s).replace(" ", ""))
        if not m or int(m[1]) != mon:
            raise ValueError(f"年末年始の日付が読めません：{s}")
        d = dt.date(year if mon == 12 else year + 1, mon, int(m[2]))
        if m[3] and WD[d.weekday()] != m[3]:
            return None
        return d

    out = {}
    for i, g in enumerate(tabs):
        for r in g:
            r = [x for x in r if x]
            if not r or "収集曜日" in r[0]:
                continue
            a, b = day(r[-2], 12), day(r[-1], 1)
            if a is None or b is None:
                return None          # 曜日が合わない → ほかの年度のお知らせ
            if i == 0:
                m = re.fullmatch(r"(.)曜日・(.)曜日", r[0])
                out[("可燃", m[1] + m[2])] = (a, b)
            elif i == 1:
                n = int(re.match(r"(\d)回目", nfkc(r[0]))[1])
                w = WD.index(nfkc(r[1])[0])
                if a.weekday() != w or (a.day - 1) // 7 + 1 != n:
                    return None      # 12月の「○回目の○曜日」と合わない → ほかの年度のお知らせ
                out[("不燃", (n, w))] = (a, b)
            else:
                w = nfkc(r[0])[0]
                out[("資源", w)] = out[("有価物", w)] = (a, b)
    if len([k for k in out if k[0] == "可燃"]) != 3 or len([k for k in out if k[0] == "不燃"]) != 20 or len([k for k in out if k[0] == "資源"]) != 5:
        raise ValueError(f"年末年始の表が読めません（{len(out)}）")
    return out


def ye_key(cat, rule):
    if cat == "可燃":
        return ("可燃", "".join(WD[w] for w in rule["w"]))
    if cat == "不燃":
        return ("不燃", (rule["n"][0], rule["w"][0]))
    return (cat, WD[rule["w"][0]])


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    if "番地詳細" not in page:
        plan.problem(f"{PAGE} に地域別収集日一覧の表が見つかりません（ページがかわった？）")
    plan.add(PAGE, dest / "地域別収集日一覧.html", page.encode("utf-8"))
    lst = web.text(web.get(LIST))
    found = [u for u, label in web.links(lst, LIST) if "年末年始のごみ収集日" in label]
    if not found:
        plan.problem(f"{LIST} に年末年始のお知らせがまだありません（例年11月ごろ）")
        return
    plan.add(urljoin(LIST, found[0]), dest / "年末年始.html", web.get(urljoin(LIST, found[0])))


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    ye = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = ye is None
    if tentative:
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。12/31〜1/3 を休み（未定）として作ります")
    zy = zip_yomi()
    rows = read_page(folder)
    problems, schedules, areas, names = [], {}, [], set()
    for r in rows:
        rules = {c: parse_rule(c, v) for c, v in zip(["可燃", "昼夜", "不燃", "資源", "有価物"], r["vals"]) if c != "昼夜"}
        night = {"(夜)": True, "(昼)": False}.get(nfkc(r["vals"][1]))
        if night is None:
            problems.append(f"{r['town']}：可燃ごみの昼・夜が読めません {r['vals']}")
        note = next((v for (tw, head), v in NOTES.items() if tw == r["town"] and nfkc(r["detail"]).startswith(head)), "")
        if not rules["可燃"] or (not rules["不燃"] and not note) or not rules["資源"]:
            problems.append(f"{r['town']} {r['detail']}：曜日のない列がある {r['vals']}")
        if (rules["可燃"] and len(rules["可燃"]["w"]) != 2) or (rules["不燃"] and "n" not in rules["不燃"]):
            problems.append(f"{r['town']} {r['detail']}：回数がいつもとちがう {r['vals']}")
        parts = [f"{SAY[c]}:{say(rules[c]).replace('毎週', '').replace('毎月', '').replace('曜日', '')}" for c in CATS if rules[c]]
        parts.append("夜" if night else "昼")
        name = "／".join(parts)
        if name not in schedules:
            days, moved = {}, {}
            for c in CATS:
                rule = rules[c]
                if not rule:
                    continue
                x, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
                lo = hi = None
                if ye:
                    lo, hi = ye[ye_key(c, rule)]
                while x <= end:
                    if hits(rule, x):
                        skip = (lo < x < hi) if ye else (dt.date(year, 12, 31) <= x <= dt.date(year + 1, 1, 3))
                        if not skip:
                            days.setdefault(x.isoformat(), []).append(c)
                    x += dt.timedelta(days=1)
                if ye and not hits(rule, hi):        # 年始の収集開始日がふだんの日でない → 振替
                    days.setdefault(hi.isoformat(), []).append(c)
                    moved.setdefault(hi.isoformat(), []).append(c)
            days = {k: [c for c in CATS if c in v] for k, v in sorted(days.items())}
            rl = {c: say(rules[c]) for c in CATS if rules[c]}
            rl["可燃"] += "（夜間収集：午後7時30分まで）" if night else "（昼間収集：午前8時30分まで）"
            schedules[name] = {"rules": rl, "days": days, "moved": moved}
            if night:   # 夜間収集地区は、可燃ごみだけ当日の午後7時30分まで（ほかのごみは市の cut の午前8時30分まで）
                schedules[name]["cutCat"] = {"可燃": [19, 30]}
        n = area_name(r["town"], r["detail"])
        if n in names:
            problems.append(f"同じ名前の行：{n}")
        names.add(n)
        base = town_base(r["town"])
        y = YOMI.get(base) or zy.get(base) or kana.yomi(base)
        a = {"n": n, "s": name, "y": y}      # 地域（regions）は使わない（市の表の五十音の行は、検索欄で足りる）
        d = []
        if note:
            d.append(note)
        if not rules["有価物"]:
            d.append("有価物の収集はありません（市の表の「－」）。")
        if d:
            a["d"] = "".join(d)
        areas.append(a)
    print(f"船橋市：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}")
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    if ye:
        # どの区分も収集しない日（令和8年度は 12/31〜1/3）
        lo = max(v[0] for k, v in ye.items() if k[0] != "不燃") + dt.timedelta(days=1)
        hi = min(v[1] for k, v in ye.items() if k[0] != "不燃") - dt.timedelta(days=1)
        off = [lo.isoformat(), hi.isoformat()]
    else:
        off = [f"{year}-12-31", f"{year + 1}-01-03"]
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": off, "tentative": tentative}}
