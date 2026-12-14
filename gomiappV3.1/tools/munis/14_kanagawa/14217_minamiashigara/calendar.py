"""神奈川県 南足柄市（14217）：「令和8年度 資源とごみの収集カレンダー」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

南足柄市のカレンダーは1枚（2ページ）で、自治会の5つの組ごとに
  ・可燃ごみステーションに出せるごみ（燃えるごみ・ペット・プラ・ペーパーリサイクル・カン・ビン）は曜日（毎週／毎月第n）、
  ・もえないごみ（不燃ごみステーション）は自治会ごとに月1回の日付（表）。
PDF の文字は図形（文字として読めない）なので、カレンダーの画像を見て GROUPS に書き写した。
  ・もえないごみの日付は「23木」のように曜日といっしょに書き写し、曜日が日付と合うことを確かめる。
  ・各区分の下の「令和8年12月31日(木)の収集はありません」などの休み（OFF）と、
    「令和9年1月は第2金曜日に収集します」（カン・ビン）はカレンダーのとおり。
  ・祝日のことは書いてないので、祝日も収集（年末年始の休みはカレンダーに書いてある日だけ）。
毎年やること：3月に新しいカレンダーが出たら、GROUPS を書き写しなおす（PDF のファイル名も変わる）。
"""
import datetime as dt
import hashlib
from pathlib import Path

SITE = "https://www.city.minamiashigara.kanagawa.jp"
PAGE = SITE + "/kurashi/gomi/gomi/p06693.html"
NEED = ["収集カレンダー.pdf"]
CATS = ["もえる", "プラ", "紙", "カン", "不燃"]
WD = "月火水木金土日"
# (自治会の組, 燃えるごみ, ペット・プラ, ペーパーリサイクル, カン・ビン（曜日, 第n）, 休み {区分: [日付]}, カン・ビンの代わりの日,
#  もえないごみ [(自治会, …), 4月〜3月の日付])
GROUPS = [
    dict(burn="火金", pla="月", paper="木", off={"もえる": ["2027-01-01"], "プラ": ["2027-01-04"], "紙": ["2026-12-31"]},
         fu=[(("駒形新宿", "生駒"), "第2水", "23木 27水 25木 23木 26水 25金 28水 25水 23水 27水 24水 26金"),
             (("日向", "板屋窪", "日影"), "第2水", "24金 28木 26金 24金 27木 29火 29木 26木 24木 28木 25木 30火"),
             (("グリーンヒル", "矢佐芝"), "第1水", "14火 15金 12金 14火 18火 11金 14水 13金 11金 15金 17水 16火"),
             (("三竹", "いずみ", "沼田"), "第2水", "28火 29金 30火 28火 28金 30水 30金 27金 25金 29金 26金 31水")]),
    dict(burn="月木", pla="火", paper="水", off={"もえる": ["2026-12-31"], "プラ": ["2026-12-29"], "紙": ["2026-12-30"]},
         canmove={"2027-01-01": "2027-01-08"},
         fu=[(("地蔵堂", "矢倉沢", "苅野", "弘西寺", "雨坪"), "第1金", "21火 22金 23火 21火 25火 18金 22木 20金 19土 22金 19金 24水"),
             (("福泉", "関本"), "第1金", "17金 21木 19金 17金 21金 17木 20火 19木 18金 21木 18木 19金"),
             (("広町",), "第1金", "22水 26火 24水 22水 22土 24木 23金 24火 22火 26火 20土 25木")]),
    dict(burn="月木", pla="水", paper="金", off={"もえる": ["2026-12-31"], "プラ": ["2026-12-30"], "紙": ["2027-01-01"]},
         fu=[(("内山", "上怒田", "下怒田"), "第4火", "9木 14木 11木 10金 13木 10木 13火 12木 10木 14木 10水 12金"),
             (("班目", "千津島", "壗下"), "第4火", "10金 13水 10水 9木 12水 9水 8木 11水 9水 13水 6土 11木"),
             (("向田", "竹松"), "第4火", "7火 12火 9火 8水 8土 8火 9金 10火 8火 12火 9火 9火")]),
    dict(burn="月木", pla="金", paper="火", off={"もえる": ["2026-12-31"], "プラ": ["2027-01-01"], "紙": ["2026-12-29"]},
         fu=[(("大雄町", "飯沢"), "第3水", "1水 2土 2火 1水 4火 1火 1木 4水 1火 5火 2火 2火"),
             (("中沼",), "第3水", "4土 8金 5金 7火 7金 4金 7水 7土 4金 8金 5金 5金"),
             (("狩野",), "第3水", "2木 1金 3水 2木 5水 2水 2金 5木 2水 6水 3水 3水"),
             (("和田河原",), "第3水", "3金 7木 4木 3金 6木 3木 6火 6金 3木 7木 4木 4木")]),
    dict(burn="火金", pla="木", paper="月", off={"もえる": ["2027-01-01"], "プラ": ["2026-12-31"], "紙": ["2027-01-04"]},
         fu=[(("山崎",), "第1水", "15水 19火 16火 15水 19水 15火 15木 17火 15火 19火 16火 17水"),
             (("台河原",), "第1水", "14火 15金 12金 14火 18火 11金 14水 13金 11金 15金 17水 16火"),
             (("岩原",), "第1水", "16木 20水 18木 16木 20木 16水 16金 18水 17木 20水 12金 18木")]),
]
YOMI = {"駒形新宿": "こまがたしんしゅく", "生駒": "いこま", "日向": "ひなた", "板屋窪": "いたやくぼ", "日影": "ひかげ",
        "グリーンヒル": "ぐりーんひる", "矢佐芝": "やさしば", "三竹": "みたけ", "いずみ": "いずみ", "沼田": "ぬまた",
        "地蔵堂": "じぞうどう", "矢倉沢": "やぐらさわ", "苅野": "かりの", "弘西寺": "こうさいじ", "雨坪": "あまつぼ",
        "福泉": "ふくせん", "関本": "せきもと", "広町": "ひろまち", "内山": "うちやま", "上怒田": "かみぬた", "下怒田": "しもぬた",
        "班目": "まだらめ", "千津島": "せんづしま", "壗下": "まました", "向田": "むかいだ", "竹松": "たけまつ",
        "大雄町": "だいゆうちょう", "飯沢": "いいざわ", "中沼": "なかぬま", "狩野": "かの", "和田河原": "わだがはら",
        "山崎": "やまざき", "台河原": "だいがはら", "岩原": "いわはら"}


def download(year, dest, web, plan):
    plan.add(PAGE, dest / "収集カレンダー.html")
    want = f"令和{'０１２３４５６７８９'[year - 2018] if year - 2018 < 10 else year - 2018}年度資源とごみの収集カレンダー"
    for url, label in web.links(web.text(web.get(PAGE)), PAGE):
        if url.endswith(".pdf") and label.replace(".pdf", "").strip() in (want, want.replace("８", "8")):
            plan.add(url, dest / NEED[0])
            return
    plan.problem(f"市のページに「{want}」の PDF が見つかりません：{PAGE}")


def make_calendar(folder, year):
    folder = Path(folder)
    if year != 2026:
        raise ValueError("GROUPS は令和8年度のカレンダーを書き写したもの。新しい年度のカレンダーを見て書きなおす")
    pdf = folder / NEED[0]
    print(f"南足柄市：カレンダー {pdf.name}（md5 {hashlib.md5(pdf.read_bytes()).hexdigest()[:12]}）。日付は画像を見て書き写したもの")
    months = [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]
    start, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    schedules, areas = {}, []
    for g in GROUPS:
        for towns, can, dates in g["fu"]:
            cw, cn = can[-1], int(can[1])
            days = {}
            d = start
            while d <= end:
                w, nth = WD[d.weekday()], (d.day - 1) // 7 + 1
                iso = d.isoformat()
                cs = []
                for c, ws in (("もえる", g["burn"]), ("プラ", g["pla"]), ("紙", g["paper"])):
                    if w in ws and iso not in g["off"].get(c, []):
                        cs.append(c)
                if w == cw and nth == cn:
                    iso2 = g.get("canmove", {}).get(iso, iso)
                    days.setdefault(iso2, []).append("カン")
                if cs:
                    days.setdefault(iso, []).extend(cs)
                d += dt.timedelta(days=1)
            ds = dates.split()
            if len(ds) != 12:
                raise ValueError(f"{towns}：もえないごみの日付が {len(ds)}（12のはず）")
            for (y, m), s in zip(months, ds):
                day = dt.date(y, m, int(s[:-1]))
                if WD[day.weekday()] != s[-1]:
                    raise ValueError(f"{towns} {m}月 {s}：曜日が日付と合いません（書き写しまちがい）")
                days.setdefault(day.isoformat(), []).append("不燃")
            days = {k: sorted(v, key=CATS.index) for k, v in sorted(days.items())}
            sname = "・".join(towns)
            rules = {"もえる": f"毎週{'・'.join(g['burn'])}曜日", "プラ": f"毎週{g['pla']}曜日", "紙": f"毎週{g['paper']}曜日",
                     "カン": f"毎月{can}曜日", "不燃": "月1回（カレンダーの日）"}
            schedules[sname] = {"rules": rules, "days": days, "moved": {}}
            for t in towns:
                areas.append({"n": t, "s": sname, "y": YOMI[t]})
    print(f"南足柄市：自治会 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas, "yearEnd": {"off": [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}
