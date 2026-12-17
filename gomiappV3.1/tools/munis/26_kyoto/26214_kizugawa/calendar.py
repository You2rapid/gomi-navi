"""京都府 木津川市（26214）：「ごみ収集カレンダー」（木津・加茂・山城の3地域、PDF。画像だけ）から収集日を作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

木津川市のカレンダーは地域（木津・加茂・山城）ごとに A2判2ページの画像で、
  ・可燃ごみ（週2回）は「月・木」「火・金」「水・土」の3つの区域。どの区域かは2ページ目の色分けの地図（おおむねの区域）でしか分からない（加茂・山城は地名の一覧もある）
  ・ビニール・プラスチック容器包装（週1回）・燃やさないごみ・ペットボトル（月2回）・粗大ごみ（年4回）は、A〜K などの地区（粗大ごみは A①・A② のようにさらに細かい）。
    これも地図（おおむねの区域）で、木津地域は一部の地区だけ地名が書いてある
  ・山城地域だけ、古紙類（行政回収、月1回。ア・イ地区）がある
町と地区の対応は地図だけなので作らない（人が決めた。2026-12-17）。使う人が「可燃ごみの区域」（アプリの地域 region）と「プラ・燃やさないごみなどの地区」（アプリの地区）を
えらぶ形にする。木津・加茂は、どの可燃ごみの区域にも、その地域の地区（粗大ごみの細かい地区）をすべて並べる（組み合わせを推しはからない）。
山城は、カレンダーの表に地名で書いてあるので、地名どうしが合う組み合わせだけにする（下の UNITS）。

日付の表は画像なので、目で書き写した（tsuki2_*.tsv・sodai.tsv）。make_calendar は、書き写しの日付の曜日と「第1・3月」などの決まりが合うか確かめる
（カレンダーに ※ が付いた日は「1月のみ収集日が異なります」なので、曜日だけ確かめる）。
可燃ごみとプラは毎週の曜日から作り、年末年始の休みは YEAR_END（カレンダーの「年末・年始」の表と、プラの表の「12月29日は休みます」など）。
年末年始を除き、祝日も収集する（カレンダーのとおり）。

フォルダ（元データ/26_京都府/26214_木津川市/<年度>年度/）に置くもの:
  ごみ収集カレンダー.html、カレンダー_木津地域.pdf、カレンダー_加茂地域.pdf、カレンダー_山城地域.pdf
"""
import datetime as dt
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import kana  # noqa: E402
PAGE = "https://www.city.kizugawa.lg.jp/0000000988.html"     # 「ごみ収集カレンダー」のページ
AREAS3 = ["木津", "加茂", "山城"]
NEED = ["ごみ収集カレンダー.html"] + [f"カレンダー_{a}地域.pdf" for a in AREAS3]
WD = "月火水木金土日"
KANEN = ["月・木", "火・金", "水・土"]
NOTE = "地図はおおむねの区域です。くわしくは市（環境課 0774-75-1215）に確かめてください"

# 年末年始に収集しない日（カレンダーの「年末・年始 可燃ごみ」の表と、プラの表の「12月29日は休みます」など）。年度ごとに足す
YEAR_END = {
    2026: {"可燃": ["2026-12-31", "2027-01-01", "2027-01-02"],
           "プラ": ["2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01"]},
}

# 地区（粗大ごみの細かい地区）ごとの決まり：地域, 粗大ごみの地区, アプリの地区の名前, プラの曜日, 燃やさないごみの列, ペットボトルの列, 古紙の列, 可燃ごみの区域, 地名
# 列は書き写し（tsv）の列の名前。地名はカレンダーに書いてあるとおり（書いていない地区は空）
UNITS = [
    ("木津", "A①", "A①地区", "木", "A①", "A①", None, KANEN, "城山台一、二、四、七、八丁目"),
    ("木津", "A②", "A②地区", "水", "A②", "A②", None, KANEN, "城山台五、六、十一丁目"),
    ("木津", "A③", "A③地区", "木", "A③④", "A③④", None, KANEN, "鹿背山、A地区の木津、A地区の木津駅前、城山台三丁目"),
    ("木津", "A④", "A④地区", "木", "A③④", "A③④", None, KANEN, "城山台九、十、十三丁目"),
    ("木津", "B①", "B①地区", "月", "B", "B", None, KANEN, "州見台三〜五丁目"),
    ("木津", "B②", "B②地区", "月", "B", "B", None, KANEN, "梅美台一〜四丁目"),
    ("木津", "B③", "B③地区", "月", "B", "B", None, KANEN, "梅谷、梅美台五〜八丁目"),
    ("木津", "C①", "C①地区", "木", "C", "C", None, KANEN, "井関川から東"),
    ("木津", "C②", "C②地区", "木", "C", "C", None, KANEN, "井関川から西"),
    ("木津", "D", "D地区", "水", "D", "D", None, KANEN, ""),
    ("木津", "E", "E地区", "水", "E", "E", None, KANEN, ""),
    ("木津", "F①", "F①地区", "月", "F", "F", None, KANEN, "国道163号から東または北"),
    ("木津", "F②", "F②地区", "月", "F", "F", None, KANEN, "国道163号から西または南"),
    ("木津", "G", "G地区", "金", "G", "G", None, KANEN, ""),
    ("木津", "H", "H地区", "火", "H", "H", None, KANEN, ""),
    ("木津", "I", "I地区", "火", "I", "I", None, KANEN, ""),
    ("木津", "J①", "J①地区", "金", "J", "J", None, KANEN, "木津川台一〜四丁目"),
    ("木津", "J②", "J②地区", "金", "J", "J", None, KANEN, "木津川台五〜九丁目"),
    ("木津", "K①", "K①地区", "火", "K", "K", None, KANEN, "K地区の市坂、K地区の木津、州見台一、二丁目"),
    ("木津", "K②", "K②地区", "火", "K", "K", None, KANEN, "州見台六〜八丁目"),
    ("加茂", "A①", "A①地区", "金", "A", "A", None, KANEN, "南加茂台4・6・8・9丁目"),
    ("加茂", "A②", "A②地区", "金", "A", "A", None, KANEN, "南加茂台12・13・14・15丁目"),
    ("加茂", "B①", "B①地区", "水", "B", "B", None, KANEN, "南加茂台1・2・3・5丁目"),
    ("加茂", "B②", "B②地区", "水", "B", "B", None, KANEN, "南加茂台7・10・11丁目"),
    ("加茂", "C", "C地区", "月", "C", "C", None, KANEN, "井平尾、岡崎、河原、西、東、登大路、仏生寺、口畑"),
    ("加茂", "D", "D地区", "月", "D", "D", None, KANEN, "里、二本松、観音寺、大野、法花寺野、南加茂台1丁目の一部"),
    ("加茂", "E", "E地区", "火", "E", "E", None, KANEN, "新町（駅西1含む）、南町、西町、中町、東町（駅西2含む）、中森、兎並、山ノ上、北"),
    ("加茂", "F", "F地区", "火", "F", "F", None, KANEN, "兎並西（駅東4含む）、駅東1・2・3、小谷上、小谷下、銭司、山田、奥畑"),
    ("加茂", "G", "G地区", "水", "G", "G", None, KANEN, "高田、当尾地区全域"),
    # 山城：可燃ごみ（火・金＝綺田・平尾（鳴子川から北）、水・土＝平尾（鳴子川から南）・北河原・椿井・神童子、月・木＝上狛）、
    # プラ・燃やさないごみ・ペットボトル（A＝平尾（鳴子川から南）・北河原・椿井・上狛、B＝綺田・平尾（鳴子川から北）・神童子）、
    # 古紙（ア＝綺田・平尾（鳴子川から北）、イ＝平尾（鳴子川から南）・北河原・椿井・神童子・上狛）、粗大ごみ（①〜⑥）の地名が合うものだけ
    ("山城", "①", "上狛（国道24号から西または国道163号から南）", "木", "A", "A", "イ", ["月・木"], "粗大ごみ①"),
    ("山城", "②", "上狛（国道24号から東かつ国道163号から北）", "木", "A", "A", "イ", ["月・木"], "粗大ごみ②"),
    ("山城", "③", "椿井・北河原・南平尾（鳴子川から南）", "木", "A", "A", "イ", ["水・土"], "粗大ごみ③"),
    ("山城", "④", "南平尾（鳴子川から北）", "月", "B", "B", "ア", ["火・金"], "粗大ごみ④"),
    ("山城", "④", "神童子", "月", "B", "B", "イ", ["水・土"], "粗大ごみ④"),
    ("山城", "⑤", "北平尾・綺田（不動川から南）", "月", "B", "B", "ア", ["火・金"], "粗大ごみ⑤"),
    ("山城", "⑥", "綺田（不動川から北）", "月", "B", "B", "ア", ["火・金"], "粗大ごみ⑥"),
]
# 地域ごとの書き写しのファイル：燃やさないごみ, ペットボトル, 古紙
TABLES = {"木津": ("tsuki2_kizu.tsv", "tsuki2_kizu.tsv", None),
          "加茂": ("tsuki2_kamo_funen.tsv", "tsuki2_kamo_pet.tsv", None),
          "山城": ("tsuki2_yamashiro.tsv", "tsuki2_yamashiro.tsv", "tsuki2_yamashiro.tsv")}
# 加茂地域の可燃ごみの区域の地名（2ページ目の地図の表。「上記の地名は地区の名称であり住所表記と異なる場合があります」）
KAMO_KANEN = {
    "月・木": "観音寺、大野、法花寺野、北新町の一部、中新町の一部、南町、西町、中町、東町（駅西2含む）、中森、岡崎の一部、河原、南加茂台1・8・9・12・14丁目、プレステ加茂タワー",
    "火・金": "二本松、高田、北新町の一部、中新町の一部、南新町（駅西1及び駅東1の一部含む）、兎並、兎並西（駅東4含む）、山ノ上、北、小谷上、小谷下、山田、当尾地区全域、南加茂台3・4・5・6・10・15丁目",
    "水・土": "里、銭司、井平尾、岡崎の一部、西、東、登大路、仏生寺、口畑、奥畑、駅東1・2・3（プレステ加茂タワーを除く）、南加茂台1丁目の一部・2・7・11・13丁目",
}


def region_name(chiiki, kanen):
    return f"{chiiki} 可燃 {kanen}"


def read_tsv(name):
    rows = [ln.split("\t") for ln in (HERE / name).read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    head, rule = rows[0], rows[1]
    if head[0] != "月" or rule[0] != "曜日" or len(rows) != 14:
        raise ValueError(f"{name}：表の形がちがいます")
    return {c: (rule[i], {int(r[0]): r[i] for r in rows[2:]}) for i, c in enumerate(head) if i}


def nth_rule(rule):
    """「第1・3月」→ ({1, 3}, 0)"""
    m = re.fullmatch(r"第([\d・]+)(.)", rule)
    if not m or m[2] not in WD:
        raise ValueError(f"決まりが読めません：{rule}")
    return {int(x) for x in m[1].split("・")}, WD.index(m[2])


def table_days(name, col, year):
    rule, months = read_tsv(name)[col]
    nths, wd = nth_rule(rule)
    out = []
    for mo in [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]:
        yr = year if mo >= 4 else year + 1
        for x in months[mo].split("・"):
            star = x.startswith("※")
            d = dt.date(yr, mo, int(x.lstrip("※")))
            if d.weekday() != wd:
                raise ValueError(f"{name} の {col}：{d} が {rule} の曜日ではありません")
            if not star and (d.day - 1) // 7 + 1 not in nths:
                raise ValueError(f"{name} の {col}：{d} が {rule} ではありません（カレンダーで ※ の日なら ※ を付ける）")
            out.append(d)
    if [d for d in out if not any(d.day == int(x.lstrip("※")) for x in months[d.month].split("・"))]:
        raise ValueError(f"{name} の {col}：日付がおかしい")
    return out, rule


def sodai_days(year):
    out = {}
    for ln in (HERE / "sodai.tsv").read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        a, k, *ds = ln.split("\t")
        days = []
        for x in ds:
            m = re.fullmatch(r"(\d+)/(\d+)(.)", x)
            mo, da = int(m[1]), int(m[2])
            d = dt.date(year if mo >= 4 else year + 1, mo, da)
            if WD[d.weekday()] != m[3]:
                raise ValueError(f"sodai.tsv：{a}{k} の {x} の曜日がちがいます")
            days.append(d)
        out[(a, k)] = days
    return out


def weekly(year, wds, skip):
    d, end, out = dt.date(year, 4, 1), dt.date(year + 1, 3, 31), []
    while d <= end:
        if d.weekday() in wds and d.isoformat() not in skip:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


# ---------- ダウンロード ----------
def download(year, dest, web, plan):
    dest = Path(dest)
    reiwa = year - 2018
    raw = web.get(PAGE)
    plan.add(PAGE, dest / "ごみ収集カレンダー.html", raw)
    s = web.text(raw)
    if f"令和{reiwa}年度" not in s:
        plan.problem(f"「ごみ収集カレンダー」のページに令和{reiwa}年度のカレンダーがまだありません（{PAGE}）")
        return
    for a in AREAS3:
        u = next((u for u, l in web.links(s, PAGE) if u.lower().endswith(".pdf") and a in l), None)
        if u:
            plan.add(u, dest / f"カレンダー_{a}地域.pdf")
        else:
            plan.problem(f"{a}地域のカレンダー（PDF）が見つかりません（{PAGE}）")


# ---------- 収集日を作る ----------
def make_calendar(folder, year):
    folder = Path(folder)
    for n in NEED:
        if not (folder / n).exists():
            raise FileNotFoundError(folder / n)
    if year not in YEAR_END:
        raise ValueError(f"{year}年度の年末年始の休み（YEAR_END）がありません。カレンダーの「年末・年始」の表を見て calendar.py に足す")
    off = YEAR_END[year]
    sodai = sodai_days(year)
    schedules, areas = {}, []
    for a, k, n, pla, fu, pe, ko, kanens, place in UNITS:
        f_tsv, p_tsv, k_tsv = TABLES[a]
        fdays, frule = table_days(f_tsv, fu, year)
        pdays, prule = table_days(p_tsv, pe, year)
        base = {"プラ": weekly(year, {WD.index(pla)}, off["プラ"]), "不燃": fdays, "ペット": pdays, "粗大": sodai[(a, k)]}
        rules = {"プラ": f"毎週{pla}曜日", "不燃": frule.replace("・", "・第") + "曜日", "ペット": prule.replace("・", "・第") + "曜日", "粗大": "年4回"}
        if ko:
            base["古紙"], krule = table_days(k_tsv, ko, year)
            rules["古紙"] = krule + "曜日"
        for kn in kanens:
            wds = {WD.index(x) for x in kn.split("・")}
            cats = {"可燃": weekly(year, wds, off["可燃"]), **base}
            days = {}
            for c, ds in cats.items():
                for d in ds:
                    days.setdefault(d.isoformat(), []).append(c)
            sid = f"{a}{n}・{kn}"
            if sid in schedules:
                raise ValueError(f"同じ日程が2つ：{sid}")
            schedules[sid] = {"rules": {"可燃": f"毎週{kn}曜日", **rules}, "days": dict(sorted(days.items())), "moved": {}}
            ds = [place] if place else []
            if a == "加茂":
                ds.append(f"可燃ごみ {kn}曜日の地名：{KAMO_KANEN[kn]}")
            ds.append(NOTE)
            areas.append({"n": n, "r": region_name(a, kn), "s": sid, "y": kana.yomi(re.sub(r"[（(].*?[)）]", "", n if a == "山城" else (place or n))), "d": "。".join(ds)})
    print(f"木津川市：可燃ごみの区域 {len({x['r'] for x in areas})}・地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}
