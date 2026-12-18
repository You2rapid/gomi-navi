"""愛知県 名古屋市（23100）：市の「ごみ収集日検索」のページ（町名ごとの表）と「年末年始の資源・ごみ収集日のお知らせ」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

名古屋市の収集日は、町名（丁目・番・学区・通りの側・建物で分かれるところもある）ごとに曜日で決まっている（政令指定都市。区は city.js の regions）。
  ・曜日：「ごみ収集日検索」https://www.city.nagoya.jp/kurashi/gomi/1012183/1037098.html のページの中の表（全部で 3,232 行。50音の見出しごとに42の表）。
    列は「地区名・可燃ごみ、発火性危険物・不燃ごみ・粗大ごみ【事前申込制】・プラスチック資源、電池類・紙製容器包装・雑がみ、ペットボトル、空きびん、空き缶」。
      可燃「月曜日、木曜日」（毎週2回）、不燃・粗大「第2水曜日」（月1回）、プラ「水曜日」（毎週1回）、資源4品目「月曜日」（毎週1回）。
      金曜日の不燃・粗大は「第1金曜日、1月のみ第2金曜日(8日）です。」、月曜日の資源は「月曜日、1月4日の収集はありません。」のように、その年度の年始のことも書いてある（下で見くらべる）。
  ・アプリの地区は、表の1行（市の書き方のまま。「葵一丁目 1～19」「赤坂町1丁目 富士見台学区」「鳴海町 相原町」）。地域は区（「緑区鳴海町」の行は緑区）。
    行の名前が長い（番地を並べた）行は、地区名を「町名（ちがう区分の曜日）」にして、行の名前を説明（d）に書く（大阪市・堺市と同じ形）。
  ・粗大ごみ（事前申込制）は、カレンダーに入れず、地区の説明（d）に曜日を書く（区分の組み合わせが416になり calendar.js が1MBをこえるため。手順書の決まり D5。README）。
  ・祝日も曜日どおり収集する。根拠：「なごやのごみ減量・資源化ガイド」（保存版・概要版）の「祝日も収集します」。
  ・年末年始：「年末年始の資源・ごみ収集日のお知らせ」の文と表を読む（区分ごとに休みの期間がちがう。不燃・粗大の金曜日は1月だけ1週うしろにずれる）。
    曜日どおりに作った日と、お知らせの表・ごみ収集日検索の表の書きこみ（「1月4日の収集はありません」など）を見くらべる（ちがえば止まる）。
  ・資源各戸収集モデル地域（瑞穂区の一部、令和8年4月〜令和10年3月）：表の資源の列が「火曜日（空きびんは第2火曜日のみ）」のようになっている行。
    空きびん（と、月曜日の地域は空き缶も）だけ回数が少ない。モデル地域の年末年始のページ（学区ごと）の表と見くらべる。年末年始の休みは 12/31〜1/3（ふつうの地域は 1/4 も休み）。
  ・西区の一部で、令和9年2月1日から資源4品目の曜日が変わる（市のページ「【西区】令和9年2月から、一部地域で資源4品目の収集日を変更します」の表）。
    表の行と町・番の書き方がちがう3行（児玉一丁目、二丁目・栄生一丁目、二丁目、三丁目・浄心一丁目、二丁目）は、変わるところと変わらないところに地区を分ける。

フォルダ（元データ/23_愛知県/23100_名古屋市/<年度>年度/）に置くもの:
  収集日検索.html           … https://www.city.nagoya.jp/kurashi/gomi/1012183/1037098.html
  年末年始.html             … 「年末年始の資源・ごみ収集日のお知らせ」（例年12月はじめ。令和8年度は 1054883.html）
  モデル地域/<ページ>.html  … 資源各戸収集モデル地域の年末年始のページ（収集日検索の表のリンク先）
  西区_資源の収集日変更.html … 西区の変更のお知らせ（令和8年度だけ）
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

SITE = "https://www.city.nagoya.jp"
SEARCH = SITE + "/kurashi/gomi/1012183/1037098.html"
INDEX = SITE + "/kurashi/gomi/1012183/index.html"
PERENNIAL = True
NEED = ["収集日検索.html", "年末年始.html"]
WARDS = {"千種区": "23101", "東区": "23102", "北区": "23103", "西区": "23104", "中村区": "23105", "中区": "23106", "昭和区": "23107",
         "瑞穂区": "23108", "熱田区": "23109", "中川区": "23110", "港区": "23111", "南区": "23112", "守山区": "23113", "緑区": "23114",
         "名東区": "23115", "天白区": "23116"}
HEAD = ["地区名", "可燃ごみ、発火性危険物", "不燃ごみ", "粗大ごみ【事前申込制】", "プラスチック資源、電池類", "紙製容器包装・雑がみ、ペットボトル、空きびん、空き缶"]
# カレンダーの札（city.js の cats）。資源4品目は、ふつうは「資源」。モデル地域は「びん」「びん缶」「缶ペット紙」「ペット紙」に分ける
CATS = ["可燃", "不燃", "プラ", "資源", "びん", "びん缶", "缶ペット紙", "ペット紙"]
# calendar.js の札の名前（calendar.js を小さくするため1〜3文字。city.js の cats の名前）
OUT = {"可燃": "可", "不燃": "不", "プラ": "プ", "資源": "資", "びん": "瓶", "びん缶": "瓶缶", "缶ペット紙": "缶ペ紙", "ペット紙": "ペ紙"}
SAY = {"可燃": "可燃ごみ", "不燃": "不燃ごみ", "粗大": "粗大ごみ", "プラ": "プラスチック資源", "資源": "資源4品目"}
WD = "月火水木金土日"
CUT = {"中区": [7, 0]}           # 「収集日当日の朝、8時（中区は7時）までに」（ガイド）。ほかの区は city.js の cut（8時）
LONG = 40                        # これより長い行の名前は、説明（d）に回す
# 西区の変更（令和9年2月1日から）。市の表の行（区のあとの部分）→ 変わったあとの曜日。お知らせの表（EXPECT）と見くらべる
NISHI_FROM = "2027-02-01"
NISHI_SPLIT = {   # 表の1行を、お知らせの書き方に合わせて分ける：行 → [(新しい行の名前, 変わったあとの曜日 / None), …]
    "児玉一丁目、二丁目": [("児玉一丁目", None), ("児玉二丁目", "火")],
    "栄生一丁目、二丁目、三丁目": [("栄生一丁目", None), ("栄生二丁目、三丁目", "月")],
    "浄心一丁目、二丁目": [("浄心一丁目", None), ("浄心二丁目 3番から8番、13番", "火"), ("浄心二丁目 上記以外", None)],
}
NISHI_CHANGE = {
    "児玉三丁目 1〜35": "火", "児玉三丁目 36〜39": "月", "児玉三丁目 40": "月",
    "枇杷島一丁目 1〜18": "月", "枇杷島一丁目 19〜25": "月", "枇杷島二丁目 1〜13": "月", "枇杷島二丁目 14〜25": "月",
    "枇杷島三丁目、四丁目": "月", "枇杷島五丁目": "月", "南堀越一丁目": "月", "南堀越二丁目 上記以外": "月",
    "名西一丁目 25": "月", "名西二丁目 36、37": "月",
    "笹塚町1丁目、2丁目 鳥見パークマンション、ファミリアーレ庄内通": "火", "鳥見町2丁目、3丁目 パークシティ鳥見": "火",
}
NISHI_EXPECT = [   # お知らせの表（対象住所・現在・令和9年2月から）
    ("児玉二丁目", "水", "火"), ("児玉三丁目1番から35番", "水", "火"), ("児玉三丁目36番から39番", "火", "月"), ("児玉三丁目40番", "金", "月"),
    ("栄生二丁目、三丁目", "金", "月"), ("浄心二丁目3番から8番、13番", "水", "火"), ("枇杷島一丁目、二丁目、三丁目、四丁目", "金", "月"),
    ("枇杷島五丁目", "火", "月"), ("南堀越一丁目、二丁目(二丁目4番50号から54号を除く)", "火", "月"), ("名西一丁目25番", "金", "月"),
    ("名西二丁目36番、37番", "金", "月"), ("鳥見パークマンション(笹塚町)", "月", "火"), ("パークシティ鳥見(鳥見町)", "月", "火"),
    ("ファミリアーレ庄内通(笹塚町)", "月", "火"),
]


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def text(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<br[^>]*>", " ", s)))).strip()


def page_lines(path):
    """HTML → 本文の行（「ページID」から「このページに関する」まで）"""
    t = Path(path).read_text(encoding="utf-8")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", "\n", t)
    lines = [nfkc(H.unescape(x)).strip() for x in t.split("\n")]
    lines = [x for x in lines if x]
    s = next((i for i, x in enumerate(lines) if re.match(r"ページID\d", x)), 0)
    e = next((i for i in range(s, len(lines)) if lines[i].startswith("このページに関する")), len(lines))
    return lines[s:e]


def tables(path):
    """HTML の表 → [[行（セルの文字のリスト）…]…]"""
    t = Path(path).read_text(encoding="utf-8")
    out = []
    for tb in re.findall(r"<table[^>]*>(.*?)</table>", t, re.S):
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            rows.append([nfkc(text(c)) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)])
        out.append(rows)
    return out


# ---------------- ごみ収集日検索の表 ----------------
def read_rows(path):
    """→ [{"ward", "pre", "rest", "cells": [可燃, 不燃, 粗大, プラ, 資源], "link"}]（表の順）"""
    t = Path(path).read_text(encoding="utf-8")
    rows = []
    for tb in re.findall(r'<table class="w100 gomitable">(.*?)</table>', t, re.S):
        head = [text(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)]
        if head != HEAD:
            raise ValueError(f"ごみ収集日検索の表の見出しがちがいます：{head}")
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if not tds:
                continue
            if len(tds) != 6:
                raise ValueError(f"ごみ収集日検索の行が読めません：{text(tr)}")
            name = H.unescape(re.sub(r"<[^>]+>", "", tds[0])).strip()
            parts = name.split("\u3000")
            m = re.fullmatch(r"(.+?区)(.*)", parts[0])
            if not m or m[1] not in WARDS:
                raise ValueError(f"区が読めません：{name}")
            link = re.search(r'href="([^"]+)"', tds[5])
            rest = " ".join(([m[2]] if m[2] else []) + [nfkc(p).strip() for p in parts[1:]])
            rest = rest.replace("~", "〜").replace("～", "〜")
            rest = rest.replace("松軒ニ丁目", "松軒二丁目")   # 表のカタカナの「ニ」（明らかな誤字。README）
            rows.append({"ward": m[1], "pre": m[2], "rest": rest, "orig": name,
                         "cells": [nfkc(text(c)) for c in tds[1:]], "link": link[1].rsplit("/", 1)[-1] if link else ""})
    if len(rows) < 3000:
        raise ValueError(f"ごみ収集日検索の行が少なすぎます（{len(rows)}）")
    return rows


def parse_weekly(cell, where, n):
    """「月曜日、木曜日」→ (0, 3)。n は週の回数"""
    c = cell.replace(" ", "")
    ws = re.findall(r"(.)曜日", c)
    if not re.fullmatch(r"(.曜日、?)+", c) or len(ws) != n or any(w not in WD[:6] for w in ws):
        raise ValueError(f"{where}：曜日が読めません「{cell}」")
    return tuple(WD.index(w) for w in ws)


def parse_monthly(cell, where):
    """不燃・粗大：「第2水曜日」「第1金曜日、1月のみ第2金曜日(8日）です。」→ (n, 曜日, 1月の日 / None)"""
    c = cell.replace(" ", "")
    m = re.fullmatch(r"第([1-4])(.)曜日(?:、1月のみ第([1-5])\2曜日\((\d+)日[)）]です。)?", c)
    if not m or m[2] not in WD[:6]:
        raise ValueError(f"{where}：曜日が読めません「{cell}」")
    if m[3] and int(m[3]) != int(m[1]) + 1:
        raise ValueError(f"{where}：1月の日が1週あとではありません「{cell}」")
    return (int(m[1]), WD.index(m[2]), int(m[4]) if m[4] else None)


def parse_shigen(cell, where):
    """資源4品目 → {"w": 曜日, "jan_off": 1月の休みの日 / None, "model": None / ("び", (2,)) / ("び缶", (1, 3))}"""
    c = cell.replace(" ", "").replace("詳しくはこちら", "")
    m = re.fullmatch(r"(.)曜日(?:、1月(\d+)日の収集はありません。)?", c)
    if m and m[1] in WD[:6]:
        return {"w": WD.index(m[1]), "jan_off": int(m[2]) if m[2] else None, "model": None}
    m = re.fullmatch(r"(.)曜日[（(]空きびんは第([1-4](?:・[1-4])*)\1曜日のみ[）)]", c)
    if m and m[1] in WD[:6]:
        return {"w": WD.index(m[1]), "jan_off": None, "model": ("びん", tuple(int(x) for x in m[2].split("・")))}
    m = re.fullmatch(r"(.)曜日[（(]空きびん、空き缶は1月も第([1-4](?:・[1-4])*)\1曜日[（(][\d、日]+[）)]のみ[）)]", c)
    if m and m[1] in WD[:6]:
        return {"w": WD.index(m[1]), "jan_off": None, "model": ("びん缶", tuple(int(x) for x in m[2].split("・")))}
    raise ValueError(f"{where}：資源の曜日が読めません「{cell}」")


def town_of(rest):
    """行の名前 → 町名（最初のことば。「鳴海町 相原町」のように大きな町の名前があるときは2つ）"""
    p = rest.split(" ")
    return " ".join(p[:2]) if p[0] in ("鳴海町", "大高町", "天白町") and len(p) > 1 else p[0]


# ---------------- 年末年始 ----------------
def md(s, year):
    """「12月28日」「1月4日」→ 日付（12月はその年、1〜3月は次の年）"""
    m = re.match(r"(\d+)月(\d+)日", s)
    mo, d = int(m[1]), int(m[2])
    return dt.date(year if mo >= 4 else year + 1, mo, d).isoformat()


def read_year_end(path, year):
    """お知らせ → {"off": {区分: (はじめ, おわり)}, "table": {区分: {曜日の名前: (年末最後, 年始最初)}}, "fri_shift": bool}。
    その年度のお知らせでなければ None"""
    lines = page_lines(path)
    body = "\n".join(lines)
    if f"令和{year - 2018}年度" not in body:
        return None
    secs = {"可燃": "可燃ごみ・発火性危険物の収集日", "不燃": "不燃ごみ・粗大ごみの収集日", "プラ": "プラスチック資源・電池類の収集日",
            "資源": "空きびん、空き缶、紙製容器包装・雑がみ、ペットボトルの収集日"}
    out = {"off": {}, "table": {}, "fri_shift": "金曜日の地域は、1月の収集日は1週ずつ後ろにずれます" in body.replace("\n", "")}
    pos = {k: lines.index(v) for k, v in secs.items() if v in lines}
    if len(pos) != 4:
        raise ValueError(f"年末年始のお知らせの見出しが読めません：{sorted(set(secs) - set(pos))}")
    order = sorted(pos, key=pos.get)
    for i, k in enumerate(order):
        part = " ".join(lines[pos[k]: pos[order[i + 1]] if i + 1 < len(order) else len(lines)])
        m = re.search(r"(\d+月\d+日)[（(].曜日[）)]から(\d+月\d+日)[（(].曜日[）)](?:まで)?の収集はありません", part)
        if not m:
            raise ValueError(f"年末年始のお知らせ：{SAY.get(k, k)}の休みの期間が読めません")
        out["off"][k] = (md(m[1], year), md(m[2], year))
    # 表：可燃（月曜日・木曜日）／不燃・粗大（第1水曜日 → 12月・1月の日）／プラ・資源（月曜日 → 年末最後・年始最初）
    for tb in tables(path):
        if not tb or len(tb[0]) < 3 or tb[0][0] != "収集地域":
            continue
        rows = [r for r in tb[1:] if len(r) == 3]
        keys = [r[0] for r in rows]
        if all(re.fullmatch(r".曜日・.曜日", x) for x in keys):
            kind = "可燃"
        elif all(re.fullmatch(r"第\d.曜日", x) for x in keys):
            kind = "不燃"
        elif all(re.fullmatch(r".曜日", x) for x in keys):
            kind = "プラ" if "プラ" not in out["table"] else "資源"
        else:
            continue
        out["table"][kind] = {r[0]: (md(r[1], year), md(r[2], year)) for r in rows}
    if set(out["table"]) != {"可燃", "不燃", "プラ", "資源"}:
        raise ValueError(f"年末年始のお知らせの表が読めません：{sorted(out['table'])}")
    return out


def read_model(folder, year):
    """モデル地域の年末年始のページ → {ページ: {"off": (はじめ, おわり), "rows": [(区分の名前, 12月の文字, 1月の文字)]}}"""
    out = {}
    idx = folder / "モデル地域_年末年始.html"
    off = None
    if idx.exists():
        body = "".join(page_lines(idx))
        if f"令和{year - 2018}年度" in body:
            m = re.search(r"(\d+月\d+日)[（(].曜日[）)]から(\d+月\d+日)[（(].曜日[）)]まではごみ・資源の収集はありません", body)
            if not m:
                raise ValueError("モデル地域の年末年始のお知らせの休みの期間が読めません")
            off = (md(m[1], year), md(m[2], year))
    for p in sorted((folder / "モデル地域").glob("*.html")) if (folder / "モデル地域").exists() else []:
        if f"令和{year - 2018}年" not in "".join(page_lines(p)) and "令和8年12月" not in "".join(page_lines(p)):
            continue
        rows = []
        for tb in tables(p):
            for r in tb:
                if len(r) == 3 and re.search(r"空きびん|ペットボトル", r[0]):
                    rows.append(tuple(r))
        out[p.name] = {"off": off, "rows": rows}
    return out


def read_nishi(path):
    """西区の変更のお知らせ → [(対象住所, 現在, 変更後)]・はじまりの日"""
    body = "".join(page_lines(path))
    m = re.search(r"令和(\d+)年(\d+)月(\d+)日から、?西区の一部地域で", body)
    if not m:
        raise ValueError("西区の変更のお知らせの日付が読めません")
    start = dt.date(2018 + int(m[1]), int(m[2]), int(m[3])).isoformat()
    rows = []
    for tb in tables(path):
        for r in tb:
            if len(r) == 3 and r[0] != "対象住所":
                rows.append((r[0], r[1].replace("曜日", ""), r[2].replace("曜日", "")))
    return rows, start


# ---------------- 日付 ----------------
def weekly(year, ws, off, start=None, end=None):
    out = []
    x, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    while x <= last:
        k = x.isoformat()
        if x.weekday() in ws and not (off[0] <= k <= off[1]) and (not start or k >= start) and (not end or k < end):
            out.append(k)
        x += dt.timedelta(days=1)
    return out


def nth(x):
    return (x.day - 1) // 7 + 1


def monthly(year, n, w, off, fri_shift):
    """第 n の w 曜日（月1回）。金曜日は1月だけ第 n+1（お知らせの「1週ずつ後ろにずれます」）"""
    out = []
    x, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    while x <= last:
        k = x.isoformat()
        want = n + 1 if (fri_shift and w == 4 and x.month == 1) else n
        if x.weekday() == w and nth(x) == want and not (off[0] <= k <= off[1]):
            out.append(k)
        x += dt.timedelta(days=1)
    return out


def nth_weekly(year, ns, w, off):
    out = []
    x, last = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    while x <= last:
        k = x.isoformat()
        if x.weekday() == w and nth(x) in ns and not (off[0] <= k <= off[1]):
            out.append(k)
        x += dt.timedelta(days=1)
    return out


def zip_yomi():
    """郵便番号一覧の町名の読み（区のコード → {町名: よみ}）"""
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "23_aichi.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("t") and r.get("k"):
                t = nfkc(re.sub(r"（.*", "", r["t"]))
                k = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in nfkc(re.sub(r"（.*", "", r["k"])))
                out.setdefault(r["c"], {})[t] = k
    return out


KNUM = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}


def yomi_of(town, ward, zy):
    """町名の読み。郵便番号一覧の町名（丁目なし）の読み＋丁目"""
    z = zy.get(WARDS[ward], {})
    t = town.replace(" ", "")
    base = re.sub(r"[0-9一二三四五六七八九十]+丁目.*$", "", t)
    base = re.sub(r"[（(].*", "", base)
    y = z.get(base) or z.get(base.replace("ヶ", "ケ")) or kana.yomi(base)
    m = re.search(r"([0-9一二三四五六七八九十]+)丁目", t)
    if m:
        y += kana.yomi(m[1] + "丁目")
    return y


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    plan.add(SEARCH, dest / "収集日検索.html", web.get(SEARCH))
    idx = web.text(web.get(INDEX))
    m = re.search(rf'href="([^"]+)"[^>]*>\s*【令和{year - 2018}年度】年末年始の資源・ごみ収集日のお知らせ', idx)
    if not m:
        plan.problem(f"{INDEX} に令和{year - 2018}年度の「年末年始の資源・ごみ収集日のお知らせ」がまだありません（例年12月はじめ）")
    else:
        u = web.join(INDEX, m[1]) if hasattr(web, "join") else SITE + m[1][m[1].index("/kurashi"):]
        plan.add(u, dest / "年末年始.html", web.get(u))
    m = re.search(rf'href="([^"]+)"[^>]*>\s*【令和{year - 2018}年度】資源各戸収集モデル地域年末年始', idx)
    if m:
        u = SITE + m[1][m[1].index("/kurashi"):]
        page = web.text(web.get(u))
        plan.add(u, dest / "モデル地域_年末年始.html", page.encode("utf-8"))
        for sub in sorted(set(re.findall(r'href="[^"]*?/(\d+)\.html"', page))):
            su = u.rsplit("/", 1)[0] + f"/{sub}.html"
            if sub not in u:
                try:
                    plan.add(su, dest / "モデル地域" / f"{sub}.html", web.get(su))
                except Exception:
                    pass


# ---------------- 収集日を作る ----------------
def make_calendar(folder, year):
    folder = Path(folder)
    rows = read_rows(folder / "収集日検索.html")
    ye = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = ye is None
    if tentative:
        raise ValueError(f"{year}年度の年末年始のお知らせ（年末年始.html）がありません。区分ごとに休みがちがうので、お知らせが出てから作る")
    off = ye["off"]
    model = read_model(folder, year)
    model_off = next((v["off"] for v in model.values() if v["off"]), None)
    problems = []

    # 西区の変更
    nishi = {}
    np_ = folder / "西区_資源の収集日変更.html"
    if np_.exists():
        got, start = read_nishi(np_)
        if f"{year}-04-01" < start <= f"{year + 1}-03-31":
            if got != NISHI_EXPECT:
                raise ValueError(f"西区の変更のお知らせの表が、calendar.py の NISHI_EXPECT とちがいます：{got}")
            nishi = {"from": start}

    # 行 → (地区の名前, 区分ごとの日)
    zy = zip_yomi()
    schedules, areas = {}, []
    fri = ye["fri_shift"]

    def sched_for(row, rest, nishi_to):
        c = row["cells"]
        where = f"{row['ward']} {rest}"
        k = parse_weekly(c[0], where + " 可燃", 2)
        fn = parse_monthly(c[1], where + " 不燃")
        sd = parse_monthly(c[2], where + " 粗大")
        pl = parse_weekly(c[3], where + " プラ", 1)[0]
        sh = parse_shigen(c[4], where + " 資源")
        days = {}

        def add(cat, ds):
            for d in ds:
                days.setdefault(d, []).append(cat)
        add("可燃", weekly(year, k, off["可燃"]))
        add("不燃", monthly(year, fn[0], fn[1], off["不燃"], fri))
        add("プラ", weekly(year, (pl,), off["プラ"]))
        rules = {"可燃": "毎週" + "・".join(WD[x] for x in k) + "曜日", "不燃": f"毎月第{fn[0]}{WD[fn[1]]}曜日",
                 "プラ": f"毎週{WD[pl]}曜日"}
        if fn[1] == 4:
            rules["不燃"] += "（1月は1週あと）"
        if sh["model"]:
            moff = model_off or off["資源"]
            kind, ns = sh["model"]
            few, every = (("びん", "缶ペット紙") if kind == "びん" else ("びん缶", "ペット紙"))
            add(few, nth_weekly(year, ns, sh["w"], moff))
            add(every, weekly(year, (sh["w"],), moff))
            rules[few] = "毎月" + "・".join(f"第{n}" for n in ns) + WD[sh["w"]] + "曜日"
            rules[every] = f"毎週{WD[sh['w']]}曜日"
        elif nishi_to:
            to = WD.index(nishi_to)
            add("資源", weekly(year, (sh["w"],), off["資源"], end=nishi["from"]) + weekly(year, (to,), off["資源"], start=nishi["from"]))
            rules["資源"] = f"毎週{WD[sh['w']]}曜日（2027年2月から{nishi_to}曜日）"
        else:
            add("資源", weekly(year, (sh["w"],), off["資源"]))
            rules["資源"] = f"毎週{WD[sh['w']]}曜日"
        # 見くらべ：表の書きこみ
        if fn[2] and not any(d == f"{year + 1}-01-{fn[2]:02d}" for d, cs in days.items() if "不燃" in cs):
            problems.append(f"{where}：不燃ごみの1月の日（{fn[2]}日）が作った日とちがう")
        if sh["jan_off"]:
            jd = f"{year + 1}-01-{sh['jan_off']:02d}"
            if dt.date.fromisoformat(jd).weekday() != sh["w"] or "資源" in days.get(jd, []):
                problems.append(f"{where}：資源の「1月{sh['jan_off']}日の収集はありません」と作った日がちがう")
        if sh["model"] and row["link"] in model:
            check_model(where, model[row["link"]]["rows"], days, sh, year)
        name = "|".join(["".join(WD[x] for x in k), f"{fn[0]}{WD[fn[1]]}", WD[pl],
                         (f"{sh['model'][0]}{''.join(map(str, sh['model'][1]))}" if sh["model"] else "") + WD[sh["w"]] + (f">{nishi_to}" if nishi_to else "")])
        cut = CUT.get(row["ward"])
        if cut:
            name += "|" + row["ward"]
        if name not in schedules:
            s = {"rules": {OUT[c]: v for c, v in rules.items()}, "days": {d: [OUT[x] for x in CATS if x in cs] for d, cs in sorted(days.items())}, "moved": {}}
            if cut:
                s["cut"] = cut
            schedules[name] = s
        return name, sd, sh

    def check_model(where, mrows, days, sh, year):
        """モデル地域のページの表（12月・1月）と見くらべる"""
        for label, dec, jan in mrows:
            cat = ("びん" if re.match(r"空きびん[（(]", label) else "びん缶" if label.startswith("空きびん、空き缶") else
                   "缶ペット紙" if label.startswith("空き缶") else "ペット紙" if label.startswith("ペットボトル") else "資源")
            mine = sorted(d for d, cs in days.items() if cat in cs)
            for txt, mo in ((dec, 12), (jan, 1)):
                y = year if mo == 12 else year + 1
                ds = [f"{y}-{mo:02d}-{int(x):02d}" for x in re.findall(r"(\d+)日", txt)]
                inmon = [d for d in mine if d.startswith(f"{y}-{mo:02d}")]
                if "まで" in txt:
                    ok = inmon and max(inmon) == ds[0]
                elif "から" in txt or (cat in ("資源", "缶ペット紙", "ペット紙") and len(ds) == 1):
                    ok = inmon and min(inmon) == ds[0]
                else:
                    ok = inmon == ds
                if not ok:
                    problems.append(f"{where}：モデル地域のページの「{label}」{mo}月「{txt}」と作った日（{inmon}）がちがう")

    def label_day(c, v):
        """地区名のかっこに書く、区分の曜日（「資源 火」「不燃 第3水」）"""
        v = v.split("、1月")[0].split("(")[0].split("（")[0]
        v = re.sub(r"曜日", "", v).replace("、", "・")
        return f"{ {'可燃': '可燃', '不燃': '不燃', '粗大': '粗大', 'プラ': 'プラ', '資源': '資源'}[c]} {v}"

    built, seen = [], set()
    for row in rows:
        rest = row["rest"]
        key = (row["ward"], rest, tuple(row["cells"]))
        if key in seen:          # 表に同じ行が2回ある（東区 東新町）。1つにする
            continue
        seen.add(key)
        parts = [(rest, NISHI_CHANGE.get(rest) if nishi and row["ward"] == "西区" else None)]
        if nishi and row["ward"] == "西区" and rest in NISHI_SPLIT:
            parts = NISHI_SPLIT[rest]
        for name, to in parts:
            sname, sd, sh = sched_for(row, name, to)
            built.append((row, name, to, sname, sd, sh))
    # 長い行の名前は「町名（ちがう区分の曜日）」にして、行の名前を説明に（同じ町のほかの行と見分けられるところまで書く）
    groups = {}
    for b in built:
        groups.setdefault((b[0]["ward"], town_of(b[1])), []).append(b)
    keys5 = ["可燃", "不燃", "粗大", "プラ", "資源"]
    for (ward, town), bs in groups.items():
        vals = [dict(zip(keys5, b[0]["cells"])) for b in bs]
        for i, b in enumerate(vals):
            if b2 := bs[i][2]:
                vals[i] = {**b, "資源": b["資源"] + ">" + b2}
        diff = [c for c in keys5 if len({v[c] for v in vals}) > 1]
        used = set()
        for (row, name, to, sname, sd, sh), v in zip(bs, vals):
            n, d = name, ""
            if len(name) > LONG and len(bs) > 1:
                label = "番地で分かれる"
                for k in range(1, len(diff) + 1):
                    if sum(1 for v2 in vals if all(v2[c] == v[c] for c in diff[:k])) == 1:
                        label = "、".join(label_day(c, v[c]) for c in diff[:k])
                        break
                n, d = f"{town}（{label}）", name
                j = 2
                while n in used:
                    n = f"{town}（{label}・その{j}）"
                    j += 1
            used.add(n)
            dd = ([d] if d else []) + [f"粗大ごみ：第{sd[0]}{WD[sd[1]]}曜日" + (f"（1月は第{sd[0] + 1}{WD[sd[1]]}曜日）" if sd[2] else "")]
            if sh["model"] or row["link"]:
                dd.append("資源各戸収集モデル地域（空きびん・空き缶・ペットボトル・紙製容器包装・雑がみは、可燃ごみと同じ場所に出す）")
            if to:
                dd.append(f"2027年2月1日から資源4品目は{to}曜日")
            areas.append({"r": ward, "n": n, "s": sname, "y": yomi_of(town, ward, zy), "d": "。".join(dd), "_k": name})
    if nishi:
        found = {a["_k"] for a in areas if a["r"] == "西区"}
        lack = [k for k in list(NISHI_CHANGE) + [n for v in NISHI_SPLIT.values() for n, _ in v] if k not in found]
        if lack:
            problems.append(f"西区の変更：表にない行 {lack}")
    for a in areas:
        del a["_k"]

    # 見くらべ：年末年始のお知らせの表
    t = ye["table"]
    for wname, (last, first) in t["可燃"].items():
        ws = tuple(WD.index(x) for x in re.findall(r"(.)曜日", wname))
        ds = weekly(year, ws, off["可燃"])
        if (max(d for d in ds if d < off["可燃"][0]), min(d for d in ds if d > off["可燃"][1])) != (last, first):
            problems.append(f"年末年始の表とちがう：可燃 {wname} 表は {last}・{first}")
    for wname, (dec, jan) in t["不燃"].items():
        m = re.fullmatch(r"第(\d)(.)曜日", wname)
        ds = monthly(year, int(m[1]), WD.index(m[2]), off["不燃"], fri)
        got = ([d for d in ds if d[:7] == f"{year}-12"], [d for d in ds if d[:7] == f"{year + 1}-01"])
        if got != ([dec], [jan]):
            problems.append(f"年末年始の表とちがう：不燃・粗大 {wname} 表は {dec}・{jan}、作った日は {got}")
    for kind in ("プラ", "資源"):
        for wname, (last, first) in t[kind].items():
            ds = weekly(year, (WD.index(wname[0]),), off[kind])
            if (max(d for d in ds if d < off[kind][0]), min(d for d in ds if d > off[kind][1])) != (last, first):
                problems.append(f"年末年始の表とちがう：{SAY[kind]} {wname} 表は {last}・{first}")

    names = {}
    for a in areas:
        names[(a["r"], a["n"])] = names.get((a["r"], a["n"]), 0) + 1
    for (r, n), k in names.items():
        if k > 1:
            problems.append(f"{r}に同じ名前の地区：{n}")
    print(f"名古屋市：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}・"
          f"年末年始の休み 可燃 {off['可燃']}・不燃 {off['不燃']}・プラ {off['プラ']}・資源 {off['資源']}・モデル地域 {model_off}"
          + (f"・西区の変更 {nishi['from']}から" if nishi else ""))
    if problems:
        for p in problems[:60]:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [min(v[0] for v in off.values()), max(v[1] for v in off.values())], "tentative": False}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    src = Path(__file__).resolve().parents[5] / "元データ" / "23_愛知県" / "23100_名古屋市" / "2026年度"
    data = make_calendar(src, 2026)
    for a in data["areas"][:6] + [a for a in data["areas"] if len(a["d"]) > 40][:6]:
        print(a)
    print(len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
