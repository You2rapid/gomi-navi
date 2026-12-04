"""神奈川県 横浜市（14100）：市のページ「ごみと資源の収集曜日」（区ごと・五十音ごとの表）と「年末年始の資源とごみの収集日程について」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

横浜市の収集日は、町名（丁目・番地で分かれるところもある）ごとに曜日で決まっている（政令指定都市。区は city.js の regions）。
  燃やすごみ 週2回・プラスチック資源 週1回・缶・びん・ペットボトル 週1回（表の月〜土の列に区分の名前、「なし」は収集なし）。
  燃えないごみ・スプレー缶・電池類は「燃やすごみ」と同じ日、小さな金属類は「缶・びん・ペットボトル」と同じ日（表の下の備考。city.js の dayAs）。
  祝日も曜日どおり収集する（市の FAQ「大型連休や祝日なども通常通りごみ収集は行われるのか」）。年末年始だけ休み。
  古紙・古布は市の収集ではない（自治会・町内会の資源集団回収）ので、カレンダーに入れない。
  ・曜日：区ごと（18区）の「○区の収集曜日」から、五十音のページ（あ〜お など）の表を読む。
  ・年末年始：「年末年始の資源とごみの収集日程について」の文「令和○年12月31日(○曜日)から令和○年１月３日(○曜日)まで、資源とごみの収集をお休み」。
    書いてある曜日がその年の日付と合うかで、前の年度のお知らせかを見分ける。

フォルダ（元データ/14_神奈川県/14100_横浜市/<年度>年度/）に置くもの:
  収集曜日/index.html・<区>_index.html・<区>_<五十音>.html … https://www.city.yokohama.lg.jp/kurashi/sumai-kurashi/gomi-recycle/gomi/shushuyobi/index.html から
  年末年始.html  … https://www.city.yokohama.lg.jp/kurashi/sumai-kurashi/gomi-recycle/gomi/nenmatsunenshi.html（例年11月ごろ更新）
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

SITE = "https://www.city.yokohama.lg.jp"
BASE = SITE + "/kurashi/sumai-kurashi/gomi-recycle/gomi/shushuyobi/"
YE_PAGE = SITE + "/kurashi/sumai-kurashi/gomi-recycle/gomi/nenmatsunenshi.html"
NEED = ["収集曜日/index.html", "年末年始.html"]
PERENNIAL = True
CATS = ["燃やす", "プラ", "缶びん"]
HEAD = {"燃やすごみ": "燃やす", "プラスチック資源": "プラ", "缶・びん・ペットボトル": "缶びん"}
SAY = {"燃やす": "燃やす", "プラ": "プラ", "缶びん": "缶びん"}
WD = "月火水木金土日"
# 区（ページの名前 → 区の名前）。並びは区のコード順（14101〜14118）
WARDS = {"tsurumi": "鶴見区", "kanagawa": "神奈川区", "nishi": "西区", "naka": "中区", "minami": "南区",
         "hodogaya": "保土ケ谷区", "isogo": "磯子区", "kanazawa": "金沢区", "kohoku": "港北区", "totsuka": "戸塚区",
         "konan": "港南区", "asahi": "旭区", "midori": "緑区", "seya": "瀬谷区", "sakae": "栄区", "izumi": "泉区",
         "aoba": "青葉区", "tsuzuki": "都筑区"}
WARD_CODE = {w: f"141{i + 1:02d}" for i, w in enumerate(WARDS)}

# 年末年始：off＝収集しない日（両端をふくむ）。お知らせのページから読むので、ふだんは書かなくてよい（読めないときの控え）
DEFAULT_OFF = ("12-31", "01-03")

# 町名の読み（pykakasi では読みちがえるもの）。郵便番号一覧の読みにない町だけ書く
YOMI = {}


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def cell_text(c):
    return H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "", c))).replace("　", " ").strip()


# ---------------- 曜日の表 ----------------
def read_ward(folder, w):
    """<区>_*.html の表 → [{"n": 町名（表の書き方）, "days": {区分: [曜日の番号]}}]、問い合わせの行"""
    rows, ask = [], []
    files = sorted(p for p in (folder / "収集曜日").glob(f"{w}_*.html") if not p.name.endswith("_index.html"))
    if not files:
        raise ValueError(f"{WARDS[w]}の収集曜日のページがありません（{folder / '収集曜日'}）")
    for f in files:
        t = f.read_text(encoding="utf-8")
        for tb in re.findall(r"<table.*?</table>", t, re.S):
            head = None
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
                cells = [cell_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                if cells and cells[0] == "五十音":
                    head = cells
                    if [nfkc(x) for x in cells[2:]] != [d + "曜日" for d in "月火水木金土"]:
                        raise ValueError(f"{f.name} の表の見出しが読めません：{cells}")
                    continue
                if head is None:
                    raise ValueError(f"{f.name} の表に見出しがありません")
                if len(cells) == 3:          # 「○○事務所にお問合せください。」の行（南区の平楽）
                    ask.append((cells[1], cells[2]))
                    continue
                if len(cells) != 8:
                    raise ValueError(f"{f.name} の行が読めません：{cells}")
                days = {c: [] for c in CATS}
                for i, v in enumerate(cells[2:]):
                    if v == "なし":
                        continue
                    c = HEAD.get(v)
                    if not c:
                        raise ValueError(f"{f.name} の「{cells[1]}」の区分が読めません：「{v}」")
                    days[c].append(i)
                rows.append({"n": cells[1], "days": days, "file": f.name})
    return rows, ask


def say(ws):
    return "毎週" + "・".join(WD[w] for w in ws) + "曜日"


def town_base(n):
    """「みなとみらい3～6丁目」「和泉町1～999番地※…」「上飯田町※長後街道…」→ 町名（読みのため）"""
    s = nfkc(n).lstrip("※")
    s = re.split(r"[0-9０-９（(【※\s]|全域|一部", s)[0]
    return s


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


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせの文 → (休みの最初の日, 最後の日)。その年度のお知らせでなければ None"""
    t = nfkc(re.sub(r"<[^>]+>", "", Path(path).read_text(encoding="utf-8")))
    m = re.search(r"令和(\d+)年12月(\d+)日\((.)曜日\)から令和(\d+)年1月(\d+)日\((.)曜日\)まで、資源とごみの収集をお休み", t)
    if not m:
        return None
    a = dt.date(int(m[1]) + 2018, 12, int(m[2]))
    b = dt.date(int(m[4]) + 2018, 1, int(m[5]))
    if a.year != year or b.year != year + 1:
        return None
    if WD[a.weekday()] != m[3] or WD[b.weekday()] != m[6]:
        raise ValueError(f"年末年始のお知らせの曜日が日付と合いません：{m[0]}")
    return a.isoformat(), b.isoformat()


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    idx = web.text(web.get(BASE + "index.html"))
    plan.add(BASE + "index.html", dest / "収集曜日" / "index.html", idx.encode("utf-8"))
    for w in WARDS:
        u = BASE + w + "/index.html"
        page = web.text(web.get(u))
        plan.add(u, dest / "収集曜日" / f"{w}_index.html", page.encode("utf-8"))
        body = page.split("tmp_contents")[-1].split("関連ページ")[0]
        subs = []
        for h in re.findall(r'href="([^"]+\.html)"', body):
            full = urljoin(u, H.unescape(h))
            if f"/shushuyobi/{w}/" in full and not full.endswith("index.html") and full not in subs:
                subs.append(full)
        if not subs:
            plan.problem(f"{u} に五十音のページが見つかりません（ページがかわった？）")
        for s in subs:
            plan.add(s, dest / "収集曜日" / f"{w}_{s.rsplit('/', 1)[1]}", web.text(web.get(s)).encode("utf-8"))
    ye = web.text(web.get(YE_PAGE))
    if f"令和{year - 2018}年12月" not in nfkc(ye):
        plan.problem(f"{YE_PAGE} がまだ令和{year - 2018}年度の年末年始になっていません（例年11月ごろ）")
    plan.add(YE_PAGE, dest / "年末年始.html", ye.encode("utf-8"))


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    off = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = off is None
    if tentative:
        off = (f"{year}-{DEFAULT_OFF[0]}", f"{year + 1}-{DEFAULT_OFF[1]}")
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。12/31〜1/3 を休み（未定）として作ります")
    zy = zip_yomi()
    problems, schedules, areas, asks = [], {}, [], []
    for w, ward in WARDS.items():
        rows, ask = read_ward(folder, w)
        asks += [(ward, n, x) for n, x in ask]
        names = set()
        count = {}
        for r in rows:
            count[r["n"]] = count.get(r["n"], 0) + 1
        for r in rows:
            d = r["days"]
            if [len(d["燃やす"]), len(d["プラ"]), len(d["缶びん"])] != [2, 1, 1]:
                problems.append(f"{ward} {r['n']}：週の回数がいつもとちがう {d}（{r['file']}）")
            name = "／".join(f"{SAY[c]}:{'・'.join(WD[x] for x in d[c])}" for c in CATS)
            if name not in schedules:
                days = {}
                x, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
                while x <= end:
                    k = x.isoformat()
                    if not (off[0] <= k <= off[1]):
                        cs = [c for c in CATS if x.weekday() in d[c]]
                        if cs:
                            days[k] = cs
                    x += dt.timedelta(days=1)
                schedules[name] = {"rules": {c: say(d[c]) for c in CATS}, "days": days, "moved": {}}
            n = r["n"]
            if count[n] > 1:
                # 同じ町名で曜日のちがう行が2つある（栄区「上郷町1～199の一部」）。市の表のとおり両方入れ、
                # 見分けられるように缶・びん・ペットボトルとプラスチック資源の曜日を名前に足す（集積場所の表示で確かめてもらう）
                n += f"（缶・びん・ペット{WD[d['缶びん'][0]]}曜・プラ{WD[d['プラ'][0]]}曜）"
            if n in names:
                problems.append(f"{ward}に同じ名前の行：{n}")
            names.add(n)
            base = town_base(n)
            y = YOMI.get(base) or zy.get(WARD_CODE[w], {}).get(base) or kana.yomi(base)
            areas.append({"r": ward, "n": n, "s": name, "y": y})
    print(f"横浜市：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}・曜日のない行 {asks}")
    if problems:
        for p in problems:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": list(off), "tentative": tentative}}
