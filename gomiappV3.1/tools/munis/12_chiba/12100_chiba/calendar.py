"""千葉県 千葉市（12100）：市のページ「家庭ごみ・資源物の収集日」（区ごとの町丁名の表）と「年末・年始の家庭ごみ収集日をお知らせします」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

千葉市の収集日は、町丁名ごとに曜日で決まっている（政令指定都市。区は city.js の regions）。
  表の列：町丁名・可燃ごみ（週2回「月・木」）・資源物（びん・缶・ペットボトル 週1回「金」、古紙・布類 週1回「火」、
  木の枝・刈り草・葉 月2回「2・4水」）・不燃ごみ・有害ごみ（月2回「1・3水」）。
  「1・3水」は、その月の第1・第3水曜日（年末年始のチラシの書き方「第１･３水曜日」）。
  古紙と布類、不燃ごみと有害ごみは同じ日（表の1つの列）。カレンダーには市の表のとおり両方の札を出す。
  祝日も収集する（ページ「年末年始を除き、祝日も収集を行います」）。日曜日は収集なし。
  表の注（※）：
    ・美浜区 打瀬1～3丁目：ごみステーションでの収集は資源物（木の枝・刈り草・葉を除く）と有害ごみだけ（可燃ごみ・木の枝の列は「※」）。
      → 可燃ごみ・木の枝・不燃ごみは入れず、不燃ごみ・有害ごみの列の曜日は有害ごみだけにする。
    ・若葉区 若松台1～3丁目：古紙・布類の列が「金※」。注は「若松台2丁目の資源物（古紙・布類）の収集日は、地域の町内自治会へ」。
      → 市の表の1行のまま（金曜日）入れ、地区の説明（d）に注を書く（決まり A1：市の表より細かく分けない）。
    ・美浜区 若葉3丁目：木の枝の列が「-」（収集なし）。
  ・年末年始：お知らせのページの表（区分ごとの「収集最終日」「収集開始日」。可燃ごみは月・木／火・金／水・土で別）。
    書いてある曜日がその年の日付と合うかで、前の年度のお知らせかを見分ける。

フォルダ（元データ/12_千葉県/12100_千葉市/<年度>年度/）に置くもの:
  収集日.html  … https://www.city.chiba.jp/kankyo/junkan/shushugyomu/shushubi.html
  年末年始.html … https://www.city.chiba.jp/kankyo/junkan/shushugyomu/30nennmatunennsigomi.html（例年10〜11月ごろ更新）
  （見くらべ用：年末年始の回覧チラシ nennmatunennsir8.pdf、冊子の収集日一覧のページ shushubi.pdf）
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

SITE = "https://www.city.chiba.jp"
PAGE = SITE + "/kankyo/junkan/shushugyomu/shushubi.html"
YE_PAGE = SITE + "/kankyo/junkan/shushugyomu/30nennmatunennsigomi.html"
NEED = ["収集日.html", "年末年始.html"]
PERENNIAL = True
# 表の列（町丁名のあと）→ カレンダーの区分
COLS = [("可燃", ["可燃"]), ("びん", ["びん"]), ("古紙布類", ["古紙", "布類"]), ("枝", ["枝"]), ("不燃有害", ["不燃", "有害"])]
CATS = ["可燃", "びん", "古紙", "布類", "枝", "不燃", "有害"]
SAY = {"可燃": "可燃", "びん": "びん缶ペット", "古紙布類": "古紙布類", "枝": "木の枝", "不燃有害": "不燃有害"}
WD = "月火水木金土日"
WARDS = ["中央区", "花見川区", "稲毛区", "若葉区", "緑区", "美浜区"]
WARD_CODE = {w: f"1210{i + 1}" for i, w in enumerate(WARDS)}
# ふつうの回数（週の曜日の数・月の回数）。ちがう行は表の注で確かめたものだけ通す
NORMAL = {"可燃": (2, None), "びん": (1, None), "古紙布類": (1, None), "枝": (1, 2), "不燃有害": (1, 2)}
# 表の注（※）で、ふつうとちがう行（区, 町丁名）→ 地区の説明・区分の扱い
NOTES = {
    ("美浜区", "打瀬1丁目"): "ごみステーションでの収集は資源物（木の枝・刈り草・葉を除く）と有害ごみだけです（市の表の注）。",
    ("美浜区", "打瀬2・3丁目"): "ごみステーションでの収集は資源物（木の枝・刈り草・葉を除く）と有害ごみだけです（市の表の注）。",
    ("若葉区", "若松台1～3丁目"): "若松台2丁目の古紙・布類の収集日は、地域の町内自治会へお問い合わせください（市の表の注）。",
    ("美浜区", "若葉3丁目"): "木の枝・刈り草・葉の収集はありません（市の表の「-」）。",
}
UTASE = {("美浜区", "打瀬1丁目"), ("美浜区", "打瀬2・3丁目")}
# 年末年始のお知らせの「収集区分」→ 表の列（可燃ごみは曜日で分かれる）
YE_ROWS = {"古紙・布類": "古紙布類", "びん・缶・ペットボトル": "びん", "木の枝・刈り草・葉": "枝", "不燃・有害ごみ": "不燃有害"}

# 町名の読み（pykakasi では読みちがえるもの）。郵便番号一覧の読みにない町だけ書く
YOMI = {}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    return H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "", c))).replace("　", " ").strip()


# ---------------- 曜日の表 ----------------
def parse_rule(text):
    """「月・木」→ {"w": [0, 3]}、「2・4水」→ {"w": [2], "n": [2, 4]}、「※」「-」→ None（収集なし）"""
    t = re.sub(r"[\s※]", "", nfkc(text))
    if t in ("", "-"):
        return None
    m = re.fullmatch(r"(\d)・(\d)([月火水木金土])", t)
    if m:
        return {"w": [WD.index(m[3])], "n": [int(m[1]), int(m[2])]}
    if re.fullmatch(r"[月火水木金土](・[月火水木金土])*", t):
        return {"w": [WD.index(x) for x in t.split("・")]}
    raise ValueError(f"曜日が読めません：「{text}」")


def say(rule):
    ws = "・".join(WD[w] for w in rule["w"])
    return f"毎月第{rule['n'][0]}・第{rule['n'][1]}{ws}曜日" if "n" in rule else f"毎週{ws}曜日"


def hits(rule, d):
    return d.weekday() in rule["w"] and ("n" not in rule or (d.day - 1) // 7 + 1 in rule["n"])


def read_page(folder):
    """収集日.html → [{"r": 区, "n": 町丁名, "vals": [5つの曜日の文]}]"""
    t = (folder / "収集日.html").read_text(encoding="utf-8")
    parts = re.split(r"【(.{1,3}区)】", t)
    rows, seen = [], []
    for i in range(1, len(parts), 2):
        ward = parts[i]
        if ward not in WARDS or ward in seen:
            continue
        m = re.search(r"<table.*?</table>", parts[i + 1], re.S)
        if not m:
            raise ValueError(f"{ward}の表が見つかりません")
        seen.append(ward)
        head = ""
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S):
            cells = [cell_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(cells) == 7 and len(cells[0]) == 1:       # 先頭に五十音の列（「あ」）がある行
                cells = cells[1:]
            if "町丁名" in cells or len(cells) < 6:
                head += re.sub(r"\s", "", "".join(cells))
                continue
            if len(cells) != 6:
                raise ValueError(f"{ward}の行が読めません：{cells}")
            rows.append({"r": ward, "n": cells[0], "vals": cells[1:]})
        want = "町丁名可燃ごみ資源物不燃ごみ・有害ごみびん・缶・ペットボトル古紙・布類木の枝・刈り草・葉"
        if head != want:
            raise ValueError(f"{ward}の表の見出しがちがいます：{head}")
    if seen != WARDS:
        raise ValueError(f"区の表がそろっていません：{seen}")
    return rows


def zip_yomi():
    """郵便番号一覧の町名の読み（区のコード → {町名: よみ}）"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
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
    """「稲荷町1～3丁目」「検見川町1～3・5丁目」→ 町名（読みのため）"""
    return re.split(r"[0-9（(※\s]", nfkc(n))[0]


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせの表 → {列 or "可燃:月・木": (休みの最初の日, 最後の日)}。その年度のお知らせでなければ None"""
    t = re.sub(r"<style.*?</style>", "", Path(path).read_text(encoding="utf-8"), flags=re.S)
    out = {}
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            cells = [nfkc(cell_text(c)) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            cells = [c for c in cells if c]
            # 「1月4日(月曜日)から※1月4日(月曜日)のコンテナ等の配布日は…」のように注がつくセルもある（頭の日付だけ見る）
            ms = [re.match(r"(\d+)月(\d+)日\((.)曜日\)(まで|から)", c.replace(" ", "")) for c in cells]
            dates = [m for m in ms if m]
            if len(dates) != 2:
                continue
            first = next(i for i, m in enumerate(ms) if m)
            label = re.sub(r"\s", "", cells[first - 1]) if first else ""
            got = []
            for m in dates:
                mo, da = int(m[1]), int(m[2])
                d = dt.date(year if mo >= 4 else year + 1, mo, da)
                if WD[d.weekday()] != m[3]:
                    return None          # 曜日が合わない → ほかの年度のお知らせ
                got.append(d)
            if dates[0][4] != "まで" or dates[1][4] != "から":
                raise ValueError(f"年末年始の行が読めません：{cells}")
            off = ((got[0] + dt.timedelta(days=1)).isoformat(), (got[1] - dt.timedelta(days=1)).isoformat())
            m = re.fullmatch(r"可燃ごみ\(([月火水木金土])・([月火水木金土])曜日\)", label)
            if m:
                out[f"可燃:{m[1]}・{m[2]}"] = off
            elif label in YE_ROWS:
                out[YE_ROWS[label]] = off
            else:
                raise ValueError(f"年末年始の表の区分が読めません：{label}")
    want = {"可燃:月・木", "可燃:火・金", "可燃:水・土"} | set(YE_ROWS.values())
    if set(out) != want:
        raise ValueError(f"年末年始の表が読めません（読めた区分：{sorted(out)}）")
    return out


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    if "家庭ごみ・資源物の収集日一覧" not in page:
        plan.problem(f"{PAGE} に収集日一覧が見つかりません（ページがかわった？）")
    plan.add(PAGE, dest / "収集日.html", page.encode("utf-8"))
    ye = web.text(web.get(YE_PAGE))
    if f"令和{year - 2018}年度" not in nfkc(ye) and f"nennmatunennsir{year - 2018}" not in ye:
        plan.problem(f"{YE_PAGE} がまだ令和{year - 2018}年度の年末年始になっていません（例年10〜11月ごろ）")
    plan.add(YE_PAGE, dest / "年末年始.html", ye.encode("utf-8"))


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    off = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = off is None
    if tentative:
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。12/31〜1/3 を休み（未定）として作ります")
        d = (f"{year}-12-31", f"{year + 1}-01-03")
        off = {k: d for k in ["可燃:月・木", "可燃:火・金", "可燃:水・土"] + list(YE_ROWS.values())}
    zy = zip_yomi()
    rows = read_page(folder)
    problems, schedules, areas, names = [], {}, [], set()
    for r in rows:
        key = (r["r"], r["n"])
        rules = {c: parse_rule(v) for (c, _), v in zip(COLS, r["vals"])}
        odd = []
        for c, (nw, nn) in NORMAL.items():
            x = rules[c]
            if x is None or len(x["w"]) != nw or (nn and len(x.get("n", [])) != nn) or (not nn and "n" in x):
                odd.append(c)
        if odd and key not in NOTES:
            problems.append(f"{r['r']} {r['n']}：回数がいつもとちがう {r['vals']}")
        if any("※" in v or v.strip() == "-" for v in r["vals"]) and key not in NOTES:
            problems.append(f"{r['r']} {r['n']}：表に注（※・-）があるが、NOTES にない {r['vals']}")
        cat_of = {c: list(cs) for c, cs in COLS}
        if key in UTASE:
            cat_of["不燃有害"] = ["有害"]      # 不燃ごみ・有害ごみの列の曜日は、有害ごみだけ
        parts = []
        for c, _ in COLS:
            x = rules[c]
            if x is None:
                continue
            label = "有害" if cat_of[c] == ["有害"] else SAY[c]
            parts.append(f"{label}:{say(x).replace('毎週', '').replace('毎月', '').replace('曜日', '')}")
        name = "／".join(parts)
        if name not in schedules:
            kanen = "可燃:" + "・".join(WD[w] for w in rules["可燃"]["w"]) if rules["可燃"] else None
            days = {}
            x, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
            while x <= end:
                k = x.isoformat()
                cs = []
                for c, _ in COLS:
                    rule = rules[c]
                    if not rule or not hits(rule, x):
                        continue
                    o = off[kanen] if c == "可燃" else off[c]
                    if o[0] <= k <= o[1]:
                        continue
                    cs += cat_of[c]
                if cs:
                    days[k] = cs
                x += dt.timedelta(days=1)
            rl = {}
            for c, _ in COLS:
                if rules[c]:
                    for cc in cat_of[c]:
                        rl[cc] = say(rules[c])
            schedules[name] = {"rules": rl, "days": days, "moved": {}}
        if key in names:
            problems.append(f"{r['r']}に同じ名前の行：{r['n']}")
        names.add(key)
        base = town_base(r["n"])
        y = YOMI.get(base) or zy.get(WARD_CODE[r["r"]], {}).get(base) or kana.yomi(base)
        a = {"r": r["r"], "n": r["n"], "s": name, "y": y}
        if key in NOTES:
            a["d"] = NOTES[key]
        areas.append(a)
    miss = [k for k in NOTES if k not in names]
    if miss:
        problems.append(f"NOTES の行が表にありません：{miss}")
    got = {w: sum(1 for a in areas if a["r"] == w) for w in WARDS}
    print(f"千葉市：地区 {len(areas)}（{got}）・収集日の組み合わせ {len(schedules)}")
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    lo = min(v[0] for v in off.values())
    hi = max(v[1] for v in off.values())
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [lo, hi], "tentative": tentative}}
