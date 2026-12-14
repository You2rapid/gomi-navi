"""千葉県 柏市（沼南地域）（アプリのコード 12217s）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

柏市は柏地域と沼南地域で、ごみの分け方・区分・カレンダーがちがうので、アプリでは2つの市町村にした
（柏地域＝12217、沼南地域＝12217s。共通の部品は tools/munis/12_chiba/12217_kashiwa/kashiwa_common.py）。

沼南地域の収集日は「整理番号」（沼南地域 1〜6）ごとのカレンダーで決まる。
  ・住所 → 整理番号：市の「ごみ収集日チェック」が読む CSV（gomi.csv）の、対象地域が 2（沼南地域）の行（32行）。
    行がそのままアプリの地区（「藤ケ谷（1900番地台）」「藤ケ谷（その他）」など）。
  ・カレンダー（r8sn1.pdf〜r8sn6.pdf。文字がなく、日付の後ろの印（図形）で区分が分かる）
    ピンクの丸 #f19ec2＝可燃ごみ、黄色の五角形 #fff100＝容器包装プラスチック類、黄色のびん（五角形と並ぶ）＝容器包装プラスチック類＋ペットボトル、
    水色の四角 #9fd8f7＝不燃ごみ、オレンジの炎 #f7ab00＝危険・有害物、緑のひし形 #89c997＝資源品。
  ・見くらべ：整理番号ごとに、CSV の曜日から作った1年分と、カレンダーの印を1日ずつくらべる。
    合わなくてよいのは、祝日・8月15日（カレンダーで印のない日）と、12/29〜1月の終わり（年末年始の休みと、1月の第n曜日がずれる日）、
    印のない日と同じ月の代わりの日（曜日の札に足してある日。8/15 のペットボトル → 8/22 など）だけ。
    沼南地域のカレンダーは、祝日のうち 5/4〜5/6・9/22・9/23・11/3・11/23・2/11・2/23・3/22 などに印がない（収集なし）。印のある祝日は収集する。
    カレンダーで曜日の日でない日に出す日は「振替」（moved）。
  ・6週目のある月（8月の 24｜31、1月の 24｜31）のマスは、沼南地域のカレンダーでは印がない（マスが小さいため）。
    この2日は CSV の曜日のとおりにした（README の「人がやること」で市に確かめる）。
"""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402


def _load_common():
    """柏地域・沼南地域の共通の部品（12217_kashiwa/kashiwa_common.py）を読む。
    このフォルダを sys.path に入れると、calendar.py・geo.py が Python の同じ名前のモジュールのかわりに読まれてしまうので、ファイルの場所で読む"""
    import importlib.util
    if "kashiwa_common" not in sys.modules:
        f = Path(__file__).resolve().parents[1] / "12217_kashiwa" / "kashiwa_common.py"
        spec = importlib.util.spec_from_file_location("kashiwa_common", f)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["kashiwa_common"] = mod
        spec.loader.exec_module(mod)
    return sys.modules["kashiwa_common"]


K = _load_common()

SITE = "https://www.city.kashiwa.lg.jp"
INDEX = SITE + "/kankyoservice/garbage_environment/shonanarea/calender.html"
CSV_URL = SITE + "/documents/7916/gomi.csv"
NEED = ["gomi.csv", "ごみ出しカレンダー（沼南地域）.html"]
ORDER = ["可燃ごみ", "容器包装プラスチック類", "ペットボトル", "不燃ごみ", "危険・有害物", "資源品"]
MARK = {("#f19ec2", 22, 19): "可燃ごみ", ("#fff100", 25, 21): "容器包装プラスチック類", ("#fff100", 15, 21): "ペットボトル",
        ("#9fd8f7", 22, 20): "不燃ごみ", ("#89c997", 26, 23): "資源品", ("#f7ab00", 25, 20): "危険・有害物"}
X0, CW, Y0, CH = [27.3, 294.5, 564.3], 35.7, [254.3, 421.3, 760.3, 927.3], 24.5
COLS = ["可燃ごみ", "不燃ごみ", "資源品", "容器包装プラスチック類", "ペットボトル", "危険・有害物"]   # gomi.csv の曜日の列の順


def classify(h, w, ht):
    for (c, a, b), v in MARK.items():
        if c == h and abs(w - a) < 2.5 and abs(ht - b) < 2.5:
            return v
    return None


def download(year, dest, web, plan):
    import re
    page = web.text(web.get(INDEX))
    reiwa = year - 2018
    if f"令和{reiwa}年度" not in page:
        plan.problem(f"{INDEX} がまだ令和{reiwa}年度になっていないかもしれません")
    plan.add(INDEX, dest / "ごみ出しカレンダー（沼南地域）.html", page.encode("utf-8"))
    plan.add(CSV_URL, dest / "gomi.csv")
    for u, label in web.links(page, INDEX):
        if re.search(r"/r\d+sn\d+\.pdf$", u):
            plan.add(u, dest / f"r8sn{re.search(r'sn(\d+)', u)[1]}.pdf")


def six_week_days(year):
    """6週目のある月の、5行目のマスに2日入る日（沼南地域のカレンダーでは印がない）"""
    out = set()
    for mon in range(1, 13):
        y = year + 1 if mon <= 3 else year
        first = dt.date(y, mon, 1)
        last = (dt.date(y + mon // 12, mon % 12 + 1, 1) - dt.timedelta(days=1)).day
        off = (first.weekday() + 1) % 7
        for day in range(29, last + 1):
            if (day - 1 + off) // 7 == 5:
                out |= {dt.date(y, mon, day).isoformat(), dt.date(y, mon, day - 7).isoformat()}
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    rows = [r for r in K.read_gomi_csv(folder) if r["area"] == "沼南地域"]
    hol = K.holidays(year)
    six = six_week_days(year)
    cands = {}
    for r in rows:
        if r["region"] != "沼南地域":
            raise ValueError(f"gomi.csv：{r['town']} {r['sub']} は沼南地域なのに整理番号が「{r['region']}{r['no']}」")
        cands.setdefault(r["no"], {}).setdefault(tuple(r["cols"]), []).append(f"gomi.csv「{r['town']} {r['sub']}」")
    end = (f"{year}-12-29", f"{year + 1}-01-31")
    rest = hol | {f"{year}-08-15"}

    def allow(k, got, want):
        """祝日・8/15・年末年始と1月はちがってよい。印のない日の代わりの日（同じ月で、曜日の札に足してある日）もよい"""
        if k in rest or end[0] <= k <= end[1]:
            return True
        return set(want) < set(got) and any(h[:7] == k[:7] for h in rest)
    schedules, offs, filled = {}, {}, set()
    for no in sorted(cands, key=int):
        pdf = folder / f"r8sn{no}.pdf"
        if not pdf.exists():
            raise ValueError(f"整理番号 {no} のカレンダー（{pdf.name}）がありません")
        cal = K.read_marks(pdf, year, classify, X0, CW, Y0, CH)
        for v in cal.values():                       # びんの印は「容器包装プラスチック類＋ペットボトル」
            if "ペットボトル" in v and "容器包装プラスチック類" not in v:
                v.append("容器包装プラスチック類")
        cs = []
        for key, srcs in cands[no].items():
            cs.append(("・".join(srcs[:2]) + (f" ほか{len(srcs) - 2}" if len(srcs) > 2 else ""),
                       {c: K.parse_rule(v) for c, v in zip(COLS, key)}))
        if len(cs) != 1:
            raise ValueError(f"整理番号 {no}：gomi.csv の曜日が行によってちがいます：{list(cands[no])}")
        for k in six:                                 # 6週目のマス：印がないので曜日のとおり
            if k not in cal:
                want = [c for c in ORDER if K.on(cs[0][1].get(c), dt.date.fromisoformat(k))]
                if want:
                    cal[k] = want
                    filled.add(k)
        sched, diffs, bad = K.build_schedule(f"沼南地域 整理番号 {no}", cal, cs, year, ORDER, allow)
        schedules[no] = sched
        for k, got, want in diffs:
            if [c for c in want if c not in got]:
                offs.setdefault(k, set()).add(no)
    zy = K.zip_yomi()
    areas = []
    for r in rows:
        name = r["town"].replace("~", "～") + ("" if r["sub"] in ("全て", "") else f"（{r['sub'].replace('~', '～')}）")
        base = K.town_base(r["town"])
        areas.append({"n": name, "s": r["no"], "y": zy.get(base) or kana.yomi(base)})
    ye = sorted(k for k in offs if k >= end[0] and k <= f"{year + 1}-01-03")
    print(f"柏市（沼南地域）：地区 {len(areas)}・カレンダー {len(schedules)}（祝日・年末年始・1月のほか一致）。"
          f"印のない日 {sorted(offs)}。6週目のマスを曜日で埋めた日 {sorted(filled)}")
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [ye[0], ye[-1]] if ye else [f"{year}-12-30", f"{year + 1}-01-02"], "tentative": False}}


if __name__ == "__main__":
    import json
    sys.stdout.reconfigure(encoding="utf-8")
    d = make_calendar(sys.argv[1], int(sys.argv[2]))
    print(json.dumps({k: v for k, v in d.items() if k != "schedules"}, ensure_ascii=False)[:600])
    print(json.dumps(d["schedules"]["1"]["moved"], ensure_ascii=False))
