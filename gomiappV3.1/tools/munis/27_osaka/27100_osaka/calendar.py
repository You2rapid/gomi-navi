"""大阪府 大阪市（27100）：「大阪市ごみ収集マップ 読み上げ用」（区ごとの HTML）と「年末年始のごみ収集について」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

大阪市の収集日は、町名・丁目・番（号・建物・「軽四輪車で収集している地域」で分かれるところもある）ごとに曜日で決まっている
（政令指定都市。区は city.js の regions）。
  普通ごみ 週2回・資源ごみ 週1回・プラスチック資源 週1回・古紙・衣類 週1回（古紙衣類の記載がない所はコミュニティ回収の地域）。
  南港ポートタウンの真空式設備の地域は、普通ごみはダストシュート（24時間）で、ダストシュートに入らないものを「雑ごみ」の日（週1回）に出す。
  祝日も曜日どおり収集する（日曜日は収集なし）。年末年始は 1月1日〜3日だけ休み（「年末年始のごみ収集について」）。
  ・曜日：区ごと（24区）の読み上げ用ページ https://www.city.osaka.lg.jp/contents/wdu150/trashmap/text/ward/<区>.html
    見出し h2＝町名、h3＝丁目（丁目のない町は番）、h4＝番、h5＝号・建物など。その下の <li> に「普通ごみ：月曜日 木曜日（9:00~11:00）」。
    収集時間帯（かっこの中）はアプリに入れない（曜日だけ）。
  ・アプリの地区は「町名＋丁目」（丁目のない町は町名）。同じ丁目の中で曜日がちがう所は、曜日の組み合わせごとに地区を分け、
    地区名のかっこにちがう区分の曜日、説明（d）に番・号などの場所を書く（市の表より細かくしない。同じ曜日の番はまとめる）。
  ・年末年始：「年末年始のごみ収集について」の文「令和○年1月1日（…）から令和○年1月3日（…）までの収集は、お休み」を読み、
    同じページの「年末最終の収集日・年始最初の収集日」の表と、曜日どおりに作った日が合うかを確かめる。

フォルダ（元データ/27_大阪府/27100_大阪市/<年度>年度/）に置くもの:
  収集マップ/<区>.html … 上の読み上げ用ページ（24区）
  年末年始.html       … https://www.city.osaka.lg.jp/kankyo/page/0000519901.html（例年12月はじめに更新）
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

SITE = "https://www.city.osaka.lg.jp"
MAP = SITE + "/contents/wdu150/trashmap/text/"
YE_PAGE = SITE + "/kankyo/page/0000519901.html"
PERENNIAL = True
# 区（ページの名前 → (区の名前, 区のコード)）。並びは区のコード順
WARDS = {"miyakojima": ("都島区", "27102"), "fukushima": ("福島区", "27103"), "konohana": ("此花区", "27104"),
         "nishi": ("西区", "27106"), "minato": ("港区", "27107"), "taisho": ("大正区", "27108"),
         "tennoji": ("天王寺区", "27109"), "naniwa": ("浪速区", "27111"), "nishiyodogawa": ("西淀川区", "27113"),
         "higashiyodogawa": ("東淀川区", "27114"), "higashinari": ("東成区", "27115"), "ikuno": ("生野区", "27116"),
         "asahi": ("旭区", "27117"), "joto": ("城東区", "27118"), "abeno": ("阿倍野区", "27119"),
         "sumiyoshi": ("住吉区", "27120"), "higashisumiyoshi": ("東住吉区", "27121"), "nishinari": ("西成区", "27122"),
         "yodogawa": ("淀川区", "27123"), "tsurumi": ("鶴見区", "27124"), "suminoe": ("住之江区", "27125"),
         "hirano": ("平野区", "27126"), "kita": ("北区", "27127"), "chuo": ("中央区", "27128")}
NEED = [f"収集マップ/{w}.html" for w in WARDS] + ["年末年始.html"]
# 表の区分 → アプリの区分（city.js の cats）。並びはカレンダーの順
# calendar.js を 1MB 以下にするため、区分の名前は1文字にする（画面には city.js の short・long の名前が出る）
HEAD = {"普通ごみ": "普", "雑ごみ": "雑", "資源ごみ": "資", "プラスチック資源": "プ", "古紙衣類": "古"}
CATS = ["普", "雑", "資", "プ", "古"]
SAY = {"普": "普通ごみ", "雑": "雑ごみ", "資": "資源ごみ", "プ": "プラスチック資源", "古": "古紙・衣類"}
WEEKLY = {"普": 2, "雑": 1, "資": 1, "プ": 1, "古": 1}
WD = "月火水木金土日"
DEFAULT_OFF = ("01-01", "01-03")   # 年末年始のお知らせが読めないときの控え
YOMI = {}                          # 町名の読み（郵便番号一覧にない町だけ）


def nfkc(s):
    return unicodedata.normalize("NFKC", s).strip()


def text(s):
    return H.unescape(re.sub(r"<[^>]+>", "", s)).strip()


# ---------------- 収集マップ（読み上げ用） ----------------
def read_ward(path):
    """区のページ → [(町名, 丁目 or "", [場所（番・号・建物…）], {区分: (曜日の番号,…)})]"""
    t = Path(path).read_text(encoding="utf-8-sig")
    parts = t.split("<h1>")
    if len(parts) < 3:
        raise ValueError(f"{path.name} の見出し（区の名前）が読めません")
    body = parts[2]
    head = {2: "", 3: "", 4: "", 5: ""}
    last = 2
    rows = []
    for m in re.finditer(r"<h([2-5])>(.*?)</h\1>|<ul>(.*?)</ul>", body, re.S):
        if m.group(1):
            lv = int(m.group(1))
            head[lv] = text(m.group(2))
            for k in range(lv + 1, 6):
                head[k] = ""
            last = lv
            continue
        items = [text(x) for x in re.findall(r"<li>(.*?)</li>", m.group(3), re.S)]
        days = {}
        for it in items:
            k, sep, v = it.partition("：")
            c = HEAD.get(k)
            if not sep or not c:
                raise ValueError(f"{path.name} {head[2]}{head[3]}{head[4]}：区分が読めません「{it}」")
            v = re.sub(r"（[^）]*）", "", nfkc(v).replace("(", "（").replace(")", "）")).replace("曜日", "")
            ws = sorted({WD.index(x) for x in re.findall(r"[月火水木金土日]", v)})
            if not ws:
                raise ValueError(f"{path.name} {head[2]}{head[3]}{head[4]}：曜日が読めません「{it}」")
            days[c] = tuple(ws)
        lv = [head[k] for k in (3, 4, 5) if k <= last]
        if lv and lv[0].endswith("丁目"):
            chome, place = lv[0], [x for x in lv[1:] if x]
        else:
            chome, place = "", [x for x in lv if x]
        rows.append((head[2], chome, place, days))
    if not rows:
        raise ValueError(f"{path.name} に収集曜日がありません")
    return rows


def say(ws):
    return "毎週" + "・".join(WD[w] for w in ws) + "曜日"


def sched_name(days):
    """日程の名前（画面には出さない。calendar.js を小さくするため短く）：「月木|土|水|金」＝普通ごみ|資源ごみ|プラ|古紙・衣類。
    雑ごみの地域は普通ごみのところに「雑金」"""
    first = "".join(WD[x] for x in days["普"]) if "普" in days else ("雑" + "".join(WD[x] for x in days["雑"]) if "雑" in days else "")
    return "|".join([first] + ["".join(WD[x] for x in days[c]) if c in days else "" for c in ("資", "プ", "古")])


def ban_key(p):
    m = re.fullmatch(r"(\d+)番", p)
    return int(m[1]) if m else None


def place_text(places):
    """[[番, 号…], …]（同じ曜日の場所）→「1〜3・5番、6番の15~20号、…」"""
    out, run = [], []

    def flush():
        if run:
            segs, a = [], run[0]
            prev = a
            for x in run[1:] + [None]:
                if x is not None and x == prev + 1:
                    prev = x
                    continue
                segs.append(f"{a}" if a == prev else f"{a}〜{prev}")
                if x is not None:
                    a = prev = x
            out.append("・".join(segs) + "番")
            run.clear()
    for p in places:
        n = ban_key(p[0]) if len(p) == 1 else None
        if n is not None and (not run or n > run[-1]):
            run.append(n)
            continue
        flush()
        if n is not None:
            run.append(n)
            continue
        if len(p) >= 2 and p[-1] == "上記以外":
            out.append(f"{''.join(p[:-1])}（上にない所）")
        elif len(p) >= 2:
            out.append(f"{p[0]}の{''.join(p[1:])}")
        else:
            out.append("".join(p) or "（場所の書きなし）")
    flush()
    return "、".join(out)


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
                out.setdefault(r["c"], {})[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


# ---------------- 年末年始 ----------------
def read_year_end(path, year):
    """お知らせ → (休みの最初の日, 最後の日, {(区分, 曜日): (年末最終, 年始最初)})。その年度のお知らせでなければ None"""
    t = nfkc(text(re.sub(r"<script.*?</script>|<style.*?</style>", "", Path(path).read_text(encoding="utf-8"), flags=re.S)))
    t = re.sub(r"\s+", "", t)
    m = re.search(r"令和(\d+)年1月(\d+)日\((.)曜日[^)]*\)から令和(\d+)年1月(\d+)日\((.)曜日[^)]*\)までの収集は、お休み", t)
    if not m:
        return None
    a = dt.date(int(m[1]) + 2018, 1, int(m[2]))
    b = dt.date(int(m[4]) + 2018, 1, int(m[5]))
    if a.year != year + 1 or b.year != year + 1:
        return None
    if WD[a.weekday()] != m[3] or WD[b.weekday()] != m[6]:
        raise ValueError(f"年末年始のお知らせの曜日が日付と合いません：{m[0]}")
    table = {}
    secs = (("普通ごみ", "普"), ("資源ごみ", "資"), ("プラスチック資源", "プ"), ("古紙・衣類", "古"))
    starts = [t.find(name + "月") for name, _ in secs]
    for k, (name, c) in enumerate(secs):
        i = starts[k]
        nxt = [s for s in starts[k + 1:] if s > i]
        seg = t[i:min(nxt + [i + 400])] if i >= 0 else ""
        for w, m1, d1, m2, d2 in re.findall(r"([月火水木金土・]+)曜日の地域(\d+)月(\d+)日\(.曜日\)(\d+)月(\d+)日\(.曜日\)", seg):
            table[(c, w)] = (dt.date(year, int(m1), int(d1)).isoformat(), dt.date(year + 1, int(m2), int(d2)).isoformat())
    return a.isoformat(), b.isoformat(), table


# ---------------- 市のサイトから取ってくる ----------------
def download(year, dest, web, plan):
    for w in WARDS:
        u = MAP + f"ward/{w}.html"
        plan.add(u, dest / "収集マップ" / f"{w}.html", web.get(u))
    ye = web.text(web.get(YE_PAGE))
    if f"令和{year - 2017}年1月" not in nfkc(ye):
        plan.problem(f"{YE_PAGE} がまだ令和{year - 2018}年度の年末年始になっていません（例年12月はじめ）")
    plan.add(YE_PAGE, dest / "年末年始.html", ye.encode("utf-8"))


# ---------------- 収集日を作る ----------------
def year_days(year, ws, off):
    out = []
    x, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    while x <= end:
        k = x.isoformat()
        if x.weekday() in ws and not (off[0] <= k <= off[1]):
            out.append(k)
        x += dt.timedelta(days=1)
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    ye = read_year_end(folder / "年末年始.html", year) if (folder / "年末年始.html").exists() else None
    tentative = ye is None
    if tentative:
        off, table = (f"{year + 1}-{DEFAULT_OFF[0]}", f"{year + 1}-{DEFAULT_OFF[1]}"), {}
        print(f"  ！ {year}年度の年末年始のお知らせがまだありません。1/1〜1/3 を休み（未定）として作ります")
    else:
        off, table = (ye[0], ye[1]), ye[2]
    problems = []
    # 年末年始の表（年末最終・年始最初）と、曜日どおりに作った日を見くらべる
    for (c, w), (last, first) in table.items():
        ws = sorted(WD.index(x) for x in w.replace("・", ""))
        ds = year_days(year, ws, off)
        lo = max(d for d in ds if d < off[0])
        hi = min(d for d in ds if d > off[1])
        if (lo, hi) != (last, first):
            problems.append(f"年末年始の表とちがう：{SAY[c]} {w}曜日 表は {last}・{first}、曜日どおりだと {lo}・{hi}")
    if not tentative and len(table) != 3 + 6 * 3:
        problems.append(f"年末年始の表の行の数がちがう（{len(table)}行。普通ごみ3・ほか6×3 のはず）")

    zy = zip_yomi()
    schedules, areas = {}, []
    for w, (ward, wcode) in WARDS.items():
        rows = read_ward(folder / "収集マップ" / f"{w}.html")
        groups = {}     # (町名, 丁目) → {曜日: [場所]}
        for town, chome, place, days in rows:
            for c, ws in days.items():
                if len(ws) != WEEKLY[c]:
                    problems.append(f"{ward}{town}{chome}{''.join(place)}：{SAY[c]}が週{len(ws)}回")
            key = tuple(sorted(days.items()))
            groups.setdefault((town, chome), {}).setdefault(key, []).append(place)
        for (town, chome), by in groups.items():
            base = town + chome
            # 番ごとに、ぜんぶ同じ曜日なら「○番」にまとめる
            ban_sigs = {}
            for key, places in by.items():
                for p in places:
                    if p:
                        ban_sigs.setdefault(p[0], set()).add(key)
            keys = list(by)
            for key in keys:
                days = dict(key)
                name = sched_name(days)
                if name not in schedules:
                    schedules[name] = {"rules": {c: say(days[c]) for c in CATS if c in days},
                                       "days": {}, "moved": {}}
                    for c in CATS:
                        if c in days:
                            for d in year_days(year, days[c], off):
                                schedules[name]["days"].setdefault(d, []).append(c)
                    schedules[name]["days"] = dict(sorted(schedules[name]["days"].items()))
                notes = []
                if "古" not in days:
                    notes.append("古紙・衣類はコミュニティ回収")
                if "雑" in days:
                    notes.append("真空式設備（ダストシュート）の地域")
                n, d = base, ""
                if len(keys) > 1:
                    seen, places = set(), []
                    for p in by[key]:
                        if p and len(ban_sigs.get(p[0], ())) == 1:
                            if p[0] in seen:
                                continue
                            seen.add(p[0])
                            places.append([p[0]])
                        else:
                            places.append(p)
                    d = place_text(places)
                    diff = [c for c in CATS if len({dict(k).get(c) for k in keys}) > 1]
                    label = "・".join(f"{SAY[c]} {''.join(WD[x] for x in days[c])}" if c in days
                                      else ("古紙・衣類 コミュニティ回収" if c == "古" else f"{SAY[c]}なし") for c in diff)
                    n = f"{base}（{label}）"
                if notes:
                    d = (d + "。" if d else "") + "・".join(notes)
                y = YOMI.get(town) or zy.get(wcode, {}).get(town) or kana.yomi(town)
                a = {"r": ward, "n": n, "s": name, "y": y}
                if d:
                    a["d"] = d
                areas.append(a)
    names = {}
    for a in areas:
        names[(a["r"], a["n"])] = names.get((a["r"], a["n"]), 0) + 1
    for (r, n), k in names.items():
        if k > 1:
            problems.append(f"{r}に同じ名前の地区：{n}")
    print(f"大阪市：地区 {len(areas)}・収集日の組み合わせ {len(schedules)}・年末年始 {off[0]}〜{off[1]}（表 {len(table)}行）")
    if problems:
        for p in problems[:50]:
            print("  ！", p)
        raise ValueError(f"市の表と合わないところが {len(problems)} あります")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": list(off), "tentative": tentative}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    src = Path(__file__).resolve().parents[5] / "元データ" / "27_大阪府" / "27100_大阪市" / "2026年度"
    data = make_calendar(src, 2026)
    for a in data["areas"][:12]:
        print(a)
