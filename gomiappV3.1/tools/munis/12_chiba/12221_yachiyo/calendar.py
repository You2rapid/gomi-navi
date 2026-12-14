"""千葉県 八千代市（12221）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

八千代市の収集日は「収集コース」（1〜16）で決まる。
  ・地区 → コース：市の「家庭ごみの収集日検索」の「地区でさがす」（42地区）の結果のページ（収集日検索/chiku1.html〜chiku42.html）。
    1つの地区の中に、道（成田街道・東葉高速線・県道幕張八千代線・新川）や番地で分かれた行がある（「大和田（成田街道南側）」など）。
    結果の行がそのままアプリの地区（名前も市の書き方のまま）。行ごとに、コースと曜日（可燃ごみ・不燃ごみ・有害ごみ・資源物2つ）が書いてある。
  ・カレンダー：「ごみ収集日（各地域・祝日・年末年始）」のページ（ごみ収集日.html）のコースごとの PDF（文字。2ページに12か月）。
    日付のマスに「可燃」「不燃 有害」「びん 缶類 ﾍﾟｯﾄ」「紙類 布類」「休み」「（臨時）」の文字がある（臨時の日は「びん・缶 類・ﾍﾟｯﾄ」）。
  ・見くらべ：コースごとに、検索結果の曜日から作った1年分とカレンダーを1日ずつくらべる。
    合わなくてよいのは祝日・振替休日（収集なし。月曜日の祝日の可燃ごみと、5/6 の資源物は（臨時）で収集）と、年末年始（12/26〜1/4）だけ。
    5行目のマスに2日入る日（「24/31」など）は、2日の曜日の札を合わせたものがマスの札と同じか確かめて、曜日のとおりにする。
"""
import datetime as dt
import html as H
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.yachiyo.lg.jp"
PAGE = SITE + "/site/gomi-recycle/3797.html"
SEARCH = SITE + "/garbage-day/search/search.php?chiku={}&search=1"
NEED = ["ごみ収集日.html"]
WD = "月火水木金土日"
ORDER = ["可燃ごみ", "不燃ごみ・有害ごみ", "びん・缶類・ペットボトル", "紙・布類"]
HEAD = {"可燃ごみ": "可燃ごみ", "不燃ごみ・有害ごみ": "不燃ごみ・有害ごみ",
        "資源物（びん類、缶・金属類、ペットボトル）": "びん・缶類・ペットボトル", "資源物（紙類、布類）": "紙・布類"}
LABEL = {"可燃": "可燃ごみ", "不燃": "不燃ごみ・有害ごみ", "有害": "不燃ごみ・有害ごみ", "びん": "びん・缶類・ペットボトル",
         "缶類": "びん・缶類・ペットボトル", "びん・缶": "びん・缶類・ペットボトル", "類・ペット": "びん・缶類・ペットボトル", "ペット": "びん・缶類・ペットボトル", "紙類": "紙・布類", "布類": "紙・布類"}


def nfkc(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def parse_rule(s):
    s = nfkc(s)
    m = re.fullmatch(r"第([1-5](?:・[1-5])*)([月火水木金土])曜日", s)
    if m:
        return ("n", [int(x) for x in m[1].split("・")], WD.index(m[2]))
    ds = re.findall(r"([月火水木金土])曜日", s)
    if ds and re.fullmatch(r"(?:[月火水木金土]曜日・?)+", s):
        return ("w", [WD.index(d) for d in ds])
    raise ValueError(f"曜日が読めません：{s}")


def on(rule, d):
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "・".join(f"第{n}" for n in rule[1]) + WD[rule[2]] + "曜日"


def read_search(folder):
    """収集日検索の結果のページ → [(地区名, コース, {区分: 曜日の文字}, 注意)]"""
    out = []
    files = sorted((Path(folder) / "収集日検索").glob("chiku*.html"), key=lambda p: int(re.search(r"\d+", p.stem)[0]))
    if len(files) < 40:
        raise ValueError(f"収集日検索の結果のページが足りません（{len(files)}）")
    for f in files:
        t = f.read_text(encoding="utf-8")
        boxes = re.findall(r'<div class="garbage_result_box">(.*?)</div>\s*</div>\s*</div>', t, re.S)
        if not boxes:
            raise ValueError(f"{f.name} に結果がありません")
        for b in boxes:
            name = nfkc(H.unescape(re.search(r'<h2 class="acc_title">(.*?)</h2>', b, re.S)[1]))
            name = name.replace("(", "（").replace(")", "）").replace("~", "～")
            course = re.search(r"コース(\d+)", b)[1]
            days = {}
            for dt_, dd in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", b):
                if dt_ in HEAD:
                    days[HEAD[dt_]] = nfkc(dd)
            if set(days) != set(ORDER):
                raise ValueError(f"{f.name}「{name}」の曜日が読めません：{days}")
            note = re.search(r'class="day_notice_txt detail_free">(.*?)</div>', b, re.S)
            notes = [nfkc(re.sub(r"<[^>]+>", "", x)) for x in re.split(r"<br\s*/?>", note[1])] if note else []
            notes = [x for x in notes if x.startswith("※") and "コース" in x]
            out.append((name, course, days, "".join(notes)))
    return out


def read_pdf(path, year):
    """コースのカレンダー PDF → ({日付: [区分]}, {日付: 休み/臨時}, [(日付a, 日付b, [区分])] 2日のマス)"""
    import pymupdf
    days, marks, twins = {}, {}, []
    for page in pymupdf.open(path):
        ws = [(w[0], w[1], w[2], w[3], nfkc(w[4])) for w in page.get_text("words")]
        titles = sorted([w for w in ws if re.fullmatch(r"\d{1,2}月", w[4])], key=lambda w: (w[0] > page.rect.width / 2, w[1]))
        for t in titles:
            mon = int(t[4][:-1])
            y = year + 1 if mon <= 3 else year
            half = t[0] > page.rect.width / 2
            nxt = [u[1] for u in titles if (u[0] > page.rect.width / 2) == half and u[1] > t[1]]
            y1 = min(nxt) if nxt else page.rect.height
            inr = [w for w in ws if (w[0] > page.rect.width / 2) == half and t[1] < w[1] < y1]
            heads = [w for w in inr if w[4] in "日月火水木金土" and len(w[4]) == 1]
            heads = sorted(heads, key=lambda w: w[1])[:7]
            if [h[4] for h in sorted(heads, key=lambda w: w[0])] != list("日月火水木金土"):
                raise ValueError(f"{Path(path).name}：{mon}月の曜日の見出しが読めません")
            hy = heads[0][3]
            cols = [(h[0] + h[2]) / 2 for h in sorted(heads, key=lambda w: w[0])]
            value_y = {round(w[1]) for w in inr if w[4] == "#VALUE!"}
            nums = []
            for w in inr:
                cx = (w[0] + w[2]) / 2
                if w[1] > hy and re.fullmatch(r"\d{1,2}(/\d{1,2})?", w[4]) and round(w[1]) not in value_y:
                    ci = min(range(7), key=lambda i: abs(cols[i] - cx))
                    if abs(cols[ci] - cx) < 8:
                        nums.append((w[1], ci, w[4]))
            last = (dt.date(y + mon // 12, mon % 12 + 1, 1) - dt.timedelta(days=1)).day
            got = sorted(int(x) for _, _, s in nums for x in s.split("/"))
            if got != list(range(1, last + 1)):
                raise ValueError(f"{Path(path).name}：{mon}月の日付が読めません（{got}）")
            cell = {}
            for w in inr:
                lab = w[4].replace("ﾍﾟｯﾄ", "ペット")
                if w[1] <= hy or not (lab in LABEL or lab in ("休み", "(臨時)")):
                    continue
                cx = (w[0] + w[2]) / 2
                ci = min(range(7), key=lambda i: abs(cols[i] - cx))
                above = [n for n in nums if n[1] == ci and n[0] < w[1]]
                if not above:
                    raise ValueError(f"{Path(path).name}：{mon}月の「{lab}」の日付が見つかりません")
                n = max(above, key=lambda n: n[0])
                cell.setdefault(n[2], []).append(lab)
            for s, labs in cell.items():
                cats = [c for c in ORDER if any(LABEL.get(lb) == c for lb in labs)]
                ds = [dt.date(y, mon, int(x)).isoformat() for x in s.split("/")]
                if len(ds) == 2:
                    twins.append((ds[0], ds[1], cats))
                    continue
                if cats:
                    days[ds[0]] = cats
                if "休み" in labs:
                    marks[ds[0]] = "休み"
                if "(臨時)" in labs:
                    marks[ds[0]] = "臨時"
    return days, marks, twins


def holidays(year):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
    import munis as M
    out = set()
    for line in M.holiday_csv(year).read_bytes().decode("cp932").splitlines()[1:]:
        m = re.match(r"(\d+)/(\d+)/(\d+)", line)
        if m:
            out.add(dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat())
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(PAGE))
    reiwa = year - 2018
    if f"令和{reiwa}年度" not in nfkc(page) and f"令和{reiwa}年度" not in page:
        plan.problem(f"{PAGE} がまだ令和{reiwa}年度になっていないかもしれません")
    plan.add(PAGE, dest / "ごみ収集日.html", page.encode("utf-8"))
    for u, label in web.links(page, PAGE):
        m = re.search(r"コース(\d+)", label)
        if m and u.endswith(".pdf"):
            plan.add(u, dest / f"コース{m[1]}.pdf")
    for i in range(1, 43):
        u = SEARCH.format(i)
        plan.add(u, dest / "収集日検索" / f"chiku{i}.html", web.text(web.get(u)).encode("utf-8"))


def course_pdf(folder, course):
    """コースの PDF：ページのリンクの文字「コースN」から名前を決める（コース1.pdf）。なければページのリンクからさがす"""
    p = Path(folder) / f"コース{course}.pdf"
    if p.exists():
        return p
    t = (Path(folder) / "ごみ収集日.html").read_text(encoding="utf-8")
    for href, label in re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', t, re.S):
        if re.search(rf"コース{course}\b", nfkc(re.sub(r"<[^>]+>", "", label))):
            q = Path(folder) / href.split("/")[-1]
            if q.exists():
                return q
    raise ValueError(f"コース{course} のカレンダー PDF がありません")


def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_search(folder)
    hol = holidays(year)
    rules_of = {}
    for name, course, days, note in rows:
        r = {c: parse_rule(days[c]) for c in ORDER}
        if rules_of.setdefault(course, r) != r:
            raise ValueError(f"コース{course} の曜日が地区によってちがいます（{name}）")
    end = (f"{year}-12-26", f"{year + 1}-01-04")
    schedules, offs, special = {}, set(), {}
    for course in sorted(rules_of, key=int):
        rules = rules_of[course]
        days, marks, twins = read_pdf(course_pdf(folder, course), year)
        for a, b, cats in twins:
            want = {c for c in ORDER for k in (a, b) if on(rules[c], dt.date.fromisoformat(k))}
            if want != set(cats):
                raise ValueError(f"コース{course}：{a}／{b} のマスの札 {cats} が曜日 {sorted(want)} と合いません")
            for k in (a, b):
                w = [c for c in ORDER if on(rules[c], dt.date.fromisoformat(k))]
                if w:
                    days[k] = w
        d, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
        moved, bad = {}, []
        while d <= last:
            k = d.isoformat()
            want = [c for c in ORDER if on(rules[c], d)]
            got = days.get(k, [])
            if got != want:
                if not (k in hol or end[0] <= k <= end[1]):
                    bad.append(f"{k}（{WD[d.weekday()]}）カレンダー{got}・曜日{want}")
                extra = [c for c in got if c not in want]
                if extra:
                    moved[k] = extra
                if [c for c in want if c not in got]:
                    offs.add(k)
            if k in hol and got:
                special.setdefault(k, set()).update(got)
            d += dt.timedelta(days=1)
        if bad:
            raise ValueError(f"コース{course}：カレンダーと曜日が合いません：" + "、".join(bad[:10]))
        schedules[course] = {"rules": {c: rule_text(rules[c]) for c in ORDER}, "days": dict(sorted(days.items())), "moved": moved}
    areas = []
    for name, course, days, note in rows:
        base = re.sub(r"（.*", "", name)
        a = {"n": name, "s": course, "y": kana.yomi(base)}
        if note:
            a["d"] = note.lstrip("※")
        areas.append(a)
    ye = sorted(k for k in offs if end[0] <= k <= end[1])
    print(f"八千代市：地区 {len(areas)}・コース {len(schedules)}（祝日・年末年始のほか一致）。"
          f"祝日に収集する日 {', '.join(f'{k}:{sorted(v)}' for k, v in sorted(special.items()))}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [ye[0], ye[-1]] if ye else [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
