"""神奈川県 藤沢市（14205）：市の「ごみ検索システム」のデータ（ブロックごとの収集日程・住所とブロックの対応）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

藤沢市の収集日は「ブロック」（1〜10）ごとの日付のカレンダーで決まっている（市が配る「○ブロック収集日程カレンダー」）。
  可燃ごみ・ビン 週2回、プラスチック製容器包装・廃食用油・危険ごみ・テープ類 週1回、カン・なべ類・ペットボトル・
  不燃ごみ・商品プラスチック・本・雑がみ・その他資源（新聞・折込広告・段ボール・飲料用紙パック・古布類）は隔週。
  祝日も収集する。12月31日〜1月3日は収集しない（カレンダーのとおり）。
  ・1ブロックだけは「新聞・折込広告」も戸別収集で、不燃ごみ・商品プラ・本・雑がみと同じ日（カレンダーの札「不本新」）。
  ・全品目戸別収集の試行区域（令和8年4月〜令和9年3月。2・4・8・9・10ブロックの中の一部の住所・自治会）は別のカレンダー。
    段ボールは不燃ごみの日、本・雑がみは新聞・古布類と同じ日、飲料用紙パックはペットボトルの日になる。
    検索システムでは 11〜15（11＝10ブロックの試行区域、12＝2、13＝4、14＝8、15＝9）。
    アプリでは地域（city.js の regions）を「1ブロック」…「10ブロック」「2ブロック（試行区域）」… にして、
    品目の日は items.js の5つめ（地域 → 札）で変える（make_items.py）。

  ・収集日：calen.json（日付ごとに B1〜B15 の札「可・ビ」「プラ」「カン」「ペット」「不・本」「不本新」「その他」）
  ・地区：banchi.json（町名と、番地・丁目の範囲と、ブロック。444行。1行を1つの地区にする）
  ・読み：cyome.json（町名のよみ）

フォルダ（元データ/14_神奈川県/14205_藤沢市/<年度>年度/）に置くもの:
  calen.json・banchi.json・cyome.json … https://fujisawa-city.sakura.ne.jp/data/<名前>
  （市の「ごみ検索システム」https://fujisawa-city.sakura.ne.jp/ が読むデータ。市のページ「藤沢市ごみ分別アプリ」から行ける）
"""
import collections
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

DATA = "https://fujisawa-city.sakura.ne.jp/data/"
NEED = ["calen.json", "banchi.json", "cyome.json"]
PERENNIAL = True
CATS = ["可燃", "プラ", "カン", "ペット", "不燃", "その他"]
LABEL = {"可・ビ": "可燃", "プラ": "プラ", "カン": "カン", "ペット": "ペット", "不・本": "不燃", "不本新": "不燃", "その他": "その他"}
TRIAL = {11: 10, 12: 2, 13: 4, 14: 8, 15: 9}       # 検索システムのブロック番号 → もとのブロック（全品目戸別収集の試行区域）
WD = "月火水木金土日"
OFF = ("12-31", "01-03")
# 札の中身（ブロックで変わる）
WHAT = {"可燃": "可燃ごみ・ビン", "プラ": "プラスチック製容器包装・廃食用油・危険ごみ・テープ類", "カン": "カン・なべ類",
        "ペット": "ペットボトル", "不燃": "不燃ごみ・商品プラスチック・本・雑がみ",
        "その他": "その他資源（新聞・折込広告・段ボール・飲料用紙パック・古布類。集積所に朝7時〜9時）"}
WHAT_B1 = {"不燃": "不燃ごみ・商品プラスチック・本・雑がみ・新聞・折込広告",
           "その他": "その他資源（段ボール・飲料用紙パック・古布類。集積所に朝7時〜9時）"}
WHAT_TRIAL = {"ペット": "ペットボトル・飲料用紙パック", "不燃": "不燃ごみ・商品プラスチック・段ボール",
              "その他": "新聞・折込広告・本・雑がみ・古布類（戸別収集）"}


def region(b):
    return f"{TRIAL[b]}ブロック（試行区域）" if b in TRIAL else f"{b}ブロック"


REGIONS = [region(b) for b in sorted(range(1, 16), key=lambda b: (TRIAL.get(b, b), b > 10))]


def nfkc(s):
    return unicodedata.normalize("NFKC", str(s)).strip()


def load(folder, name):
    return json.loads((Path(folder) / name).read_text(encoding="utf-8-sig"))


def download(year, dest, web, plan):
    for n in NEED:
        raw = web.get(DATA + n)
        try:
            d = json.loads(web.text(raw).lstrip("﻿"))
        except ValueError:
            plan.problem(f"{DATA}{n} が JSON ではありません（検索システムがかわった？）")
            continue
        if n == "calen.json" and not any(x.get("hiduke", "").startswith(f"{year}/04/01") for x in d):
            plan.problem(f"{DATA}{n} に {year}年4月1日がありません（まだ {year}年度の日程になっていない？）")
        plan.add(DATA + n, dest / n, raw)


def area_name(town, part):
    p = nfkc(part).replace("~", "～")
    p = re.sub(r"\s+", "", p)
    if p == "全域":
        return town
    if p.startswith(town):
        return p
    return town + p


def say(dates):
    wd = sorted({d.weekday() for d in dates})
    n = len(dates)
    if n >= 45 * len(wd):
        return f"毎週{'・'.join(WD[w] for w in wd)}曜日"
    return f"隔週{'・'.join(WD[w] for w in wd)}曜日（カレンダーのとおり）"


def make_calendar(folder, year):
    cal = load(folder, "calen.json")
    banchi = load(folder, "banchi.json")
    yomi = {r["aname"]: r["akana"] for r in load(folder, "cyome.json")}
    first, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    problems = []
    dates = {}
    for x in cal:
        d = dt.date.fromisoformat(x["hiduke"].replace("/", "-"))
        if first <= d <= last:
            dates[d] = x
    if len(dates) != (last - first).days + 1:
        raise ValueError(f"calen.json に {year}年度の日がそろっていません（{len(dates)}日）")
    schedules = {}
    for b in range(1, 16):
        days, seen = {}, collections.defaultdict(list)
        for d, x in sorted(dates.items()):
            lab = x.get(f"B{b}", "")
            if not lab:
                continue
            if lab not in LABEL:
                problems.append(f"B{b} {d}：知らない札「{lab}」")
                continue
            if lab == "不本新" and b != 1:
                problems.append(f"B{b} {d}：「不本新」は1ブロックだけのはず")
            md = d.isoformat()[5:]
            if md >= OFF[0] or md <= OFF[1]:
                problems.append(f"B{b} {d}：年末年始なのに収集がある")
            days[d.isoformat()] = [LABEL[lab]]
            seen[LABEL[lab]].append(d)
        if set(seen) != set(CATS):
            problems.append(f"B{b}：区分がそろっていない {sorted(seen)}")
        what = dict(WHAT, **(WHAT_B1 if b == 1 else {}), **(WHAT_TRIAL if b in TRIAL else {}))
        rules = {c: f"{say(seen[c])}：{what[c]}" for c in CATS if c in seen}
        schedules[region(b)] = {"rules": rules, "days": days, "moved": {}}
    areas, names = [], collections.Counter()
    for r in banchi:
        b = int(r["nblock"])
        if b not in range(1, 16):
            problems.append(f"知らないブロック：{r}")
            continue
        town = nfkc(r["aserialnname"])
        n = area_name(town, r["nname"])
        names[(region(b), n)] += 1
        y = yomi.get(r["aserialnname"]) or kana.yomi(town)
        areas.append({"r": region(b), "n": n, "s": region(b), "y": y})
    for (rg, n), k in names.items():
        if k > 1:
            problems.append(f"{rg}に同じ名前の地区が {k} 行：{n}")
    print(f"藤沢市：地区 {len(areas)}（ブロック {len(schedules)}。うち試行区域 {sum(1 for a in areas if '試行' in a['r'])}）")
    if problems:
        for p in problems[:40]:
            print("  ！", p)
        raise ValueError(f"検索システムのデータと合わないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
