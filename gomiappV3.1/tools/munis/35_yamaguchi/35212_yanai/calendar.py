"""山口県 柳井市（35212）：「柳井市ごみ収集カレンダー（2026年度対応版）」（Excel）の自治会ごとの収集日程の表から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「令和8年度柳井市ごみ収集カレンダー」 https://www.city-yanai.jp/site/gomi-risaikuru/yanai-gomicalender-r8.html
  に Excel のカレンダー（地区・自治会をえらぶと1年分のカレンダーになる）がある。
  Excel のかくれたシート「収集日程」に、自治会ごとの「可燃ごみ（曜日2つ）・カン金属・不燃/ビン/電池・ペットボトル・古紙/粗大（第○曜日）・備考」がある。
  これを読んで、曜日・第○曜日から1年分の日を作る（Excel のカレンダーも同じ表から作っている）。

祝日・年末年始（市の「ごみの出し方」のページと「ごみ出しガイドブック」の文）:
  可燃ごみ … 「月曜日の祝日及び祝日の振替休日は収集します」「月曜日以外の祝日は収集しません」。
              → 月曜日の祝日・振替休日は収集、それ以外の祝日・休日（国民の休日をふくむ）は休み。
  不燃・カン金属・ビン・電池・ペットボトル・古紙 … 「祝日及び振替休日でも収集します」。
  粗大ごみ … 「祝日及び振替休日の場合は、次の平日に収集します」（予約制）。古紙と同じ日なので、古紙と分けた区分にする。
  年末年始（12月31日〜1月3日）・ゴールデンウィーク … 「休みまたは一部変更となり、広報及びホームページでお知らせします」。
              カレンダーのページは「準備中」（2026-12-03）。→ 12/31〜1/3 を休みとし、「未定」と出す（yearEnd の tentative）。
              変更が出たら YEAR_END に足して作り直す。

自治会の表の備考:
  「ペットボトルの定期収集はありません」「古紙の（定期）収集はありません」→ その区分を入れない。
  「市による定期収集はありません」（4つ）→ 地区に入れない。
  平郡地区（10）→ 「収集日は平郡出張所・西平郡連絡所にお問い合わせください」で日がないので、地区に入れない（README の人がやること）。
  ほかの備考（黒杭・長野・余田畑の「第○曜日には…」）は表の列と同じことなので、合うかだけ確かめる。
"""
import collections
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402
import xlsx  # noqa: E402

SITE = "https://www.city-yanai.jp"
NEED = ["カレンダーのページ.html", "ごみ収集カレンダー.xlsx"]
SHEET = "収集日程"
HEAD = ["", "", "可燃ごみ", "可燃ごみ", "カン金属", "不燃/ビン/電池", "ペットボトル", "古紙/粗大", "備考１", "備考２"]
REGIONS = ["柳井", "日積", "伊陸", "新庄", "余田", "伊保庄", "阿月", "大畠"]     # 平郡は日がない（問い合わせ）
HOLD_REGION = "平郡"
NO_CITY = "市による定期収集はありません。"
NO_PET = {"※ペットボトルの定期収集はありません。"}
NO_PAPER = {"※古紙の収集はありません。", "※古紙の定期収集はありません。"}
SAME_AS_COLUMNS = {      # 列と同じことを書いた備考 → 合うか確かめる（区分, 第n曜日）
    "黒杭": [("カン金属", "第3月曜日"), ("PET", "第4月曜日"), ("古紙粗大", "第2月曜日")],
    "長野": [("カン金属", "第1金曜日"), ("PET", "第2金曜日"), ("古紙粗大", "第4金曜日")],     # 備考は「第1金月曜日」（書きまちがい）
    "余田畑": [("古紙粗大", "第2月曜日"), ("カン金属", "第3月曜日"), ("PET", "第4月曜日")],
}
# 年度ごとの年末年始の変更（市の発表が出たら書く）。なければ 12/31〜1/3 を休み（未定）にする
YEAR_END = {}
DEFAULT_OFF = ("12-31", "01-03")
ORDER = ["可燃", "カン金属", "不燃ビン電池", "PET", "古紙", "粗大"]
WD = "月火水木金土日"


def nf(t):
    t = unicodedata.normalize("NFKC", t).strip()
    return t.replace("(", "（").replace(")", "）")


def holidays(year):
    csv = M.holiday_csv(year)
    if not csv.exists():
        raise SystemExit(f"祝日の CSV がありません：{csv}")
    out = {}
    for line in csv.read_text(encoding="cp932", errors="replace").splitlines()[1:]:
        p = line.split(",")
        try:
            d = dt.datetime.strptime(p[0], "%Y/%m/%d").date()
        except ValueError:
            continue
        out[d] = p[1].strip() if len(p) > 1 else ""
    return out


def is_furikae(d, hol):
    """振替休日か（「休日」で、前に続く祝日をさかのぼると日曜日の祝日がある）。国民の休日は False"""
    if hol.get(d) != "休日":
        return False
    x = d - dt.timedelta(days=1)
    while x in hol:
        if x.weekday() == 6:
            return True
        x -= dt.timedelta(days=1)
    return False


def nth(spec):
    m = re.fullmatch(r"第([1-4])([月火水木金])曜日", spec)
    if not m:
        raise SystemExit(f"収集日程の「{spec}」が読めません（第○○曜日の形でない）")
    return int(m.group(1)), WD.index(m.group(2))


def weekly(spec):
    m = re.fullmatch(r"([月火水木金])曜日", spec)
    if not m:
        raise SystemExit(f"収集日程の「{spec}」が読めません（○曜日の形でない）")
    return WD.index(m.group(1))


def fiscal_days(year):
    d = dt.date(year, 4, 1)
    while d <= dt.date(year + 1, 3, 31):
        yield d
        d += dt.timedelta(days=1)


def read_table(folder):
    rows = xlsx.sheets(Path(folder) / "ごみ収集カレンダー.xlsx").get(SHEET)
    if not rows:
        raise SystemExit(f"Excel に「{SHEET}」のシートがありません（Excel の形が変わった？）")
    if [nf(x) for x in rows[0][:10]] != [nf(x) for x in HEAD]:
        raise SystemExit(f"「{SHEET}」の見出しが変わりました：{rows[0][:10]}")
    out = []
    for r in rows[1:]:
        r = (r + [""] * 10)[:10]
        if not r[0]:
            continue
        out.append([nf(x) for x in r])
    return out


def make_calendar(folder, year):
    rows = read_table(folder)
    hol = holidays(year)
    ye = YEAR_END.get(year)
    off = (dt.date.fromisoformat(f"{year}-{DEFAULT_OFF[0]}"), dt.date.fromisoformat(f"{year + 1}-{DEFAULT_OFF[1]}"))
    if not ye:
        print(f"  ！ {year}年度の年末年始（YEAR_END）がまだありません。12/31〜1/3 を休みとして作ります（未定）。"
              "市の「年末年始の収集日程」が出たら YEAR_END に足して作り直す")

    names = collections.Counter(r[1] for r in rows if r[0] in REGIONS)
    schedules, areas, sig_key = {}, [], {}
    skipped, held = [], []
    for region, name, k1, k2, can, funen, pet, koshi, note1, note2 in rows:
        notes = {note1, note2} - {""}
        if region == HOLD_REGION:
            held.append(name)
            continue
        if region not in REGIONS:
            raise SystemExit(f"知らない地区「{region}」（{name}）があります（REGIONS を直す）")
        if NO_CITY in notes:
            skipped.append(name)
            continue
        cols = {"カン金属": can, "PET": pet, "古紙粗大": koshi}
        for c, spec in SAME_AS_COLUMNS.get(name, []):
            if cols[c] != spec:
                raise SystemExit(f"{name}：備考の「{c} {spec}」と表の列（{cols[c]}）が合いません")
        known = NO_PET | NO_PAPER | {n for n in notes if n.startswith("※姫田川") or n.startswith("※鉄道")}
        if name in SAME_AS_COLUMNS:
            known |= notes
        if notes - known:
            raise SystemExit(f"{name}：知らない備考 {notes - known}（calendar.py で扱いを決める）")
        no_pet = bool(notes & NO_PET)
        no_paper = bool(notes & NO_PAPER)
        sig = (k1, k2, can, funen, "" if no_pet else pet, "" if no_paper else koshi, koshi)
        if sig not in sig_key:
            wk = sorted({weekly(k1), weekly(k2)})
            spec = {"カン金属": nth(can), "不燃ビン電池": nth(funen), "PET": None if no_pet else nth(pet),
                    "古紙": None if no_paper else nth(koshi), "粗大": nth(koshi)}
            days = collections.defaultdict(list)
            moved = collections.defaultdict(list)
            for d in fiscal_days(year):
                if d.weekday() in wk and (d not in hol or d.weekday() == 0 or is_furikae(d, hol)):
                    days[d].append("可燃")
                n_ = (d.day - 1) // 7 + 1
                for c, s in spec.items():
                    if s and s == (n_, d.weekday()):
                        if c == "粗大" and d in hol:
                            x = d + dt.timedelta(days=1)          # 次の平日
                            while x.weekday() >= 5 or x in hol:
                                x += dt.timedelta(days=1)
                            days[x].append(c)
                            moved[x].append(c)
                        else:
                            days[d].append(c)
            # 年末年始（未定）：12/31〜1/3 はすべて休み
            for d in list(days):
                if off[0] <= d <= off[1]:
                    del days[d]
                    moved.pop(d, None)
            rules = {"可燃": f"毎週{'・'.join(WD[w] for w in wk)}曜日（月曜日以外の祝日は休み）",
                     "カン金属": f"毎月{can}", "不燃ビン電池": f"毎月{funen}"}
            if not no_pet:
                rules["PET"] = f"毎月{pet}"
            if not no_paper:
                rules["古紙"] = f"毎月{koshi}"
            rules["粗大"] = f"毎月{koshi}（予約制。祝日のときは次の平日）"
            key = f"{region}：{name}ほか"
            sig_key[sig] = key
            schedules[key] = {"rules": rules,
                              "days": {d.isoformat(): sorted(cs, key=ORDER.index) for d, cs in sorted(days.items()) if cs},
                              "moved": {d.isoformat(): sorted(cs, key=ORDER.index) for d, cs in sorted(moved.items())}}
        n = f"{name}（{region}）" if names[name] > 1 else name
        desc = [f"{region}地区"]
        if no_pet:
            desc.append("ペットボトルの定期収集なし")
        if no_paper:
            desc.append("古紙の定期収集なし")
        areas.append({"r": f"{region}地区", "n": n, "s": sig_key[sig],
                      "y": kana.yomi(re.sub(r"（.*?）", "", n)) or "", "d": "・".join(desc)})
    if len(held) != 10 or len(skipped) != 4:
        print(f"  ！ 平郡 {len(held)}（前は10）・市の収集なし {len(skipped)}（前は4）：数が変わった。README を直す")
    print(f"柳井市：地区（自治会）{len(areas)}・日程 {len(schedules)}・入れない：市の収集なし {'・'.join(skipped)}／平郡 {len(held)}")
    res = {"year": year, "schedules": schedules, "areas": areas,
           "yearEnd": {"off": [off[0].isoformat(), off[1].isoformat()], "tentative": not ye,
                       "note": "年末年始（12月31日〜1月3日）は休みまたは一部変更。市の広報・ホームページでお知らせします"}}
    return res


def download(year, dest, web, plan):
    dest = Path(dest)
    page_url = f"{SITE}/site/gomi-risaikuru/yanai-gomicalender-r{year - 2018}.html"
    try:
        raw = web.get(page_url)
    except Exception as e:  # noqa: BLE001
        plan.problem(f"{page_url} が開けません（{e}）。市の「ごみ・リサイクル」のページから新しい年度のカレンダーのページを探す")
        return
    page = web.text(raw)
    if f"令和{year - 2018}年度" not in nf(page):
        plan.problem(f"{page_url} が令和{year - 2018}年度のページではありません")
        return
    plan.add(page_url, dest / "カレンダーのページ.html", raw)
    found = [u for u, label in web.links(page, page_url) if u.endswith(".xlsx") and f"{year}年度" in nf(label)]
    if found:
        plan.add(found[0], dest / "ごみ収集カレンダー.xlsx")
    else:
        plan.problem(f"{page_url} に「{year}年度対応版」の Excel が見つかりません")
