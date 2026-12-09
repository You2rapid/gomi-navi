"""神奈川県 綾瀬市（14218）：「地域別収集曜日」（8つの地域。自治会別）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

綾瀬市の収集日は、8つの地域（自治会別）ごとに曜日で決まる（月〜土。祝日・振替休日も収集）。
  可燃ごみ 週2回、プラスチック 週1回、資源物と無価物 週1回（同じ日）。
  ・ふだんの曜日：市のページ「地域別収集曜日」の表（地域別収集曜日.html）を読む（read_week）。冊子「資源とごみの分け方・出し方ガイドブック」2ページの表と同じ。
  ・年末年始：市のページ「令和8年度年末年始ごみ・資源物収集業務等日程について」（年末年始.html）の表（見出し（caption）が「可燃」「資源物・無価物」「プラスチック」）の、地域・区分ごとの
    「年末」（最後の収集日）と「年始」（最初の収集日）を読み、そのあいだを休みにする（read_year_end）。
"""
import datetime as dt
import html as H
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.ayase.kanagawa.jp"
WEEK_PAGE = SITE + "/soshiki/recycleplaza/gomi_kankyo/3/3/1131.html"
YE_PAGE = SITE + "/soshiki/recycleplaza/gomi_kankyo/3/3/5690.html"
NEED = ["地域別収集曜日.html", "年末年始.html"]
WD = "月火水木金土日"
CATS = ["もえる", "プラ", "資源", "無価"]
WORD = {"可燃ごみ": ["もえる"], "プラスチック": ["プラ"], "資源物無価物": ["資源", "無価"]}
YE_WORD = {"可燃": ["もえる"], "資源物・無価物": ["資源", "無価"], "プラスチック": ["プラ"]}
YOMI = {"落合・中村": "おちあい・なかむら", "上深谷・蓼川": "かみふかや・たてかわ", "大上": "おおがみ", "寺尾北・寺尾天台": "てらおきた・てらおてんだい",
        "寺尾綾北・寺尾南": "てらおりょうほく・てらおみなみ", "小園・早川・吉岡": "こぞの・はやかわ・よしおか", "綾西": "りょうさい", "上土棚": "かみつちだな"}


def cells(tr):
    return [re.sub(r"\s+", "", H.unescape(re.sub(r"<[^>]+>", "", c))) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]


def read_week(folder):
    """→ {地域: {曜日: [区分]}}, {地域: 町名の説明（あれば）}"""
    s = (Path(folder) / "地域別収集曜日.html").read_text(encoding="utf-8")
    t = re.findall(r"<table.*?</table>", s, re.S)[0]
    rows = [cells(tr) for tr in re.findall(r"<tr.*?</tr>", t, re.S)]
    if rows[0][1:] != [w + "曜日" for w in WD[:6]]:
        raise ValueError(f"地域別収集曜日の表の見出しが読めません：{rows[0]}")
    week, towns = {}, {}
    for r in rows[1:]:
        m = re.match(r"([^（(]+)[（(](.*)[)）]$", r[0])
        name = m[1] if m else r[0]
        if m:
            towns[name] = m[2]
        week[name] = {}
        for i, c in enumerate(r[1:7]):
            if c and c not in WORD:
                raise ValueError(f"表の「{c}」がわかりません（{name}）")
            if c:
                week[name][WD[i]] = WORD[c]
    if len(week) != 8:
        raise ValueError(f"地域が {len(week)} です（8 のはず）")
    return week, towns


def read_year_end(folder, year):
    """→ {地域: {区分: (年末の最後の日, 年始の最初の日)}}"""
    s = (Path(folder) / "年末年始.html").read_text(encoding="utf-8")
    out = {}
    for t in re.findall(r"<table.*?</table>", s, re.S):
        cap = re.search(r"<caption>(.*?)</caption>", t, re.S)
        h = re.sub(r"\s+", "", H.unescape(re.sub(r"<[^>]+>", "", cap[1]))) if cap else ""
        if h not in YE_WORD:
            continue
        for tr in re.findall(r"<tr.*?</tr>", t, re.S)[1:]:
            c = cells(tr)
            ds = []
            for x, y in ((c[1], year), (c[2], year + 1)):
                m = re.match(r"(\d+)月(\d+)日", x)
                ds.append(dt.date(y, int(m[1]), int(m[2])))
            for cat in YE_WORD[h]:
                out.setdefault(c[0], {})[cat] = tuple(ds)
    if len(out) != 8 or any(len(v) != len(CATS) for v in out.values()):
        raise ValueError(f"年末年始のページが読めません：{out}")
    return out


def download(year, dest, web, plan):
    plan.add(WEEK_PAGE, dest / "地域別収集曜日.html")
    plan.add(YE_PAGE, dest / "年末年始.html")


def make_calendar(folder, year):
    folder = Path(folder)
    week, towns = read_week(folder)
    ye = read_year_end(folder, year)
    if set(ye) != set(week):
        raise ValueError(f"年末年始のページの地域が曜日の表とちがいます：{set(ye) ^ set(week)}")
    schedules, areas = {}, []
    d0, d1 = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    for name, wk in week.items():
        days, d = {}, d0
        while d <= d1:
            cs = [c for c in wk.get(WD[d.weekday()], []) if not ye[name][c][0] < d < ye[name][c][1]]
            if cs:
                days[d.isoformat()] = sorted(cs, key=CATS.index)
            d += dt.timedelta(days=1)
        for c, (last, first) in ye[name].items():
            for x in (last, first):
                if c not in wk.get(WD[x.weekday()], []):
                    raise ValueError(f"{name} の{c}の年末年始の日 {x} が、ふだんの曜日ではありません")
        rules = {c: f"毎週{'・'.join(w for w in WD if c in wk.get(w, []))}曜日" for c in CATS}
        schedules[name] = {"rules": rules, "days": days, "moved": {}}
        areas.append({"n": name, "s": name, "y": YOMI.get(name) or kana.yomi(name)})
    print(f"綾瀬市：地域 {len(areas)}・日程 {len(schedules)}（年末年始はページの区分ごとの年末・年始の日のあいだを休み）")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
