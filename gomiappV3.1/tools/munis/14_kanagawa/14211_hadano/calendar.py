"""神奈川県 秦野市（14211）：「資源とごみの分別カレンダー」（地区記号ごと）の読み上げソフト対応版（HTML）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

秦野市の収集日は**地区記号**（南A・西C・北 など20）ごとに決まる。収集場所の看板に地区記号が書いてある。
  ・地区記号ごとのカレンダー PDF（`2026_calendar_<地区>.pdf`）は**画像**なので使わない。
    同じ中身の「読み上げソフト対応版」の HTML（地区ごと7ページ。`読み上げ_<地区>.html`）を読む。
      可燃ごみ（毎週2日）・草木類（週後半の可燃ごみの日）・プラスチック（ペットボトルも。毎週水曜日）… 曜日と、年末・年始の「○日まで」「○日から」
      資源物（隔週）・不燃ごみ（月1回）・蛍光灯など（月1回）… 日付の一覧
      廃食用油 … その月の1回目の資源物の日
    日付の一覧の曜日が、書いてある曜日（「毎月隔週金曜日」など）と合わなければ止める。
  ・地区（住所）：「令和8年度資源とごみの分別カレンダー」のページ（`分別カレンダー.html`）の住所の表（住所 → 地区記号）。
    番地や小田急線の北・南などで分かれる行も、市の表の書き方のまま1つの地区にする。
  ・祝日も収集する。年末年始は、可燃ごみ・プラスチックの「年末は○日まで、年始は○日から」のあいだを休みにする。
"""
import datetime as dt
import html as H
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

SITE = "https://www.city.hadano.kanagawa.jp"
LIST_PAGE = SITE + "/soshiki/7/1046/1/2/5/13041.html"
READ_PAGES = {"本町": 13042, "大根": 13043, "西": 13044, "鶴巻": 13045, "北": 13046, "東": 13047, "南": 13048}
NEED = ["分別カレンダー.html"] + [f"読み上げ_{k}.html" for k in READ_PAGES]
WD = "月火水木金土日"
CATS = ["もえる", "草木", "プラ", "資源", "油", "もえない", "蛍光灯"]
ROW = {"可燃ごみ": "もえる", "プラスチック": "プラ", "資源物": "資源", "不燃ごみ": "もえない", "蛍光灯": "蛍光灯"}
YOMI = {}


def text(s):
    return re.sub(r"\s+", "", H.unescape(re.sub(r"<[^>]+>", "", s)))


def zip_yomi():
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "14_kanagawa.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "14211" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[t] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


ZIP = None


def yomi(n):
    global ZIP
    if ZIP is None:
        ZIP = zip_yomi()
    base = re.sub(r"（.*|の一部.*|\d.*|[一二三四五六七八九十].*丁目.*", "", n)
    y = ZIP.get(base) or ZIP.get(base.replace("ヶ", "ケ")) or YOMI.get(base) or kana.yomi(base)
    return y.replace("ゖ", "が")


def download(year, dest, web, plan):
    plan.add(LIST_PAGE, dest / "分別カレンダー.html")
    for k, pid in READ_PAGES.items():
        plan.add(f"{SITE}/soshiki/7/1046/1/2/5/{pid}.html", dest / f"読み上げ_{k}.html")


def weekly(year, wds, stop=None, start=None):
    d, end, out = dt.date(year, 4, 1), dt.date(year + 1, 3, 31), []
    while d <= end:
        k = d.isoformat()
        if WD[d.weekday()] in wds and not (stop and start and stop < k < start):
            out.append(k)
        d += dt.timedelta(days=1)
    return out


def iso(y, m, d):
    return dt.date(int(y), int(m), int(d)).isoformat()


def read_district(name, body, year):
    """地区記号の1つの表 → (決まり, {日付: [区分]}, 年末の最後の日, 年始の最初の日)"""
    rules, days, ends = {}, {}, []
    for th, td in re.findall(r'<th scope="row">(.*?)</th>\s*<td>(.*?)</td>', body, re.S):
        head = text(th)
        key = next((v for k, v in ROW.items() if head.startswith(k)), None)
        if key is None:
            raise ValueError(f"{name}：表の行「{head}」がわかりません")
        td_t = text(td)
        m = re.search(r"年末は(\d+)年(\d+)月(\d+)日まで、年始は(\d+)年(\d+)月(\d+)日から", td_t)
        stop = start = None
        if m:
            stop, start = iso(*m.groups()[:3]), iso(*m.groups()[3:])
            ends.append((stop, start))
        w = re.match(r"毎週(.)曜日(?:と(.)曜日)?", td_t)
        if w and key in ("もえる", "プラ"):
            wds = "".join(x for x in w.groups() if x)
            ds = weekly(year, wds, stop, start)
            rules[key] = f"毎週{'・'.join(wds)}曜日"
            if key == "もえる":
                late = max(wds, key=WD.index)
                rules["草木"] = f"毎週{late}曜日（週後半の可燃ごみの日）"
                for k in weekly(year, late, stop, start):
                    days.setdefault(k, []).append("草木")
            for k in ds:
                days.setdefault(k, []).append(key)
            continue
        say = re.match(r"(\D*?(?:\d回)?\D*?曜日)", td_t)  # 「月隔週月曜日」（「毎」がない）もある
        if not say:
            raise ValueError(f"{name}：{head} の決まりが読めません（{td_t[:40]}）")
        rules[key] = say[1] if say[1].startswith("毎") else "毎" + say[1]
        ds = []
        for yb, rest in re.findall(r"(\d{4})年(.*?)(?=\d{4}年|$)", re.sub(r"<[^>]+>", " ", td.replace("&nbsp;", " ")), re.S):
            for mo, dd in re.findall(r"(\d+)月([\d日、\s]+)", rest):
                for d1 in re.findall(r"(\d+)日", dd):
                    ds.append(iso(yb, mo, d1))
        want = say[1][-3]
        bad = [k for k in ds if WD[dt.date.fromisoformat(k).weekday()] != want]
        if bad or not ds:
            raise ValueError(f"{name}：{head} の日付の曜日が「{say[1]}」と合いません（{bad or 'なし'}）")
        if not all(f"{year}-04-01" <= k <= f"{year + 1}-03-31" for k in ds):
            raise ValueError(f"{name}：{head} に年度の外の日付があります")
        for k in ds:
            days.setdefault(k, []).append(key)
        if key == "資源":
            first = {}
            for k in sorted(ds):
                first.setdefault(k[:7], k)
            rules["油"] = "その月の1回目の資源物の日"
            for k in first.values():
                days[k].append("油")
    for need in ("もえる", "プラ", "資源", "もえない", "蛍光灯"):
        if need not in rules:
            raise ValueError(f"{name}：{need} の行がありません")
    days = {k: sorted(set(v), key=CATS.index) for k, v in sorted(days.items())}
    return {c: rules[c] for c in CATS}, days, ends


def read_areas(folder):
    t = (Path(folder) / "分別カレンダー.html").read_bytes().decode("utf-8")
    out = []
    for tr in re.findall(r"<tr>(.*?)</tr>", t, re.S):
        th = re.findall(r'<th scope="row">(.*?)</th>', tr, re.S)
        td = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if not th or len(td) < 2 or text(th[0]) == "住所":
            continue
        n = text(th[0]).replace("(", "（").replace(")", "）")
        s = re.sub(r"[（(]PDF.*", "", text(td[0]))
        out.append((n, s))
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    schedules, ends = {}, set()
    for k in READ_PAGES:
        t = (folder / f"読み上げ_{k}.html").read_bytes().decode("utf-8")
        parts = re.split(r'<h2><span class="bg"><span class="bg2"><span class="bg3">', t)[1:]
        for p in parts:
            name = text(p.split("<", 1)[0])
            if "<caption>" not in p or not name.endswith(tuple("ABCDE上")) and name not in ("北",):
                continue
            body = p[p.index("<caption>"):p.index("</table>")]
            towns = [text(x) for x in re.findall(r"<li>(.*?)</li>", p[:p.index("<table")], re.S)]
            rules, days, e = read_district(name, body, year)
            schedules[name] = {"rules": rules, "days": days, "moved": {}, "towns": towns}
            ends |= set(e)
    if len(schedules) != 20:
        raise ValueError(f"地区記号が20ではありません：{sorted(schedules)}")
    areas = []
    for n, s in read_areas(folder):
        if s not in schedules:
            raise ValueError(f"住所の表の「{n}」の地区記号「{s}」が読み上げ版にありません")
        areas.append({"n": n, "s": s, "y": yomi(n)})
    used = {a["s"] for a in areas}
    if used != set(schedules):
        raise ValueError(f"住所の表にない地区記号：{set(schedules) - used}")
    for s in schedules.values():
        s.pop("towns")
    last = max(a for a, b in ends)
    first = min(b for a, b in ends)
    off = [(dt.date.fromisoformat(last) + dt.timedelta(days=1)).isoformat(), (dt.date.fromisoformat(first) - dt.timedelta(days=1)).isoformat()]
    print(f"秦野市：地区 {len(areas)}・地区記号 {len(schedules)}・年末年始 {off[0]}〜{off[1]}")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": off, "tentative": False}}
