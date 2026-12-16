"""大阪府 堺市（27140）：「町名別収集曜日一覧」（区ごとの HTML 7ページ）と「年末年始のごみ収集について」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

堺市の収集日は、町名（丁・街区・番地で分かれるところもある）ごとに曜日で決まっている（政令指定都市。区は city.js の regions）。
  ・曜日：区ごとの「町名別収集曜日一覧」https://www.city.sakai.lg.jp/kurashi/gomi/gomi_recy/bunbetsu/chomeiichiran/
    表の列は「町名・生活ごみ・缶・びん・ペットボトル・プラ容器包装・小型金属」。
      生活ごみ「月曜日・木曜日」（毎週2回）、プラ容器包装「土曜日」（毎週1回）、
      缶・びん／ペットボトル「1･3回目水曜日」（その月の1回目と3回目の水曜日）、小型金属「2回目木曜日」（その月の2回目の木曜日）。
  ・アプリの地区は、表の1行（市の書き方のまま。「浅香山町1から3丁」「旭通1から2街区」「小阪（ただし、136の1を除く）」）。
    行の名前が長い（番地を並べた）行は、地区名を「町名（ちがう区分の曜日）」にして、行の名前を説明（d）に書く（大阪市と同じ形）。
  ・祝日も曜日どおり収集する。年始（1月1日〜3日）は収集しない（代わりの日もない）。
    根拠：市のページ「家庭から出るごみの出し方」の表（休日・備考は「年始（1月1日から1月3日）は収集停止」だけ）と、
    「年末年始のごみ収集について」の「1月1日から3日に収集が当たっている地域の代替収集は行いません」。
  ・年末年始：「年末年始のごみ収集について」の表（生活ごみ 曜日ごとの年末・年始の収集日、プラスチック製容器包装、缶・びん、ペットボトル、小型金属）
    を読み、曜日どおりに作った日と見くらべる（ちがえば止まる）。

フォルダ（元データ/27_大阪府/27140_堺市/<年度>年度/）に置くもの:
  曜日一覧/<ページ>.html … 上の区ごとのページ（7区）
  年末年始.html          … https://www.city.sakai.lg.jp/kurashi/gomi/gomi_recy/bunbetsu/nenmatsu_gomi.html（例年12月はじめに更新）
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

SITE = "https://www.city.sakai.lg.jp"
LIST = SITE + "/kurashi/gomi/gomi_recy/bunbetsu/chomeiichiran/"
YE_PAGE = SITE + "/kurashi/gomi/gomi_recy/bunbetsu/nenmatsu_gomi.html"
PERENNIAL = True
# 区（ページの名前 → (区の名前, 区のコード)）。並びは区のコード順
WARDS = {"youbiichirannsakaikubann": ("堺区", "27141"), "nakakkushuushuuyoubi": ("中区", "27142"),
         "youbiichirannhigashikubann": ("東区", "27143"), "nishi": ("西区", "27144"),
         "youbiichirannminami": ("南区", "27145"), "youbiichirannkita": ("北区", "27146"),
         "youbiichirannmihara": ("美原区", "27147")}
NEED = [f"曜日一覧/{w}.html" for w in WARDS] + ["年末年始.html"]
# 表の列 → アプリの区分（city.js の cats）。並びはカレンダーの順
HEAD = ["生活ごみ", "缶・びん", "ペットボトル", "プラ容器包装", "小型金属"]
CATS = ["生活", "缶びん", "ペット", "プラ", "金属"]
SAY = {"生活": "生活ごみ", "缶びん": "缶・びん", "ペット": "ペットボトル", "プラ": "プラ", "金属": "小型金属"}
WD = "月火水木金土日"
DEFAULT_OFF = ("01-01", "01-03")   # 年末年始のお知らせが読めないときの控え（市のページ「家庭から出るごみの出し方」の決まり）
# 生活ごみは「収集日当日に。地域によっては朝6時から収集」（案内看板・分別大辞典5ページ）。資源は朝8時まで（city.js の cut）
CUT_CAT = {"生活": [6, 0]}
LONG = 40                          # これより長い行の名前は、説明（d）に回す


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def text(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<br[^>]*>", " ", s)))).strip()


def tidy(s):
    """町名の行：全角・半角をそろえ、かっこは全角に"""
    s = nfkc(s).replace("(", "（").replace(")", "）")
    s = re.sub(r"\s+", "", s)
    return s


def town_of(s):
    """行の名前 → 町名（数字・かっこの前まで）"""
    return re.split(r"[（0-9]", s)[0]


# ---------------- 町名別収集曜日一覧 ----------------
def parse_day(cell, where):
    """「月曜日・木曜日」→ ("w", (0,3))、「1･3回目水曜日」→ ("n", (1,3), 2)"""
    c = nfkc(cell).replace("･", "・").replace(" ", "")
    m = re.fullmatch(r"([1-5](?:・[1-5])*)回目(.)曜日", c)
    if m:
        return ("n", tuple(int(x) for x in m[1].split("・")), WD.index(m[2]))
    ws = re.findall(r"(.)曜日", c)
    if ws and re.fullmatch(r"(.曜日・?)+", c) and all(w in WD for w in ws):
        return ("w", tuple(sorted(WD.index(w) for w in ws)))
    raise ValueError(f"{where}：曜日が読めません「{cell}」")


def read_ward(path):
    """区のページ → [(行の名前, {区分: 曜日})]"""
    t = Path(path).read_text(encoding="utf-8")
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cs = [text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        cs = [c for c in cs if not re.fullmatch(r"[ァ-ヶ]", c)]      # 行の頭の「ア」「イ」…（見出し）
        if not cs or cs[0] == "町名":
            if cs and [re.sub(r"\s", "", x) for x in cs[1:6]] != HEAD:
                raise ValueError(f"{Path(path).name} の表の見出しがちがいます：{cs}")
            continue
        if len(cs) != 6:
            raise ValueError(f"{Path(path).name} の行が読めません：{cs}")
        name = tidy(cs[0])
        rows.append((name, {c: parse_day(v, f"{Path(path).name} {name} {SAY[c]}") for c, v in zip(CATS, cs[1:])}))
    if not rows:
        raise ValueError(f"{Path(path).name} に収集曜日がありません")
    return rows


def say(day):
    if day[0] == "w":
        return "毎週" + "・".join(WD[w] for w in day[1]) + "曜日"
    return "毎月" + "・".join(f"第{n}" for n in day[1]) + WD[day[2]] + "曜日"


def short(day):
    return "".join(WD[w] for w in day[1]) if day[0] == "w" else "".join(map(str, day[1])) + WD[day[2]]


def label_day(day):
    """地区名のかっこに書く曜日：「月・木」「第2・4木」"""
    return "・".join(WD[w] for w in day[1]) if day[0] == "w" else "第" + "・".join(map(str, day[1])) + WD[day[2]]


def sched_name(days):
    """日程の名前（画面には出さない）：「月木|2・4水|1・3水|土|2木」＝生活|缶びん|ペット|プラ|金属"""
    return "|".join(short(days[c]) for c in CATS)


def dates(year, day, off):
    out = []
    x, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    while x <= end:
        k = x.isoformat()
        if not (off[0] <= k <= off[1]):
            if day[0] == "w" and x.weekday() in day[1]:
                out.append(k)
            elif day[0] == "n" and x.weekday() == day[2] and (x.day - 1) // 7 + 1 in day[1]:
                out.append(k)
        x += dt.timedelta(days=1)
    return out


def zip_yomi():
    """郵便番号一覧の町名の読み（区のコード → {町名: よみ}）"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "27_osaka.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out.setdefault(r["c"], {})[nfkc(t)] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in nfkc(k))
    return out


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせ → {"生活": {曜日: (年末最後, 年始最初)}, "プラ": (年末最後の日, 年始最初の日), "資源": 年末最後の日}。その年度のお知らせでなければ None"""
    t = Path(path).read_text(encoding="utf-8")
    title = nfkc(text(re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)[1]))
    if f"令和{year - 2018}年度" not in title:
        return None
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        rows.append([re.sub(r"\s", "", nfkc(text(c))) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)])

    def day(s, y, m, where):
        mm = re.match(r"(\d+)日\((.)曜\)", s)
        if not mm:
            raise ValueError(f"年末年始の表の日付が読めません（{where}）：{s}")
        d = dt.date(y, m, int(mm[1]))
        if WD[d.weekday()] != mm[2]:
            raise ValueError(f"年末年始の表の曜日が日付と合いません（{where}）：{s}")
        return d.isoformat()
    out = {"生活": {}}
    for r in rows:
        if len(r) >= 3 and re.fullmatch(r"(生活ごみ)?毎週(.)・(.)曜日", r[-3]):
            m = re.fullmatch(r"(生活ごみ)?毎週(.)・(.)曜日", r[-3])
            out["生活"][m[2] + m[3]] = (day(r[-2], year, 12, r[-3]), day(r[-1], year + 1, 1, r[-3]))
        elif r and r[0].startswith("プラスチック製容器包装"):
            out["プラ"] = (day(r[1], year, 12, r[0]), day(r[2], year + 1, 1, r[0]))
        elif r and r[0].startswith("缶・びん、ペットボトル、小型金属"):
            out["資源"] = day(r[1], year, 12, r[0])
    if len(out["生活"]) != 3 or "プラ" not in out or "資源" not in out:
        raise ValueError(f"年末年始の表が読めません：{out}")
    if "1月1日から3日に収集が当たっている地域の代替収集は行いません" not in nfkc(text(t)).replace(" ", ""):
        raise ValueError("年末年始のお知らせに「1月1日から3日…代替収集は行いません」がありません（決まりが変わったか確かめる）")
    return out


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    for w in WARDS:
        u = LIST + f"{w}.html"
        plan.add(u, dest / "曜日一覧" / f"{w}.html", web.get(u))
    ye = web.text(web.get(YE_PAGE))
    if f"令和{year - 2018}年度" not in nfkc(ye):
        plan.problem(f"{YE_PAGE} がまだ令和{year - 2018}年度の年末年始になっていません（例年12月はじめ）")
    plan.add(YE_PAGE, dest / "年末年始.html", ye.encode("utf-8"))


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    off = (f"{year + 1}-{DEFAULT_OFF[0]}", f"{year + 1}-{DEFAULT_OFF[1]}")
    ye = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = ye is None
    if tentative:
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。1/1〜1/3 を休みとして作ります（市の決まり）")
    problems = []
    if ye:
        # 生活ごみ：曜日ごとの年末最後・年始最初
        for w, (last, first) in ye["生活"].items():
            ds = dates(year, ("w", tuple(sorted(WD.index(x) for x in w))), off)
            lo = max(d for d in ds if d < off[0])
            hi = min(d for d in ds if d > off[1])
            if (lo, hi) != (last, first):
                problems.append(f"年末年始の表とちがう：生活ごみ {w}曜日 表は {last}・{first}、曜日どおりだと {lo}・{hi}")
        # プラ：表の日まで・表の日から「通常の収集曜日」→ そのあいだに収集日がないこと
        # 缶・びん、ペットボトル、小型金属：表の日まで通常 → その次の日から 1/3 まで収集日がないこと
        plast, pfirst = ye["プラ"]
        rlast = ye["資源"]
        for w in range(6):
            for d in dates(year, ("w", (w,)), off):
                if plast < d < pfirst:
                    problems.append(f"年末年始の表とちがう：プラ {WD[w]}曜日 {d}（表は {plast} まで・{pfirst} から）")
        for n in range(1, 5):          # 表にあるのは1〜4回目だけ
            for w in range(6):
                for d in dates(year, ("n", (n,), w), off):
                    if rlast < d <= off[1]:
                        problems.append(f"年末年始の表とちがう：缶・びん・ペットボトル・小型金属 {n}回目{WD[w]}曜日 {d}（表は {rlast} まで）")

    zy = zip_yomi()
    schedules, areas = {}, []
    for w, (ward, wcode) in WARDS.items():
        rows = read_ward(folder / "曜日一覧" / f"{w}.html")
        by_town = {}
        for name, days in rows:
            for c in ("生活",):
                if len(days[c][1]) != 2 or days[c][0] != "w":
                    problems.append(f"{ward}{name}：生活ごみが週2回でない")
            for c, k in (("缶びん", 2), ("ペット", 2), ("金属", 1)):
                if days[c][0] != "n" or len(days[c][1]) != k:
                    problems.append(f"{ward}{name}：{SAY[c]}が月{k}回でない")
            if days["プラ"][0] != "w" or len(days["プラ"][1]) != 1:
                problems.append(f"{ward}{name}：プラが週1回でない")
            by_town.setdefault(town_of(name), []).append((name, days))
        for town, rs in by_town.items():
            diff = [c for c in CATS if len({d[c] for _, d in rs}) > 1]
            used = set()
            for name, days in rs:
                s = sched_name(days)
                if s not in schedules:
                    schedules[s] = {"rules": {c: say(days[c]) for c in CATS}, "days": {}, "moved": {}, "cutCat": CUT_CAT}
                    for c in CATS:
                        for d in dates(year, days[c], off):
                            schedules[s]["days"].setdefault(d, []).append(c)
                    schedules[s]["days"] = {k: [c for c in CATS if c in v] for k, v in sorted(schedules[s]["days"].items())}
                n, d = name, ""
                if len(name) > LONG:
                    # ちがう区分の曜日を、同じ町のほかの行と見分けられるところまで書く（「陶器北（缶・びん 第2・4木）」）
                    label = ""
                    for k in range(1, len(diff) + 1):
                        label = "、".join(f"{SAY[c]} {label_day(days[c])}" for c in diff[:k])
                        if sum(1 for _, d2 in rs if all(d2[c] == days[c] for c in diff[:k])) == 1:
                            break
                    n, d = f"{town}（{label or '番地で分かれる'}）", name
                    if n in used:
                        raise ValueError(f"{ward}に同じ名前の地区ができます：{n}")
                used.add(n)
                y = zy.get(wcode, {}).get(town) or kana.yomi(town)
                a = {"r": ward, "n": n, "s": s, "y": y}
                if d:
                    a["d"] = d
                areas.append(a)
    names = {}
    for a in areas:
        names[(a["r"], a["n"])] = names.get((a["r"], a["n"]), 0) + 1
    for (r, n), k in names.items():
        if k > 1:
            problems.append(f"{r}に同じ名前の地区：{n}")
    print(f"堺市：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}・年始の休み {off[0]}〜{off[1]}")
    if problems:
        for p in problems[:50]:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": list(off), "tentative": tentative}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    src = Path(__file__).resolve().parents[5] / "元データ" / "27_大阪府" / "27140_堺市" / "2026年度"
    data = make_calendar(src, 2026)
    for a in data["areas"][:8] + [a for a in data["areas"] if "d" in a][:8]:
        print(a)
    print(list(data["schedules"].items())[0][1]["rules"])
