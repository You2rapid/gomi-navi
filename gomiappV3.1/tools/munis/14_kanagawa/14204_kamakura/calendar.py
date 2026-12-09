"""神奈川県 鎌倉市（14204）：「地区別収集カレンダー」（曜日の表）と「年末年始収集カレンダー」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

鎌倉市の収集日は、地区（町名）ごとに**曜日**で決まる（月〜金。祝日も収集）。
  ・「地区別収集カレンダー」（`calendar2026.pdf`。令和8年4月1日から）は**画像の PDF**なので、表を見て TABLE に書き写した（23行）。
    毎週の区分（燃やすごみ 週2回・紙類・布類・ペットボトル・植木剪定材・飲食用カン・ビン・容器包装プラスチック 週1回）と、
    月1回の区分（燃えないごみ・危険・有害ごみ・使用済み食用油が同じ「○回目」、製品プラスチックは別の「○回目」。同じ曜日）。
    「○回目」は「その月の○回目のその曜日」（第○週ではない。カレンダーの注のとおり）。
  ・見くらべ（check_table）：冊子「資源物とごみの分け方・出し方」（`../品目/wakekatadasikata.pdf`）の1〜2ページに同じ表が**文字で**あるので、
    行ごとに地区名・曜日・区分・回目を読んで TABLE と見くらべる（ちがえば止める）。
  ・参考：「地区別収集カレンダー（曜日変更対象地域抜粋）」（`youbihenkoukarenda.pdf`。文字で読める）に、4月から曜日がかわった地区の変更前・変更後がある。
  ・年末年始（YEAR_END）：「資源物とごみの年末年始収集カレンダー」（`yearend.pdf`）を書き写した。12/31〜1/3 はどの地区も休み。
    12/29・12/30 は地区のまとまりごとに決まった品目だけ（ほかの品目は収集なし）。1/1（金）分の振替が 12/25 にある地区（山ノ内・小袋谷）もある。

フォルダ（元データ/14_神奈川県/14204_鎌倉市/<年度>年度/）に置くもの:
  家庭系ごみの収集日.html（https://www.city.kamakura.kanagawa.jp/imacs/day.html）・calendar2026.pdf・youbihenkoukarenda.pdf
  年末年始.html・yearend.pdf
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402

BOOKLET = "wakekatadasikata.pdf"   # 元データ/…/14204_鎌倉市/品目/ にある冊子（品目と同じ）
TEXT2CAT = {"燃やすごみ": "もえる", "紙類・布類": "紙布", "ペットボトル": "ペット", "植木剪定材": "植木",
            "飲食用カン・ビン": "かんびん", "容器包装プラスチック": "容器プラ"}

SITE = "https://www.city.kamakura.kanagawa.jp"
DAY_PAGE = SITE + "/imacs/day.html"
YE_PAGE = SITE + "/imacs/r3nenmatunennsigomi.html"
NEED = ["家庭系ごみの収集日.html", "calendar2026.pdf", "youbihenkoukarenda.pdf", "年末年始.html", "yearend.pdf"]
WD = "月火水木金"
CATS = ["もえる", "紙", "布", "ペット", "植木", "かんびん", "容器プラ", "もえない", "有害", "油", "製品プラ"]
MONTHLY = ["もえない", "有害", "油"]

# 地区別収集カレンダー（令和8年4月から）を書き写したもの：
#   (地区の名前（表の1行）, {毎週の区分: 曜日}, 月1回の曜日, 燃えないごみなどの回目, 製品プラの回目)
TABLE = [
    (["十二所", "浄明寺", "二階堂"], {"もえる": "月木", "紙布": "火", "ペット": "水", "植木": "水", "かんびん": "金", "容器プラ": "金"}, "火", 1, 3),
    (["西御門", "雪ノ下", "扇ガ谷", "小町", "御成町", "佐助"], {"もえる": "月木", "紙布": "火", "ペット": "水", "植木": "水", "かんびん": "金", "容器プラ": "金"}, "火", 2, 4),
    (["大町", "材木座"], {"もえる": "月木", "紙布": "火", "ペット": "水", "植木": "水", "かんびん": "金", "容器プラ": "金"}, "火", 3, 2),
    (["由比ガ浜", "笹目町"], {"もえる": "月木", "かんびん": "火", "容器プラ": "火", "ペット": "水", "植木": "水", "紙布": "金"}, "金", 2, 4),
    (["長谷", "極楽寺", "坂ノ下"], {"紙布": "月", "植木": "月", "もえる": "火金", "ペット": "水", "かんびん": "木", "容器プラ": "木"}, "水", 1, 3),
    (["稲村ガ崎", "七里ガ浜東"], {"紙布": "月", "容器プラ": "月", "もえる": "火金", "ペット": "水", "かんびん": "木", "植木": "木"}, "水", 1, 3),
    (["腰越一丁目〜五丁目", "津西"], {"植木": "月", "容器プラ": "月", "もえる": "火金", "かんびん": "水", "ペット": "水", "紙布": "木"}, "木", 2, 3),
    (["腰越（未表示地区）", "津", "七里ガ浜"], {"植木": "月", "容器プラ": "月", "もえる": "火金", "かんびん": "水", "ペット": "水", "紙布": "木"}, "木", 3, 1),
    (["西鎌倉", "鎌倉山"], {"紙布": "月", "植木": "月", "もえる": "火金", "ペット": "水", "かんびん": "木", "容器プラ": "木"}, "水", 1, 3),
    (["梶原（未表示地区）", "寺分（未表示地区）"], {"もえる": "月木", "植木": "火", "容器プラ": "火", "ペット": "水", "紙布": "金", "かんびん": "金"}, "水", 4, 2),
    (["上町屋", "手広"], {"紙布": "月", "植木": "月", "もえる": "火金", "ペット": "水", "かんびん": "木", "容器プラ": "木"}, "水", 2, 4),
    (["笛田", "常盤"], {"紙布": "月", "植木": "月", "もえる": "火金", "ペット": "水", "かんびん": "木", "容器プラ": "木"}, "水", 3, 1),
    (["梶原一丁目〜五丁目", "寺分一丁目〜三丁目", "山崎（うぐいす山）"], {"もえる": "月木", "植木": "火", "容器プラ": "火", "ペット": "水", "紙布": "金", "かんびん": "金"}, "水", 4, 2),
    (["山ノ内"], {"もえる": "月木", "植木": "火", "容器プラ": "火", "紙布": "水", "ペット": "水", "かんびん": "金"}, "金", 1, 3),
    (["台（未表示地区）"], {"紙布": "月", "容器プラ": "月", "もえる": "火金", "かんびん": "水", "ペット": "水", "植木": "木"}, "木", 4, 2),
    (["小袋谷"], {"もえる": "月木", "植木": "火", "容器プラ": "火", "紙布": "水", "ペット": "水", "かんびん": "金"}, "金", 3, 1),
    (["山崎（うぐいす山除く）", "台一丁目〜五丁目"], {"紙布": "月", "容器プラ": "月", "もえる": "火金", "かんびん": "水", "ペット": "水", "植木": "木"}, "木", 4, 2),
    (["大船一丁目〜五丁目", "大船（未表示地区）"], {"もえる": "月木", "かんびん": "火", "ペット": "水", "植木": "水", "紙布": "金", "容器プラ": "金"}, "火", 3, 1),
    (["高野", "今泉", "今泉台"], {"もえる": "月木", "かんびん": "火", "ペット": "水", "植木": "水", "紙布": "金", "容器プラ": "金"}, "火", 4, 2),
    (["岩瀬", "大船六丁目"], {"もえる": "月木", "かんびん": "火", "ペット": "水", "植木": "水", "紙布": "金", "容器プラ": "金"}, "火", 2, 4),
    (["岡本"], {"かんびん": "月", "植木": "月", "もえる": "火金", "紙布": "水", "ペット": "水", "容器プラ": "木"}, "木", 1, 4),
    (["植木"], {"かんびん": "月", "植木": "月", "もえる": "火金", "紙布": "水", "ペット": "水", "容器プラ": "木"}, "木", 2, 4),
    (["玉縄", "城廻", "関谷"], {"かんびん": "月", "植木": "月", "もえる": "火金", "紙布": "水", "ペット": "水", "容器プラ": "木"}, "木", 3, 1),
]

# 年末年始（年末年始収集カレンダー）：地区のまとまり → {日付: [区分]}（12/29〜1/3 はこれだけ。ない日は収集なし）、add は通常の日に足すもの
YEAR_END = {
    2026: {
        "off": ("2026-12-31", "2027-01-03"),
        "groups": [
            (["植木", "岡本", "鎌倉山", "上町屋", "極楽寺", "坂ノ下", "城廻", "関谷", "玉縄", "手広", "常盤", "西鎌倉", "長谷", "笛田"],
             {"2026-12-29": ["もえる"], "2026-12-30": ["容器プラ"]}, {}),
            (["稲村ガ崎", "腰越", "七里ガ浜", "七里ガ浜東", "台", "津", "津西", "山崎（うぐいす山除く）"],
             {"2026-12-29": ["もえる"]}, {}),
            (["今泉", "今泉台", "岩瀬", "扇ガ谷", "大船", "大町", "御成町", "小町", "材木座", "佐助", "十二所", "浄明寺", "高野", "二階堂", "西御門", "雪ノ下"],
             {"2026-12-29": ["容器プラ"]}, {}),
            (["梶原", "笹目町", "寺分", "山崎（うぐいす山）", "由比ガ浜"], {"2026-12-29": ["容器プラ"]}, {}),
            (["山ノ内"], {"2026-12-29": ["容器プラ"]}, {"2026-12-25": ["かんびん", "もえない", "有害", "油"]}),
            (["小袋谷"], {"2026-12-29": ["容器プラ"]}, {"2026-12-25": ["かんびん", "製品プラ"]}),
        ],
    },
}
YOMI = {"十二所": "じゅうにそ", "浄明寺": "じょうみょうじ", "二階堂": "にかいどう", "西御門": "にしみかど", "雪ノ下": "ゆきのした",
        "扇ガ谷": "おうぎがやつ", "小町": "こまち", "御成町": "おなりまち", "佐助": "さすけ", "大町": "おおまち", "材木座": "ざいもくざ",
        "由比ガ浜": "ゆいがはま", "笹目町": "ささめまち", "長谷": "はせ", "極楽寺": "ごくらくじ", "坂ノ下": "さかのした",
        "稲村ガ崎": "いなむらがさき", "七里ガ浜東": "しちりがはまひがし", "七里ガ浜": "しちりがはま", "腰越": "こしごえ", "津西": "つにし", "津": "つ",
        "西鎌倉": "にしかまくら", "鎌倉山": "かまくらやま", "梶原": "かじわら", "寺分": "てらぶん", "上町屋": "かみまちや", "手広": "てびろ",
        "笛田": "ふえだ", "常盤": "ときわ", "山崎": "やまざき", "山ノ内": "やまのうち", "台": "だい", "小袋谷": "こぶくろや", "大船": "おおふな",
        "高野": "たかの", "今泉": "いまいずみ", "今泉台": "いまいずみだい", "岩瀬": "いわせ", "岡本": "おかもと", "植木": "うえき",
        "玉縄": "たまなわ", "城廻": "しろめぐり", "関谷": "せきや"}


def base(n):
    """地区の名前 → 町名（「腰越一丁目〜五丁目」→「腰越」。山崎はうぐいす山かどうかを残す）"""
    if n.startswith("山崎"):
        return n
    return re.sub(r"（.*?）|[一二三四五六七八九十]+丁目.*", "", n)


def yomi(n):
    b = base(n) if not n.startswith("山崎") else "山崎"
    y = YOMI.get(b) or kana.yomi(b)
    m = re.search(r"([一二三四五六七八九十]+)丁目(?:〜([一二三四五六七八九十]+)丁目)?", n)
    if m:
        y += kana.yomi(m[0].replace("〜", "から"))
    return y


def days_of(year, wd, nth=None):
    d, end, out = dt.date(year, 4, 1), dt.date(year + 1, 3, 31), []
    while d <= end:
        if d.weekday() < 5 and WD[d.weekday()] in wd and (nth is None or (d.day - 1) // 7 + 1 == nth):
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def download(year, dest, web, plan):
    raw = web.get(DAY_PAGE)
    plan.add(DAY_PAGE, dest / "家庭系ごみの収集日.html", raw)
    page = raw.decode("utf-8", "replace")
    for name in ("calendar2026.pdf", "youbihenkoukarenda.pdf"):
        u = next((u for u in re.findall(r'href="([^"]+\.pdf)"', page) if u.endswith(name)), None)
        if not u:
            plan.problem(f"{DAY_PAGE} に {name} がありません（カレンダーがかわった？ calendar.py の TABLE を書きなおす）")
            continue
        plan.add(SITE + u if u.startswith("/") else u, dest / name)
    raw = web.get(YE_PAGE)
    plan.add(YE_PAGE, dest / "年末年始.html", raw)
    plan.add(SITE + "/imacs/documents/yearend.pdf", dest / "yearend.pdf")


def check_table(folder):
    """冊子の1〜2ページの表（文字）を読んで TABLE と見くらべる"""
    import pymupdf
    pdf = Path(folder).parent / "品目" / BOOKLET
    if not pdf.exists():
        print(f"  （見くらべなし：{pdf.name} がない）")
        return
    rows = []
    for page in list(pymupdf.open(pdf))[1:3]:
        lines = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                t = re.sub(r"[\x00-\x1f]", "", "".join(sp["text"] for sp in ln["spans"])).strip()
                x0, y0, x1, y1 = ln["bbox"]
                if t and 25 <= x0 < 560:   # 左右のはしの見出し（つめ）はのぞく
                    lines.append((t, (x0 + x1) / 2, (y0 + y1) / 2, x0))
        foot = min([y for t, x, y, _ in lines if t.startswith("月１回")] + [805])
        lines = [ln for ln in lines if ln[2] < foot - 5]
        head = {t: x for t, x, y, _ in lines if t in tuple(WD) and y < 100}
        left = head["月"] - 45
        names = sorted((y, t) for t, x, y, x0 in lines if x0 < left and y > 100 and not t.startswith("※"))
        groups = []
        for y, t in names:
            if groups and y - groups[-1][-1][0] < 16:
                groups[-1].append((y, t))
            else:
                groups.append([(y, t)])
        cent = [sum(y for y, _ in g) / len(g) for g in groups]
        found = [{"name": "".join(t for _, t in g), "w": {}, "m": None, "p": None} for g in groups]
        for t, x, y, x0 in lines:
            if x0 < left or y < 100:
                continue
            col = min(WD, key=lambda d: abs(head[d] - x))
            i = min(range(len(cent)), key=lambda k: abs(cent[k] - y))
            m = re.match(r"（(\d)回目）(.+)", t)
            if m and "製品" in m[2]:
                found[i]["p"] = (col, int(m[1]))
            elif m:
                found[i]["m"] = (col, int(m[1]))
            elif t in TEXT2CAT:
                found[i]["w"].setdefault(TEXT2CAT[t], "")
                found[i]["w"][TEXT2CAT[t]] += col
        rows += found
    bad = []
    if len(rows) != len(TABLE):
        bad.append(f"行の数 冊子 {len(rows)}・TABLE {len(TABLE)}")
    for r, (names, weekly, mwd, mnth, pnth) in zip(rows, TABLE):
        want = {k: "".join(sorted(v, key=WD.index)) for k, v in weekly.items()}
        got = {k: "".join(sorted(v, key=WD.index)) for k, v in r["w"].items()}
        nm = re.sub(r"[()（）〜～・\s]", "", r["name"])
        if got != want or r["m"] != (mwd, mnth) or r["p"] != (mwd, pnth) or nm != re.sub(r"[()（）〜～・\s]", "", "".join(names)):
            bad.append(f"{r['name']}：冊子 {got} {r['m']} {r['p']}／TABLE {'・'.join(names)} {want} {(mwd, mnth)} {(mwd, pnth)}")
    if bad:
        raise ValueError("地区別収集カレンダーが冊子とちがう：\n  " + "\n  ".join(bad))
    print(f"  冊子の表と TABLE が一致（{len(rows)}行）")


def make_calendar(folder, year):
    check_table(folder)
    ye = YEAR_END.get(year)
    if ye is None:
        raise ValueError(f"{year}年度の年末年始が calendar.py の YEAR_END にありません（市の「年末年始収集カレンダー」を見て足す）")
    lo, hi = f"{year}-12-29", f"{year + 1}-01-03"
    groups = {}
    for towns, special, add in ye["groups"]:
        g = (special, add)
        for t in towns:
            groups[t] = g
    schedules, areas = {}, []
    for names, weekly, mwd, mnth, pnth in TABLE:
        sname = "・".join(names)
        rules, days = {}, {}
        for c in CATS:
            w = weekly.get("紙布" if c in ("紙", "布") else c)
            if w:
                rules[c] = f"毎週{'・'.join(w)}曜日"
                ds = days_of(year, w)
            elif c in MONTHLY:
                rules[c] = f"毎月{mnth}回目の{mwd}曜日"
                ds = days_of(year, mwd, mnth)
            else:
                rules[c] = f"毎月{pnth}回目の{mwd}曜日"
                ds = days_of(year, mwd, pnth)
            for k in ds:
                if not lo <= k <= hi:
                    days.setdefault(k, []).append(c)
        sp = groups.get(base(names[0]))
        if sp is None or any(groups.get(base(n)) is not sp for n in names):
            raise ValueError(f"{sname}：年末年始のまとまりが決まりません（YEAR_END の groups を見る）")
        special, add = sp
        for k, cs in list(special.items()) + list(add.items()):
            days[k] = sorted(set(days.get(k, [])) | set(cs), key=CATS.index)
        schedules[sname] = {"rules": rules, "days": dict(sorted(days.items())), "moved": {}}
        for n in names:
            areas.append({"n": n, "s": sname, "y": yomi(n)})
    print(f"鎌倉市：地区 {len(areas)}・日程 {len(schedules)}・年末年始 {ye['off'][0]}〜{ye['off'][1]}")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": list(ye["off"]), "tentative": False}}
