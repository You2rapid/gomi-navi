"""千葉県 柏市（柏地域）（アプリのコード 12217）：収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

柏市は柏地域と沼南地域で、ごみの分け方・区分・カレンダーがちがうので、アプリでは2つの市町村にした
（柏地域＝12217、沼南地域＝12217s。tools/munis/12_chiba/12217s_kashiwa-shonan/）。

柏地域の収集日は「整理番号」（1〜29。20 はない）ごとのカレンダーで決まる。
  ・住所 → 整理番号：市の「ごみ収集日チェック」が読む CSV（gomi.csv。大字丁町名・地区（番地）・曜日・整理番号）。
    対象地域が 1（柏地域）で整理番号のある行がアプリの地区（「青葉台1丁目（22〜25番）」）。
    整理番号が空の行（「柏 全て」「豊四季 全て」など）は、町会・自治会で整理番号が決まるところなので、地区にしない。
  ・町会・自治会 → 整理番号：「ごみ出しカレンダー（柏地域 町会・自治会別）」のページ（あ行〜わ行。calender2.html〜calender11.html）の表。
    町会・自治会の名前の行もアプリの地区にする（可燃の A＝月・木、B＝火・金。容器包装プラスチック類は毎週水曜日）。
  ・カレンダー（ks1_1.pdf・ks2.pdf〜ks29.pdf。文字がなく、マスの色の四角（図形）で区分が分かる。2区分の日はマスが左右半分ずつ）
    ピンク #f4b4d0＝可燃ごみ（K）、黄 #fccf42＝容器包装プラスチック類（P）、水色 #9fd8f7＝不燃ごみ（F）、緑 #a4cd53＝資源品・有害ごみ（S）。
    6週目のある月（8月・1月）は、5行目のマスを上下に分けて2日入っている（マスいっぱいの四角は2日とも）。
  ・見くらべ：整理番号ごとに、CSV と町会の表の曜日から作った1年分と、カレンダーの四角を1日ずつくらべる。
    合わなくてよいのは年末年始（12/29〜1/3）だけ。祝日も収集（市のページ）。カレンダーで曜日の日でない日に出す日は「振替」（moved）。
    曜日の書き方が2とおりある整理番号は、カレンダーと合うほうを「決まり」にして、合わないほうは README に書く。
"""
import re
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
INDEX = SITE + "/kankyoservice/garbage_environment/kashiwaarea/calender.html"
CSV_URL = SITE + "/documents/7916/gomi.csv"
NEED = ["gomi.csv", "ごみ出しカレンダー（柏地域）.html"]
ORDER = ["可燃ごみ", "容器包装プラスチック類", "不燃ごみ", "資源品"]
MARK = {"#f4b4d0": "可燃ごみ", "#fccf42": "容器包装プラスチック類", "#9fd8f7": "不燃ごみ", "#a4cd53": "資源品"}
X0, CW, Y0, CH = [28.4, 296.3, 563.2], 35.3, [242.7, 412.3, 753.2, 922.1], 26.2
AB = {"A": "月曜日・木曜日", "B": "火曜日・金曜日"}


def classify(h, w, ht):
    """色が少しちがうカレンダーがある（資源品の緑が #9ec654・#9fc555 など）ので、いちばん近い色（差が 16 まで）にする"""
    if not (12 < w < 37 and 11 < ht < 28):
        return None
    rgb = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    best = min(MARK, key=lambda c: sum(abs(a - int(c[i:i + 2], 16)) for a, i in zip(rgb, (1, 3, 5))))
    return MARK[best] if sum(abs(a - int(best[i:i + 2], 16)) for a, i in zip(rgb, (1, 3, 5))) <= 16 else None


def pdf_name(no):
    return "ks1_1.pdf" if no == "1" else f"ks{no}.pdf"


def read_chokai(folder):
    """町会・自治会別の表（calender2.html〜calender11.html）→ [(町会名, 可燃, 不燃, 資源, 整理番号)]"""
    import html as H
    out = []
    for i in range(2, 12):
        t = (Path(folder) / f"calender{i}.html").read_text(encoding="utf-8")
        n = 0
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            cells = [K.nfkc(H.unescape(re.sub(r"<[^>]+>", "", c))) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(cells) < 5 or cells[-1] == "整理番号":
                continue
            name, ka, fu, si, no = cells[-5:]
            if not re.fullmatch(r"\d+", no) or ka not in AB:
                raise ValueError(f"calender{i}.html の行が読めません：{cells}")
            out.append((name.replace("(", "（").replace(")", "）"), ka, fu, si, no))
            n += 1
        if not n:
            raise ValueError(f"calender{i}.html に町会・自治会の表がありません")
    return out


def download(year, dest, web, plan):
    page = web.text(web.get(INDEX))
    reiwa = year - 2018
    if f"令和{reiwa}年度" not in page:
        plan.problem(f"{INDEX} がまだ令和{reiwa}年度になっていないかもしれません")
    plan.add(INDEX, dest / "ごみ出しカレンダー（柏地域）.html", page.encode("utf-8"))
    plan.add(CSV_URL, dest / "gomi.csv")
    for u, label in web.links(page, INDEX):
        if re.search(r"/ks\d+(_\d+)?\.pdf$", u):
            plan.add(u, dest / u.split("/")[-1])
        m = re.search(r"/(calender\d+)\.html$", u)
        if m:
            plan.add(u, dest / f"{m[1]}.html", web.text(web.get(u)).encode("utf-8"))


def make_calendar(folder, year):
    folder = Path(folder)
    rows = [r for r in K.read_gomi_csv(folder) if r["area"] == "柏地域"]
    chokai = read_chokai(folder)
    cands = {}
    for r in rows:
        if r["no"]:
            if r["region"] != "柏地域":
                raise ValueError(f"gomi.csv：{r['town']} {r['sub']} は柏地域なのに整理番号が {r['region']}")
            c = r["cols"]
            key = (c[0], c[1], c[2], c[3])
            cands.setdefault(r["no"], {}).setdefault(key, []).append(f"gomi.csv「{r['town']} {r['sub']}」")
    for name, ka, fu, si, no in chokai:
        key = (AB[ka], fu, si, "毎週水曜日")
        cands.setdefault(no, {}).setdefault(key, []).append(f"町会の表「{name}」")
    end = (f"{year}-12-29", f"{year + 1}-01-03")
    allow = lambda k, got, want: end[0] <= k <= end[1]
    schedules, bad_src, offs = {}, [], set()
    for no in sorted(cands, key=int):
        pdf = folder / pdf_name(no)
        if not pdf.exists():
            raise ValueError(f"整理番号 {no} のカレンダー（{pdf.name}）がありません")
        cal = K.read_marks(pdf, year, classify, X0, CW, Y0, CH)
        cs = []
        for key, srcs in cands[no].items():
            rules = {"可燃ごみ": K.parse_rule(key[0]), "不燃ごみ": K.parse_rule(key[1]), "資源品": K.parse_rule(key[2]),
                     "容器包装プラスチック類": K.parse_rule(key[3])}
            cs.append(("・".join(srcs[:2]) + (f" ほか{len(srcs) - 2}" if len(srcs) > 2 else ""), rules))
        sched, diffs, bad = K.build_schedule(f"柏地域 整理番号 {no}", cal, cs, year, ORDER, allow)
        schedules[no] = sched
        bad_src += [f"整理番号 {no}：{b}" for b in bad]
        offs |= {k for k, got, want in diffs if [c for c in want if c not in got]}
    zy = K.zip_yomi()
    areas, seen = [], set()
    for r in rows:
        if not r["no"]:
            continue
        name = r["town"] + ("" if r["sub"] in ("全て", "") else f"（{r['sub']}）")
        name = name.replace("(", "（").replace(")", "）").replace("~", "～")
        if name in seen:
            raise ValueError(f"gomi.csv に同じ地区が2つあります：{name}")
        seen.add(name)
        base = K.town_base(r["town"])
        areas.append({"n": name, "s": r["no"], "y": zy.get(base) or kana.yomi(base)})
    for name, ka, fu, si, no in chokai:
        if name in seen:
            raise ValueError(f"町会の表に同じ名前が2つあります：{name}")
        seen.add(name)
        y = kana.yomi(re.sub(r"(町会|自治会|管理組合).*$", "", name)) or kana.yomi(name)
        areas.append({"n": name, "s": no, "y": y, "d": "町会・自治会"})
    if bad_src:
        print("  カレンダーと曜日が合わない行（README に書く）：" + "／".join(bad_src))
    print(f"柏市（柏地域）：地区 {len(areas)}（gomi.csv {sum(1 for a in areas if 'd' not in a)}・町会 {len(chokai)}）"
          f"・カレンダー {len(schedules)}（年末年始のほか一致。休み {sorted(offs)}）")
    off = sorted(offs)
    return {"year": year, "schedules": schedules, "areas": areas,
            "yearEnd": {"off": [off[0], off[-1]] if off else [f"{year}-12-31", f"{year + 1}-01-03"], "tentative": False}}


if __name__ == "__main__":
    import json
    sys.stdout.reconfigure(encoding="utf-8")
    d = make_calendar(sys.argv[1], int(sys.argv[2]))
    print(json.dumps({k: v for k, v in d.items() if k != "schedules"}, ensure_ascii=False)[:600])
