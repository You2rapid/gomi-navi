"""東京都 渋谷区（13113）：区のページ「ごみ収集日」の地域ごとの曜日の表（HTML）と、年末年始のお知らせ（PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 区のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

渋谷区の収集日は、町名・丁目（一部は番地）ごとに曜日で決まる。
  可燃ごみ 週2回・不燃ごみ 月1回（第1〜第4の○曜日。毎月29〜31日はない）・資源 週1回。祝日も収集する
  （区の「令和8年10月〜令和9年4月 資源とごみの収集日一覧表」で、10/12（スポーツの日）・11/23（勤労感謝の日）・1/11（成人の日）にも不燃ごみの日がある）。
  ・曜日：区のページ「ごみ収集日」の「地域ごとの収集日（曜日）」の表と「繁華街地域の収集日（曜日）」の表（HTML）。
    繁華街地域は朝7時30分まで（ふつうは朝8時まで）。表の「（一部地域）」の行は、その町のうち繁華街地域の部分の曜日（町のほかの部分とちがうことがある）。
    繁華街地域の詳しい範囲は区が公表していない（清掃事務所に問い合わせ）ので、地区を別にして、地区名に「（繁華街地域）」と付ける。
  ・年末年始：区のお知らせ「年末年始 資源回収とごみ収集のお知らせ」（PDF）の「令和○年12月31日（○曜日）から令和○年1月3日（○曜日）」は休み。
    裏面の地域ごとの「年内最終日」「年始開始日」（可燃・不燃・資源）を全地域くらべる。
    1月の不燃ごみの日が 1/1〜1/3 にあたる地域は、お知らせの年始開始日（※の日。ふだんとちがう曜日）に移す。
    お知らせがその年度のものでなければ、12/28〜1/4 を「未定」にする。

フォルダ（元データ/13_東京都/13113_渋谷区/<年度>年度/）に置くもの:
  収集日.html          … https://www.city.shibuya.tokyo.jp/kurashi/gomi/kateigomi/gomid.html
  年末年始.html        … https://www.city.shibuya.tokyo.jp/kurashi/gomi/kateigomi/nenmatunenshi_gomid.html
  年末年始.pdf         … 上のページの「年末年始 資源回収とごみ収集のお知らせ（全地域の収集日一覧が記載されています。）」
  （見くらべ用に、収集曜日一覧表.pdf・収集日一覧表_<期間>.pdf（不燃ごみの日付の一覧）も置いた）
"""
import datetime as dt
import html
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.shibuya.tokyo.jp"
PAGE = SITE + "/kurashi/gomi/kateigomi/gomid.html"
YE_PAGE = SITE + "/kurashi/gomi/kateigomi/nenmatunenshi_gomid.html"
NEED = ["収集日.html", "年末年始.html", "年末年始.pdf"]
WD = "月火水木金土日"
CATS = ["可燃", "不燃", "資源"]
CUT_HANKA = [7, 30]                 # 繁華街地域
TENTATIVE = ("12-28", "01-04")      # 年末年始のお知らせがないときの「未定」の期間

# 地区の読み（pykakasi では読みちがえる町名。郵便番号一覧の読みで確かめた）
YOMI = {"鶯谷町": "うぐいすだにちょう", "神山町": "かみやまちょう", "桜丘町": "さくらがおかちょう", "神泉町": "しんせんちょう",
        "代官山町": "だいかんやまちょう", "富ヶ谷": "とみがや", "南平台町": "なんぺいだいちょう", "鉢山町": "はちやまちょう",
        "初台": "はつだい", "本町": "ほんまち", "元代々木町": "もとよよぎちょう", "代々木神園町": "よよぎかみぞのちょう"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).replace("～", "〜").replace("~", "〜").replace("　", " ").strip()


def cell(s):
    return re.sub(r"\s+", "", nfkc(html.unescape(re.sub(r"<[^>]+>", "", s))))


def page_text(path):
    t = Path(path).read_text(encoding="utf-8")
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", t, flags=re.S)
    return nfkc(html.unescape(re.sub(r"<[^>]+>", " ", t)))


# ---------------- 区のページの表を読む ----------------
def read_tables(path):
    """収集日.html → [{"town","chome","可燃","不燃","資源","hanka"}]（hanka：繁華街地域の表の行）"""
    t = Path(path).read_text(encoding="utf-8")
    cut = t.find("繁華街地域の収集日")
    if cut < 0:
        raise ValueError("収集日.html に「繁華街地域の収集日」の表がありません（ページが変わった？）")
    rows = []
    for part, hanka in ((t[:cut], False), (t[cut:], True)):
        n0 = len(rows)
        for tb in re.findall(r"<table.*?</table>", part, flags=re.S):
            for tr in re.findall(r"<tr.*?</tr>", tb, flags=re.S):
                cs = [cell(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S)]
                cs = [c for c in cs if c != ""] if len(cs) > 6 else cs
                if len(cs) < 6 or cs[1] == "町名":
                    continue
                rows.append({"town": cs[1], "chome": "" if cs[2] in ("―", "-", "‐") else cs[2],
                             "可燃": cs[3], "不燃": cs[4], "資源": cs[5], "hanka": hanka})
        if len(rows) == n0:
            raise ValueError(f"収集日.html の{'繁華街地域の' if hanka else ''}表が読めません")
    return rows


def parse_rule(cat, s):
    """「水曜日・土曜日」→ {(2,None),(5,None)}、「第2月曜日」→ {(0,2)}"""
    out = set()
    for part in s.split("・"):
        m = re.fullmatch(r"(?:第(\d))?([月火水木金土日])曜日", part.strip())
        if not m:
            raise ValueError(f"{cat}の曜日が読めない：{s}")
        out.add((WD.index(m[2]), int(m[1]) if m[1] else None))
    if cat == "不燃" and (len(out) != 1 or any(k is None for _, k in out)) or cat != "不燃" and any(k for _, k in out):
        raise ValueError(f"{cat}の曜日の形がいつもとちがう：{s}")
    return frozenset(out)


def say(cat, rule):
    if cat == "不燃":
        (w, k), = rule
        return f"第{k}{WD[w]}曜日（月1回）"
    return "毎週" + "・".join(WD[w] for w, _ in sorted(rule)) + "曜日"


def hits(rule, d):
    return any(d.weekday() == w and (k is None or (d.day - 1) // 7 + 1 == k) for w, k in rule)


def area_name(r):
    """「渋谷」「1〜3丁目（注）」→「渋谷1〜3丁目」、繁華街の「（一部地域）」→「（繁華街地域）」"""
    town = re.sub(r"\((注|一部地域)\)", "", r["town"])
    ch = re.sub(r"\((注|一部地域)\)", "", r["chome"])
    ch = re.sub(r"\((.*?)\)", r"（\1）", ch)
    part = "(一部地域)" in r["town"] + r["chome"]
    return town, town + ch + ("（繁華街地域）" if part else "")


# ---------------- 年末年始のお知らせ（PDF）----------------
def norm_key(s):
    """地域名をくらべる形に：「上 原」「１丁目・２丁目」→「上原1・2丁目」"""
    s = re.sub(r"[\s★]", "", nfkc(s))
    s = re.sub(r"(\d+)丁目(?=[・〜])", r"\1", s)
    s = s.replace("(一部地域)", "").replace("(", "（").replace(")", "）")
    s = s.replace("除く", "を除く").replace("をを", "を")
    return s


def read_year_end(path, year):
    """年末年始.pdf → (休みの最初の日, 最後の日, {地域名: {区分: (年内最終日, 年始開始日)}}, {繁華街の地域名: …})。
    その年度のお知らせでなければ None"""
    import pymupdf
    doc = pymupdf.open(path)
    t1 = nfkc(doc[0].get_text()).replace(" ", "")
    if f"令和{year - 2018}年度" not in t1:
        return None
    m = re.search(r"(\d+)月(\d+)日\((.)\)から(\d+)月(\d+)日\((.)\)は、回収・収集を休みます", t1)
    if not m:
        raise ValueError("年末年始.pdf の「○月○日（○）から○月○日（○）は、回収・収集を休みます」が読めません")
    a, b = dt.date(year, int(m[1]), int(m[2])), dt.date(year + 1, int(m[4]), int(m[5]))
    if WD[a.weekday()] != m[3] or WD[b.weekday()] != m[6]:
        return None
    lines = [x.strip() for p in doc[1:] for x in nfkc(p.get_text()).split("\n")]
    main, hanka, name, dates, in_hanka = {}, {}, [], [], False
    for x in lines:
        if not x:
            continue
        dm = re.fullmatch(r"(\d+)月(\d+)日\((.)\)(?:※)?", x.replace(" ", ""))
        if dm:
            y = year if int(dm[1]) == 12 else year + 1
            d = dt.date(y, int(dm[1]), int(dm[2]))
            if WD[d.weekday()] != dm[3]:
                raise ValueError(f"年末年始.pdf の日付の曜日が合いません：{x}")
            dates.append(d)
            if len(dates) == 6:
                key = norm_key("".join(n for n in name if n not in "あかさたなはまやらわ"))
                target = hanka if in_hanka or "(一部地域)" in "".join(name) else main
                if "(一部地域)" in "".join(name):
                    in_hanka = True
                target[key] = {"可燃": (dates[0], dates[3]), "不燃": (dates[1], dates[4]), "資源": (dates[2], dates[5])}
                name, dates = [], []
            continue
        if dates:
            raise ValueError(f"年末年始.pdf の地域の行が読めません：{name} {dates}")
        if x.startswith("★") and len(x) > 2 or x.startswith("※"):
            break
        name.append(x)
    return a, b, main, hanka


def ye_entry(table, town, name):
    """地区名に合う年末年始の行（同じ名前か、丁目をまとめた行「渋谷1〜4丁目」「松濤1・2丁目」「笹塚2・3丁目」）"""
    key = norm_key(name.replace("（繁華街地域）", ""))
    if key in table:
        return [table[key]]
    m = re.fullmatch(r"(\D+?)(\d+)〜?(\d+)?丁目", key)
    if m:
        lo, hi = int(m[2]), int(m[3] or m[2])
        out = []
        for k, v in table.items():
            mm = re.fullmatch(re.escape(m[1]) + r"([\d・〜]+)丁目", k)
            if mm:
                chs = set()
                for p in mm[1].split("・"):
                    x, _, y = p.partition("〜")
                    chs |= set(range(int(x), int(y or x) + 1))
                if set(range(lo, hi + 1)) <= chs:
                    out.append(v)
        return out
    # 「笹塚1丁目52〜64、2・3丁目」は年末年始では「笹塚1丁目52〜64」と「笹塚2・3丁目」の2行
    parts = [p for p in re.split(r"、", key) if p]
    if len(parts) > 1:
        town_m = re.match(r"\D+", parts[0])[0]
        out = []
        for p in parts:
            p = p if p.startswith(town_m) else town_m + p
            out += ye_entry(table, town, p)
        return out
    return []


# ---------------- 区のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    raw = web.get(PAGE)
    plan.add(PAGE, dest / "収集日.html", raw)
    raw = web.get(YE_PAGE)
    page = web.text(raw)
    plan.add(YE_PAGE, dest / "年末年始.html", raw)
    pdf = [u for u, t in web.links(page, YE_PAGE) if "全地域の収集日一覧" in t and u.lower().endswith(".pdf")]
    if pdf:
        plan.add(pdf[0], dest / "年末年始.pdf")
    else:
        plan.problem(f"{YE_PAGE} に年末年始のお知らせ（全地域の収集日一覧）の PDF がありません（まだ出ていない？）")


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_tables(folder / "収集日.html")
    ye = read_year_end(folder / "年末年始.pdf", year) if (folder / "年末年始.pdf").exists() else None
    if ye:
        off0, off1, ye_main, ye_hanka = ye
        tentative = False
    else:
        off0, off1 = dt.date.fromisoformat(f"{year}-{TENTATIVE[0]}"), dt.date.fromisoformat(f"{year + 1}-{TENTATIVE[1]}")
        tentative = True
        print(f"  ！ 年末年始のお知らせが {year}年度のものではありません。{off0}〜{off1} を「未定」にして作ります")
    problems, schedules, areas, seen = [], {}, [], {}
    whole_hanka = {area_name(r)[1] for r in rows if r["hanka"] and "(一部地域)" not in r["town"] + r["chome"]}
    for r in rows:
        town, name = area_name(r)
        rules = {c: parse_rule(c, r[c]) for c in CATS}
        hanka = r["hanka"] or name in whole_hanka
        if r["hanka"] and name in seen:
            # 町ぜんぶが繁華街地域の行（道玄坂・円山町）は、上の表と同じ曜日のはず
            if seen[name] != rules:
                problems.append(f"{name}：上の表と繁華街地域の表で曜日がちがう")
            continue
        seen[name] = rules
        key = "／".join(f"{c}:{say(c, rules[c])}" for c in CATS) + ("／7:30" if hanka else "")
        # 年末年始の行
        ent = []
        if not tentative:
            ent = ye_entry(ye_hanka if "（繁華街地域）" in name else ye_main, town, name) or \
                ye_entry(ye_hanka, town, name)
            if not ent:
                problems.append(f"{name}：年末年始のお知らせに行がありません")
        if key not in schedules:
            days, moved = {}, {}
            d, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
            while d <= end:
                cs = [c for c in CATS if hits(rules[c], d)]
                if off0 <= d <= off1:
                    cs = []
                if cs:
                    days[d.isoformat()] = cs
                d += dt.timedelta(days=1)
            if not tentative:
                # 1月の不燃ごみの日が休みにあたるときは、お知らせの年始開始日に移す
                (w, k), = rules["不燃"]
                jan = next(x for x in (dt.date(year + 1, 1, 1) + dt.timedelta(days=i) for i in range(31))
                           if x.weekday() == w and (x.day - 1) // 7 + 1 == k)
                if off0 <= jan <= off1 and ent:
                    new = ent[0]["不燃"][1]
                    days.setdefault(new.isoformat(), []).append("不燃")
                    moved[new.isoformat()] = ["不燃"]
            schedules[key] = {"rules": {c: say(c, rules[c]) for c in CATS}, "days": days, "moved": moved}
            if hanka:
                schedules[key]["cut"] = CUT_HANKA
        # 年末年始のお知らせとくらべる
        days = schedules[key]["days"]
        for e in ent:
            for c in CATS:
                last = max((x for x, cs in days.items() if c in cs and x < f"{year + 1}-01-01"), default=None)
                first = min((x for x, cs in days.items() if c in cs and x > f"{year}-12-31"), default=None)
                want = (e[c][0].isoformat(), e[c][1].isoformat())
                if (last, first) != want:
                    problems.append(f"{name} {c}：年末年始のお知らせ {want}／作った日 {(last, first)}")
        d_note = "繁華街地域（朝7時30分まで）。詳しい範囲は清掃事務所へ" if "（繁華街地域）" in name else \
            ("繁華街地域（朝7時30分まで）" if hanka else ("一部に繁華街地域がある（その部分は「（繁華街地域）」の地区）"
                                               if "(注)" in r["town"] + r["chome"] else ""))
        a = {"n": name, "s": key, "y": YOMI.get(town) or kana.yomi(town)}
        if d_note:
            a["d"] = d_note
        areas.append(a)
    # 日程の名前を 1, 2, … にする（区の資料に日程の名前はない）
    order = list(schedules)
    ids = {k: str(i + 1) for i, k in enumerate(order)}
    for a in areas:
        a["s"] = ids[a["s"]]
    names = [a["n"] for a in areas]
    dup = {x for x in names if names.count(x) > 1}
    if dup:
        problems.append(f"同じ名前の地区：{dup}")
    print(f"渋谷区：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}・年末年始 {'未定' if tentative else '発表ずみ'}（{off0}〜{off1}）")
    if problems:
        for p in problems[:40]:
            print("  ！", p)
        raise ValueError(f"区の表と合わないところが {len(problems)} あります")
    return {"year": year, "schedules": {ids[k]: v for k, v in schedules.items()}, "areas": areas,
            "yearEnd": {"off": [off0.isoformat(), off1.isoformat()], "tentative": tentative}}


if __name__ == "__main__":
    import json
    src = Path(__file__).resolve().parents[5] / "元データ" / "13_東京都" / "13113_渋谷区" / "2026年度"
    cal = make_calendar(src, 2026)
    json.dump(cal, open(sys.argv[1] if len(sys.argv) > 1 else "shibuya_cal.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
