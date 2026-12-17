"""大阪府 東大阪市（27227）：「ごみの地区別収集日程表」と「年末年始の家庭ごみ・資源ごみなどの収集」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

東大阪市の収集日は、町丁（丁目・番で分かれるところもある）ごとに曜日で決まっている。
  ・表：冊子「ごみの分け方・出し方（保存版）」（令和8年4月改訂）17〜20ページ「ごみの地区別収集日程表（五十音順）」。
    列は「町丁名・事業所・家庭ごみ・缶・びん・不燃小物・プラ・ペット・小動物の収集」。冊子は画像だけの PDF なので、
    目で書き写した（nittei.tsv）。市のページ「ごみの地区別収集日程表」の PDF（2023年2月作成）と英語版（2022年11月）とも
    同じ表で、英語版の文字（町丁名・曜日）と1行ずつ見くらべた（ちがいは英語版の文字の取り出しで崩れた3行だけ）。
  ・家庭ごみは「月・木」か「火・金」（毎週）。プラスチック製容器包装は毎週1回（月・火・木・金のどれか）。
    あきかん・あきびん、もえない小物（不燃の小物）、ペットボトルは「第1・3水」「第2・4水」（その月の1回目・3回目の水曜日。
    冊子：「その月に最初に到来する水曜日を第1水曜日」「第5水曜日は、ごみの収集はありません」）。
  ・祝日も収集する（冊子の表紙「収集日が祝日でも収集します」）。
  ・年末年始：市のページ「年末年始の家庭ごみ・資源ごみなどの収集」（例年11月ごろ）の「12月30日から1月3日まで、収集はありません」。
    表（家庭ごみの曜日ごとの、家庭ごみ・あきかん・あきびん・不燃の小物・ペットボトルの年末最終と年始開始、
    プラスチック製容器包装の曜日ごとの年末最終と年始開始）を読み、曜日どおりに作った日と見くらべる（ちがえば止まる）。
  ・表の（※）の地区（8）は「一部収集日が異なります」とだけあるので、表の曜日のまま入れ、地区の説明に書く。
    友井5丁目6 は表のプラ・ペットの欄が空いている（※）ので、プラ・ペットは入れない（説明に書く）。
  ・大型マンション（おおむね50戸以上でバケット収集）は収集日が異なる場合がある（画面下に書く）。

フォルダ（元データ/27_大阪府/27227_東大阪市/<年度>年度/）に置くもの:
  ごみの分け方・出し方.pdf … https://www.city.higashiosaka.lg.jp/0000030162.html の「ごみの分け方・出し方(保存版)」（表の元。書き写しと同じ版か確かめる）
  年末年始.html            … https://www.city.higashiosaka.lg.jp/0000043268.html（ページの番号は年ごとに変わることがある）
"""
import datetime as dt
import hashlib
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.higashiosaka.lg.jp"
BOOK_PAGE = SITE + "/0000030162.html"
YE_PAGE = SITE + "/0000043268.html"
GOMI_TOP = SITE + "/category/14-4-11-0-0-0-0-0-0-0.html"
PERENNIAL = True
NEED = ["ごみの分け方・出し方.pdf", "年末年始.html"]
TSV = HERE / "nittei.tsv"
# 書き写した冊子（令和8年4月改訂）の PDF の SHA-256。冊子が新しくなったら、表を見直して書き写しとこの値を直す
BOOK_SHA256 = "731bd415f5e3d705471fcfb4c8481476513d967f686a9297ecee9eafb169d851"
CATS = ["家庭", "缶びん", "不燃", "プラ", "ペット"]
SAY = {"家庭": "家庭ごみ", "缶びん": "あきかん・あきびん", "不燃": "もえない小物", "プラ": "プラ", "ペット": "ペットボトル"}
WD = "月火水木金土日"
DEFAULT_OFF = ("12-30", "01-03")   # 年末年始のお知らせがまだないときの控え（令和8年度のお知らせと同じ）
CUT_CAT = {"不燃": [13, 0]}        # もえない小物は午後1時まで（ほかは朝9時まで。city.js の cut）
OFFICE = {"東部": "東部環境事業所 072-984-8005", "中部": "中部環境事業所 072-963-3210",
          "西部": "西部環境事業所 06-6722-2994", "北部": "北部環境事業所 06-6789-1851"}
# 「上記以外」「下記以外」の行：表のどの行のことか（表の並びのとおり）
EXCEPT = {"新喜多 上記以外": "新喜多2丁目6-9～6-23 以外の新喜多",
          "永和 上記以外": "永和1丁目1～14 以外の永和",
          "大蓮東 上記以外": "大蓮東1・2丁目・4丁目12～14 以外の大蓮東",
          "中鴻池町 上記以外": "中鴻池町3丁目3，4，11，12 以外の中鴻池町",
          "長田西1丁目（下記以外）・2丁目": "長田西1丁目は 4-11～4-15 以外"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def text(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def town_of(s):
    """行の名前 → 町名（数字・かっこ・空白の前まで）"""
    return re.split(r"[（( 0-9０-９]", s)[0]


# ---------------- 地区別収集日程表（書き写し） ----------------
def parse_day(cell, where):
    """「月・木」→ ("w", (0,3))、「第1・3水」→ ("n", (1,3), 2)、空 → None"""
    c = cell.strip()
    if not c:
        return None
    m = re.fullmatch(r"第([1-4])・([1-4])(.)", c)
    if m and m[3] in WD:
        return ("n", (int(m[1]), int(m[2])), WD.index(m[3]))
    ws = c.split("・")
    if all(len(w) == 1 and w in WD for w in ws):
        return ("w", tuple(sorted(WD.index(w) for w in ws)))
    raise ValueError(f"{where}：曜日が読めません「{cell}」")


def read_table():
    rows = []
    for no, line in enumerate(TSV.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        cs = line.split("\t")
        if len(cs) != 9:
            raise ValueError(f"nittei.tsv {no}行目の列の数がちがいます：{cs}")
        name, office, *days, animal, mark = cs
        if office not in OFFICE or animal not in OFFICE:
            raise ValueError(f"nittei.tsv {no}行目の事業所が読めません：{cs}")
        d = {c: parse_day(v, f"nittei.tsv {no}行目 {name} {SAY[c]}") for c, v in zip(CATS, days)}
        rows.append({"name": name, "office": office, "days": d, "mark": mark == "※"})
    return rows


def check_rows(rows, problems):
    """表の決まり（家庭ごみの曜日で缶・びん・不燃・ペットの週が決まる）に合っているか"""
    pair = {(0, 3): ("n", (1, 3), 2), (1, 4): ("n", (2, 4), 2)}
    other = {("n", (1, 3), 2): ("n", (2, 4), 2), ("n", (2, 4), 2): ("n", (1, 3), 2)}
    for r in rows:
        d = r["days"]
        if not d["家庭"] or d["家庭"][0] != "w" or d["家庭"][1] not in pair:
            problems.append(f"{r['name']}：家庭ごみが月・木か火・金でない")
            continue
        if d["缶びん"] != pair[d["家庭"][1]]:
            problems.append(f"{r['name']}：あきかん・あきびんの週が家庭ごみの曜日と合わない")
        if d["不燃"] != other[pair[d["家庭"][1]]]:
            problems.append(f"{r['name']}：もえない小物の週が家庭ごみの曜日と合わない")
        if d["ペット"] is not None and d["ペット"] != d["不燃"]:
            problems.append(f"{r['name']}：ペットボトルの週がもえない小物と合わない")
        if d["プラ"] is not None and (d["プラ"][0] != "w" or len(d["プラ"][1]) != 1):
            problems.append(f"{r['name']}：プラが週1回でない")
        if (d["プラ"] is None or d["ペット"] is None) and not r["mark"]:
            problems.append(f"{r['name']}：プラ・ペットの欄が空いているのに（※）がない")


def say(day):
    if day[0] == "w":
        return "毎週" + "・".join(WD[w] for w in day[1]) + "曜日"
    return "毎月" + "・".join(f"第{n}" for n in day[1]) + WD[day[2]] + "曜日"


def short(day):
    if day is None:
        return "-"
    return "".join(WD[w] for w in day[1]) if day[0] == "w" else "".join(map(str, day[1])) + WD[day[2]]


def dates(year, day, off):
    out = []
    if day is None:
        return out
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
    """郵便番号一覧の町名の読み（{町名: よみ}）"""
    p = HERE.parents[4] / "元データ" / "全国" / "郵便番号" / "県別" / "27_osaka.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "27227" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[nfkc(t)] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in nfkc(k))
    return out


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせ → {"off": (休みの最初, 最後), "家庭": {"月木": {区分: (年末最終, 年始開始)}}, "プラ": {曜日: (…)}}。その年のお知らせでなければ None"""
    t = Path(path).read_text(encoding="utf-8")
    body = nfkc(text(t)).replace(" ", "")
    if f"令和{year - 2018}年から令和{year - 2017}年にかけての年末と年始" not in body:
        return None
    m = re.search(r"12月(\d+)日から1月(\d+)日まで、収集はありません", body)
    if not m:
        raise ValueError("年末年始のお知らせに「12月○日から1月○日まで、収集はありません」がありません（決まりが変わったか確かめる）")
    off = (dt.date(year, 12, int(m[1])).isoformat(), dt.date(year + 1, 1, int(m[2])).isoformat())

    def day(s, y, mo, where):
        mm = re.fullmatch(rf"{mo}月(\d+)日\((.)曜日\)", s)
        if not mm:
            raise ValueError(f"年末年始の表の日付が読めません（{where}）：{s}")
        d = dt.date(y, mo, int(mm[1]))
        if WD[d.weekday()] != mm[2]:
            raise ValueError(f"年末年始の表の曜日が日付と合いません（{where}）：{s}")
        return d.isoformat()
    out = {"off": off, "家庭": {}, "プラ": {}}
    NAME = {"家庭ごみ": ("家庭",), "あきかん・あきびん": ("缶びん",), "不燃の小物・ペットボトル": ("不燃", "ペット")}
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        cap = re.search(r"<caption[^>]*>(.*?)</caption>", tb, re.S)
        cap = re.sub(r"\s", "", nfkc(text(cap[1]))) if cap else ""
        rows = [[re.sub(r"\s", "", nfkc(text(c))) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S)]
        mc = re.fullmatch(r"家庭ごみ収集日が(.)曜日・(.)曜日の地域", cap)
        if mc:
            g = out["家庭"].setdefault(mc[1] + mc[2], {})
            for r in rows[1:]:
                if len(r) != 3 or r[0] not in NAME:
                    raise ValueError(f"年末年始の表（{cap}）の行が読めません：{r}")
                for c in NAME[r[0]]:
                    g[c] = (day(r[1], year, 12, cap + r[0]), day(r[2], year + 1, 1, cap + r[0]))
        elif rows and rows[0] and rows[0][0] == "平常時の収集":
            for r in rows[1:]:
                mp = re.fullmatch(r"毎週(.)曜日収集の地域の方", r[0]) if r else None
                if not mp or len(r) != 3:
                    raise ValueError(f"年末年始のプラの表の行が読めません：{r}")
                out["プラ"][mp[1]] = (day(r[1], year, 12, r[0]), day(r[2], year + 1, 1, r[0]))
    if set(out["家庭"]) != {"月木", "火金"} or any(len(g) != 4 for g in out["家庭"].values()) or len(out["プラ"]) != 4:
        raise ValueError(f"年末年始の表が読めません：{out}")
    return out


def check_year_end(ye, year, off, problems):
    def around(day):
        ds = dates(year, day, off)
        return max(d for d in ds if d < off[0]), min(d for d in ds if d > off[1])
    for w2, g in ye["家庭"].items():
        hw = ("w", tuple(sorted(WD.index(x) for x in w2)))
        first = ("n", (1, 3), 2) if w2 == "月木" else ("n", (2, 4), 2)
        second = ("n", (2, 4), 2) if w2 == "月木" else ("n", (1, 3), 2)
        for c, day in (("家庭", hw), ("缶びん", first), ("不燃", second), ("ペット", second)):
            if around(day) != g[c]:
                problems.append(f"年末年始の表とちがう：家庭ごみ{w2}の地域の{SAY[c]} 表は {g[c]}、曜日どおりだと {around(day)}")
    for w, v in ye["プラ"].items():
        if around(("w", (WD.index(w),))) != v:
            problems.append(f"年末年始の表とちがう：プラ {w}曜日 表は {v}、曜日どおりだと {around(('w', (WD.index(w),)))}")


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    page = web.get(BOOK_PAGE)
    m = re.search(r'href="([^"]+\.pdf)"[^>]*>[^<]*ごみの分け方・出し方', web.text(page)) or \
        re.search(r'href="([^"]*30162/[^"]+\.pdf)"', web.text(page))
    if not m:
        plan.problem(f"{BOOK_PAGE} に「ごみの分け方・出し方(保存版)」の PDF が見つかりません")
    else:
        u = m[1] if m[1].startswith("http") else SITE + "/" + m[1].lstrip("./")
        plan.add(u, dest / "ごみの分け方・出し方.pdf", web.get(u))
    # 年末年始のお知らせ：ページの番号が年ごとに変わるので、ごみのページの一覧から名前で探す
    top = web.text(web.get(GOMI_TOP))
    m = re.search(r'href="([^"]+\.html)"[^>]*>\s*年末年始の家庭ごみ', top)
    u = (m[1] if m[1].startswith("http") else SITE + "/" + m[1].lstrip("./")) if m else YE_PAGE
    ye = web.text(web.get(u))
    if f"令和{year - 2018}年から令和{year - 2017}年" not in nfkc(ye):
        plan.problem(f"{u} がまだ令和{year - 2018}年度の年末年始になっていません（例年11月ごろ）")
    plan.add(u, dest / "年末年始.html", ye.encode("utf-8"))


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    book = folder / "ごみの分け方・出し方.pdf"
    if not book.exists():
        raise ValueError(f"{book} がありません")
    sha = hashlib.sha256(book.read_bytes()).hexdigest()
    if sha != BOOK_SHA256:
        raise ValueError("冊子「ごみの分け方・出し方」の PDF が、書き写した版（令和8年4月改訂）とちがいます。"
                         "17〜20ページの表を見直して nittei.tsv を直し、calendar.py の BOOK_SHA256 を新しい値にする：" + sha)
    ye = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = ye is None
    off = ye["off"] if ye else (f"{year}-{DEFAULT_OFF[0]}", f"{year + 1}-{DEFAULT_OFF[1]}")
    if tentative:
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。{off[0]}〜{off[1]} を休みとして作ります（仮）")
    problems = []
    rows = read_table()
    check_rows(rows, problems)
    if ye:
        check_year_end(ye, year, off, problems)

    zy = zip_yomi()
    schedules, areas, seen = {}, [], set()
    for r in rows:
        days = r["days"]
        s = "|".join(short(days[c]) for c in CATS)
        if s not in schedules:
            cats = [c for c in CATS if days[c]]
            sc = {"rules": {c: say(days[c]) for c in cats}, "days": {}, "moved": {}, "cutCat": CUT_CAT}
            for c in cats:
                for d in dates(year, days[c], off):
                    sc["days"].setdefault(d, []).append(c)
            sc["days"] = {k: [c for c in CATS if c in v] for k, v in sorted(sc["days"].items())}
            schedules[s] = sc
        name = r["name"]
        n = name.replace(" 上記以外", "（上記以外）")
        if n in seen:
            raise ValueError(f"同じ名前の地区ができます：{n}")
        seen.add(n)
        notes = []
        if name in EXCEPT:
            notes.append(EXCEPT[name])
        if r["mark"]:
            notes.append("（※）一部収集日が異なります。担当の環境事業所にお問い合わせください")
        if days["プラ"] is None or days["ペット"] is None:
            notes.append("表のプラ・ペットの欄は空いています")
        notes.append("担当：" + OFFICE[r["office"]])
        town = town_of(name)
        a = {"n": n, "s": s, "y": zy.get(town) or kana.yomi(town), "d": "。".join(notes)}
        areas.append(a)
    print(f"東大阪市：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}・年末年始の休み {off[0]}〜{off[1]}")
    if problems:
        for p in problems[:50]:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": list(off), "tentative": tentative}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    src = HERE.parents[4] / "元データ" / "27_大阪府" / "27227_東大阪市" / "2026年度"
    data = make_calendar(src, 2026)
    for a in data["areas"][:6]:
        print(a)
    for k, v in data["schedules"].items():
        print(k, v["rules"], len(v["days"]))
