"""神奈川県 相模原市（14150）：市のページ「地域別収集曜日（緑区）（中央区）（南区）」と「燃やすしかないごみ（一般ごみ）夜間収集地区のご案内」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

★ 相模原市は令和8年10月1日から分け方と出す曜日の一部が変わった。
  2026-12-04 持ち主の決定：「きょうは令和8年12月なので、古いものは関係ない」。**令和8年度は 2026年10月1日〜2027年3月31日だけ**を、
  10月からの新しい分け方・曜日で入れる。4〜9月は空（前の曜日の資料は探さない・入れない）。令和9年度からは4月〜3月ぜんぶ（START）。

相模原市の収集日は、町名・大字（一部は字で分かれる）ごとに曜日で決まっている（政令指定都市。区は city.js の regions）。
  資源 週1回・プラスチック 週1回・ペットボトル・有害ごみ 週1回・燃やすしかないごみ（一般ごみ）週2回。
  祝日も収集する。12月31日〜1月3日は収集しない（冊子「資源とごみの日程・出し方」令和8年10月版 1ページ・38ページ
  「祝日も収集します（ただし12月31日～１月３日は除く。）」）。
  ・曜日：区ごとのページの HTML の表（「あ」から始まる地区…。列：町名・大字・資源・プラスチック・ペットボトル・有害ごみ・燃やすしかないごみ・所管事業所）。
  ・夜間収集地区（駅前の10地区。町の「一部」）は、燃やすしかないごみを夜間（午後8時〜翌午前0時）に戸別で、資源などは午前中に戸別で収集する。
    曜日は「夜間収集地区のご案内」のページ（地区ごとに区分と曜日）。区の表の行とは別の地区にする（町の一部なので、今いる場所では候補の1つになる）。

フォルダ（元データ/14_神奈川県/14150_相模原市/<年度>年度/）に置くもの:
  曜日_1008307.html（緑区）・曜日_1008308.html（中央区）・曜日_1008309.html（南区）・夜間収集.html
    … https://www.city.sagamihara.kanagawa.jp/kurashi/1026489/recycle/1026493/katei/<番号>.html（夜間収集は 1008310）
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

SITE = "https://www.city.sagamihara.kanagawa.jp"
BASE = SITE + "/kurashi/1026489/recycle/1026493/katei/"
PAGES = {"1008307": "緑区", "1008308": "中央区", "1008309": "南区"}
NIGHT = "1008310"
NEED = [f"曜日_{k}.html" for k in PAGES] + ["夜間収集.html"]
PERENNIAL = True
START = {2026: "2026-10-01"}      # 令和8年度は 10月からの新しい分け方だけ（持ち主の決定 2026-12-04）
CATS = ["資源", "プラ", "ペット", "燃やす"]
HEAD = ["町名・大字", "資源", "プラスチック", "ペットボトル・有害ごみ", "燃やすしかないごみ（一般ごみ）", "所管事業所"]
NIGHT_HEAD = {"燃やすしかないごみ（一般ごみ）": "燃やす", "資源": "資源", "プラスチック": "プラ", "ペットボトル・有害ごみ": "ペット"}
SAY = {"資源": "資源", "プラ": "プラ", "ペット": "ペット", "燃やす": "燃やす"}
WD = "月火水木金土日"
WARDS = ["緑区", "中央区", "南区"]
WARD_CODE = {"緑区": "14151", "中央区": "14152", "南区": "14153"}
# 夜間収集地区 → 区（地区の町名から。ページに区は書いていない）
NIGHT_WARD = {"小田急相模原駅南口地区": "南区", "上溝駅前地区": "中央区", "相模大野駅北口地区": "南区", "相模原駅南口地区": "中央区",
              "相武台前駅前地区": "南区", "橋本駅北口地区": "緑区", "東林間駅西口地区": "南区", "淵野辺駅北口地区": "中央区",
              "淵野辺駅南口地区": "中央区", "矢部駅南口地区": "中央区"}
OFF = ("12-31", "01-03")          # 毎年 12月31日〜1月3日は収集しない

YOMI = {"寸沢嵐": "すわらし", "日連": "ひづれ", "三ケ木": "みかげ", "鳥屋": "とや", "太井": "おおい", "小渕": "おぶち",
        "若柳": "わかやなぎ", "与瀬": "よせ", "与瀬本町": "よせほんちょう", "又野": "またの", "根小屋": "ねごや", "千木良": "ちぎら",
        "新磯野": "しんいその", "新戸": "しんど", "当麻": "たいま", "鵜野森": "うのもり", "古淵": "こぶち", "御園": "みその",
        "上鶴間": "かみつるま", "上鶴間本町": "かみつるまほんちょう", "水郷田名": "すいごうたな", "田名": "たな", "田名塩田": "たなしおだ"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    return H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "", c))).replace("　", " ").strip()


def parse_rule(cat, text):
    """「水曜日・土曜日」→ {"w": [2, 5]}"""
    t = re.sub(r"\s", "", nfkc(text))
    if re.fullmatch(r"[月火水木金土]曜日(・[月火水木金土]曜日)*", t):
        return {"w": [WD.index(x) for x in re.findall(r"([月火水木金土])曜日", t)]}
    raise ValueError(f"{cat} の曜日が読めません：「{text}」")


def say(rule):
    return f"毎週{'・'.join(WD[w] for w in rule['w'])}曜日"


def read_pages(folder):
    """区ごとの3ページ → [{"r": 区, "n": 町名, "vals": [4つの曜日の文]}]"""
    rows = []
    for k, ward in PAGES.items():
        t = (folder / f"曜日_{k}.html").read_text(encoding="utf-8")
        if f"地域別収集曜日（{ward}）" not in t:
            raise ValueError(f"曜日_{k}.html は{ward}のページではありません")
        for tb in re.findall(r"<table.*?</table>", t, re.S):
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
                cells = [cell_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                if cells == HEAD:
                    continue
                if len(cells) != 6:
                    raise ValueError(f"曜日_{k}.html の行が読めません：{cells}")
                name = re.sub(r"\s*【注\d+】", "", cells[0]).strip()
                rows.append({"r": ward, "n": name, "vals": cells[1:5], "office": cells[5]})
    return rows


def read_night(path):
    """夜間収集地区のご案内 → [{"r": 区, "n": 地区名, "rules": {区分: 曜日の文}, "where": 町名の説明}]"""
    t = Path(path).read_text(encoding="utf-8")
    i = t.find("ここから本文")
    j = t.find("このページについて", i)
    s = re.sub(r"<(tr|h\d|p|li|div)[^>]*>", "\n", t[i:j])
    s = H.unescape(re.sub(r"<[^>]+>", "", s))
    lines = [nfkc(x) for x in s.split("\n") if nfkc(x)]
    heads = {nfkc(k): v for k, v in NIGHT_HEAD.items()}
    out, cur, cat = [], None, None
    for k, x in enumerate(lines):
        if x in NIGHT_WARD:
            cur = {"r": NIGHT_WARD[x], "n": x, "where": lines[k + 1], "rules": {}}
            out.append(cur)
        elif cur and x in heads:
            cat = heads[x]
        elif cur and cat and lines[k - 1] == "排出曜日":
            cur["rules"][cat] = x
            cat = None
    if len(out) != len(NIGHT_WARD) or any(set(a["rules"]) != set(CATS) for a in out):
        raise ValueError(f"夜間収集地区のページが読めません：{[(a['n'], a['rules']) for a in out]}")
    return out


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
    return re.split(r"[0-9（(※\s・]", nfkc(n))[0]


def download(year, dest, web, plan):
    for k, ward in PAGES.items():
        u = f"{BASE}{k}.html"
        page = web.text(web.get(u))
        if f"地域別収集曜日（{ward}）" not in page:
            plan.problem(f"{u} の{ward}の収集曜日が見つかりません（ページがかわった？）")
        plan.add(u, dest / f"曜日_{k}.html", page.encode("utf-8"))
    u = f"{BASE}{NIGHT}.html"
    page = web.text(web.get(u))
    if "夜間収集地区" not in page:
        plan.problem(f"{u} の夜間収集地区のご案内が見つかりません（ページがかわった？）")
    plan.add(u, dest / "夜間収集.html", page.encode("utf-8"))


def make_days(rules, year, night=False):
    days = {}
    x, end = dt.date.fromisoformat(START.get(year, f"{year}-04-01")), dt.date(year + 1, 3, 31)
    while x <= end:
        k = x.isoformat()
        md = k[5:]
        if not (md >= OFF[0] or md <= OFF[1]):
            cs = [c for c in CATS if x.weekday() in rules[c]["w"]]
            if cs:
                days[k] = cs
        x += dt.timedelta(days=1)
    return days


def make_calendar(folder, year):
    folder = Path(folder)
    zy = zip_yomi()
    rows = read_pages(folder)
    night = read_night(folder / "夜間収集.html")
    problems, schedules, areas, names = [], {}, [], set()
    for r in rows + [{"r": a["r"], "n": a["n"], "night": a} for a in night]:
        if "night" in r:
            rules = {c: parse_rule(c, r["night"]["rules"][c]) for c in CATS}
        else:
            rules = {c: parse_rule(c, v) for c, v in zip(CATS, r["vals"])}
        if [len(rules[c]["w"]) for c in CATS] != [1, 1, 1, 2]:
            problems.append(f"{r['r']} {r['n']}：回数がいつもとちがう")
        used = [w for c in CATS for w in rules[c]["w"]]
        if len(used) != len(set(used)) and "night" not in r:      # 夜間収集地区は、夜の燃やすしかないごみと朝の資源が同じ曜日のことがある
            problems.append(f"{r['r']} {r['n']}：同じ曜日に2つの区分")
        name = "／".join(f"{SAY[c]}:{'・'.join(WD[w] for w in rules[c]['w'])}" for c in CATS) + ("（夜間）" if "night" in r else "")
        if name not in schedules:
            say_rules = {c: say(rules[c]) for c in CATS}
            if "night" in r:
                say_rules["燃やす"] += " 午後8時〜翌午前0時（夜間・戸別）"
                for c in ["資源", "プラ", "ペット"]:
                    say_rules[c] += " 午前8時30分まで（戸別）"
            schedules[name] = {"rules": say_rules, "days": make_days(rules, year), "moved": {}}
        if "night" in r:
            where = r["night"]["where"].replace("~", "～")
            n = f"{where}（{r['n']}・夜間収集）"
            base = re.split(r"[0-9〜～・、]|の一部", where)[0]
        else:
            n = r["n"]
            base = town_base(n)
        if (r["r"], n) in names:
            problems.append(f"{r['r']}に同じ名前の行：{n}")
        names.add((r["r"], n))
        y = YOMI.get(base) or zy.get(WARD_CODE[r["r"]], {}).get(base) or kana.yomi(base)
        areas.append({"r": r["r"], "n": n, "s": name, "y": y})
    got = {w: sum(1 for a in areas if a["r"] == w) for w in WARDS}
    print(f"相模原市：地区 {len(areas)}（{got}。うち夜間収集 {len(night)}）・収集日の組み合わせ {len(schedules)}")
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    out = {"year": year}
    if year in START:
        out["from"] = START[year]          # アプリはこの日より前の月を出さない
    return {**out, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
