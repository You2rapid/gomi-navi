"""千葉県 柏市：柏地域（12217）と沼南地域（12217s）で使う共通の部品。

柏市は、柏地域と沼南地域で、ごみの分け方・収集の区分・カレンダーがちがう（2つの市町村としてアプリに入れる）。
  ・住所 → 整理番号の表：市のごみのページの「ごみ収集日チェック」が読む CSV（gomi.csv）
      列：大字丁町名・地区（番地）・可燃・不燃・資源・容器包装プラ・ペットボトル・危険有害・整理番号（「柏地域 10番」）・対象地域（1＝柏地域、2＝沼南地域）
      整理番号が空の行（「柏 全て」など）は、町会・自治会で整理番号が決まるところ（柏地域だけ）。
  ・カレンダー PDF（整理番号ごと。1ページに12か月）は文字がなく、日付のマスの色の図形で、その日に出すごみが分かる。
"""
import csv
import datetime as dt
import io
import re
import unicodedata
from pathlib import Path

WD = "月火水木金土日"


def nfkc(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def read_gomi_csv(folder):
    b = (Path(folder) / "gomi.csv").read_bytes()
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = b.decode("cp932")
    rows = list(csv.reader(io.StringIO(t)))
    head = [nfkc(x) for x in rows[0]]
    if head[:2] != ["大字丁町名", "地区"] or head[8:10] != ["整理番号", "対象地域"]:
        raise ValueError(f"gomi.csv の見出しがちがいます：{rows[0]}")
    out = []
    for r in rows[1:]:
        r = [nfkc(x) for x in (r + [""] * 10)[:10]]
        if not r[0]:
            continue
        m = re.fullmatch(r"(柏地域|沼南地域) ?(\d+)番", r[8])
        out.append({"town": r[0], "sub": r[1], "cols": r[2:8], "no": m[2] if m else "", "region": m[1] if m else "",
                    "area": {"1": "柏地域", "2": "沼南地域"}.get(r[9], "")})
    return out


def parse_rule(s):
    """「月曜日・木曜日」「毎週水曜日」「1・3木曜」「第1・第3月曜」「第1土曜」「木曜日」 → ("w", [曜日]) / ("n", [第n], 曜日)"""
    s = nfkc(s).replace("第", "")
    if not s:
        return None
    m = re.fullmatch(r"([1-5](?:・[1-5])*) ?([月火水木金土日])曜(?:日)?", s)
    if m:
        return ("n", [int(x) for x in m[1].split("・")], WD.index(m[2]))
    s = s.replace("毎週", "")
    ds = re.findall(r"([月火水木金土日])曜日?", s)
    if ds and re.fullmatch(r"(?:[月火水木金土日]曜日?・?)+", s):
        return ("w", [WD.index(d) for d in ds])
    raise ValueError(f"曜日が読めません：{s}")


def on(rule, d):
    if rule is None:
        return False
    if rule[0] == "w":
        return d.weekday() in rule[1]
    return d.weekday() == rule[2] and (d.day - 1) // 7 + 1 in rule[1]


def rule_text(rule):
    if rule is None:
        return ""
    if rule[0] == "w":
        return "毎週" + "・".join(WD[i] for i in rule[1]) + "曜日"
    return "・".join(f"第{n}" for n in rule[1]) + WD[rule[2]] + "曜日"


def read_marks(path, year, classify, x0s, cw, y0s, ch):
    """カレンダー PDF の日付のマスの図形を読む → {日付: [区分…]}。classify(色, 幅, 高さ) → 区分（ちがう図形は None）
    月は4段×3列（4〜6月・7〜9月・10〜12月・1〜3月）。マスは日曜から土曜の7列、5行（6週目は5行目のマスを上下に分けて入る）。
    x0s：列ごとの日曜のマスの左、y0s：段ごとの1週目のマスの上、cw・ch：マスの幅・高さ"""
    import pymupdf
    page = pymupdf.open(path)[0]
    hx = lambda c: "#%02x%02x%02x" % tuple(int(v * 255 + .5) for v in c[:3])
    out = {}
    for x in page.get_drawings():
        if not x.get("fill"):
            continue
        h = hx(x["fill"])
        r = x["rect"]
        cat = classify(h, r.width, r.height)
        if not cat:
            continue
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        tri = len(x["items"]) > 1 and all(it[0] == "l" for it in x["items"])
        if tri:                                   # 斜めに分けたマスの三角形は、頂点の平均の位置で上下を決める
            pts = [it[1] for it in x["items"]]
            cx, cy = sum(pt.x for pt in pts) / len(pts), sum(pt.y for pt in pts) / len(pts)
        bc = min(range(3), key=lambda i: abs(cx - (x0s[i] + 3.5 * cw)))
        br = min(range(4), key=lambda i: abs(cy - (y0s[i] + 2.5 * ch)))
        col, row = int((cx - x0s[bc]) // cw), int((cy - y0s[br]) // ch)
        if not (0 <= col < 7 and 0 <= row < 5):
            continue
        mon = [[4, 5, 6], [7, 8, 9], [10, 11, 12], [1, 2, 3]][br][bc]
        y = year + 1 if mon <= 3 else year
        first = (dt.date(y, mon, 1).weekday() + 1) % 7          # 日曜＝0
        day = row * 7 + col - first + 1
        last = ((dt.date(y + mon // 12, mon % 12 + 1, 1)) - dt.timedelta(days=1)).day
        days = [day]
        if row == 4 and day + 7 <= last:      # 6週目のある列：マスを上下に分けて、下半分は6週目（マスいっぱいの図形は2日とも）
            if r.height > ch * .75 and not tri:
                days = [day, day + 7]
            elif (cx - x0s[bc] - col * cw) / cw + (cy - y0s[br] - 4 * ch) / ch > 1:   # 右下（斜めの線より下）は6週目
                days = [day + 7]
        if not 1 <= day <= last:
            raise ValueError(f"{Path(path).name}：{mon}月の外のマスに図形があります（{cat}、{round(cx)},{round(cy)}）")
        for dd in days:
            k = dt.date(y, mon, dd).isoformat()
            out.setdefault(k, [])
            if cat not in out[k]:
                out[k].append(cat)
    return out


def compare(name, cal, rules, year, order, holidays=()):
    """PDF の札（cal）と曜日の決まり（rules：区分 → rule）を1日ずつくらべる。ちがう日を返す"""
    d, end = dt.date(year, 4, 1), dt.date(year + 1, 3, 31)
    diffs = []
    while d <= end:
        k = d.isoformat()
        want = [c for c in order if on(rules.get(c), d)]
        got = [c for c in order if c in cal.get(k, [])]
        if got != want:
            diffs.append((k, got, want))
        d += dt.timedelta(days=1)
    return diffs


def loose(s):
    return re.sub(r"\s+", "", nfkc(s).replace("ヶ", "ケ").replace("(", "（").replace(")", "）"))


def zip_yomi():
    """郵便番号一覧の柏市の町名の読み {町名: よみ}"""
    import json
    p = Path(__file__).resolve().parents[5] / "元データ" / "全国" / "郵便番号" / "県別" / "12_chiba.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for recs in d["zips"].values():
        for r in recs:
            if r.get("c") == "12217" and r.get("t") and r.get("k"):
                t = re.sub(r"（.*", "", r["t"])
                k = re.sub(r"（.*", "", r["k"])
                out[loose(t)] = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in k)
    return out


def town_base(town):
    """「青葉台1丁目」「明原1～4丁目」→ 「青葉台」「明原」（読みを探す用）"""
    return re.sub(r"\d+(?:[～~〜]\d+)?丁目$", "", loose(town))


def holidays(year):
    """祝日の一覧（内閣府の CSV）→ {日付}"""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
    import munis as M
    t = M.holiday_csv(year).read_bytes().decode("cp932")
    out = set()
    for line in t.splitlines()[1:]:
        m = re.match(r"(\d+)/(\d+)/(\d+)", line)
        if m:
            out.add(dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat())
    return out


def build_schedule(name, cal, cands, year, order, allow):
    """PDF の札（cal）と、曜日の書き方の候補（cands：[(出どころ, {区分: rule})]）をくらべる。
    いちばん合う候補の曜日を「決まり」にして、日ごとの収集日は PDF のとおりにする。
    曜日とちがってよい日は allow(日付, 札, 曜日の札) が True の日だけ（祝日・年末年始など）。ちがう候補は bad に入れて返す"""
    best = None
    for src, rules in cands:
        diffs = compare(name, cal, rules, year, order)
        n_bad = [x for x in diffs if not allow(*x)]
        if best is None or len(n_bad) < len(best[2]):
            best = (src, rules, n_bad, diffs)
    src, rules, n_bad, diffs = best
    if n_bad:
        raise ValueError(f"{name}：カレンダーと曜日の表が合いません（{src}）：" + "、".join(f"{k} カレンダー{g}・曜日{w}" for k, g, w in n_bad[:12]))
    bad = []
    for s, r in cands:
        if r != rules and [x for x in compare(name, cal, r, year, order) if not allow(*x)]:
            bad.append(s)
    moved = {}
    for k, got, want in diffs:
        extra = [c for c in got if c not in want]
        if extra:
            moved[k] = extra
    return {"rules": {c: rule_text(rules.get(c)) for c in order if rules.get(c)},
            "days": {k: [c for c in order if c in v] for k, v in sorted(cal.items()) if v}, "moved": moved}, diffs, bad


def read_items(path, region, catmap):
    """市の「ごみ分別便利ガイド」の CSV（区分ごとのページの読み込み用。page_title＝品名、sorting_type＝「ページ|区分」、important_point＝注意）
    → [[品名, 区分, 読み, 注意]]。公開中の行だけ。catmap(市の区分) → (アプリの区分, 注意の頭)"""
    import sys as _s
    _s.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
    import kana
    rows = list(csv.DictReader(io.StringIO(Path(path).read_bytes().decode("utf-8-sig"))))
    if not rows or rows[0].get("page_title") != "ページタイトル":
        raise ValueError(f"{Path(path).name} の見出しがちがいます")
    out, unknown = [], set()
    for r in rows[1:]:
        if r["status"] != "公開中" or r["specify_the_area"] != region:
            continue
        name = nfkc(r["page_title"]).replace("(", "（").replace(")", "）")
        kind = nfkc(r["sorting_type"].split("|")[1]) if "|" in r["sorting_type"] else ""
        m = catmap(kind)
        if not m:
            unknown.add(kind)
            continue
        cat, head = m
        note = re.sub(r"\s*/\s*", "。", nfkc(r["important_point"])).strip("。 ")
        note = "。".join(x for x in (head, note) if x).replace("(", "（").replace(")", "）")
        y = kana.yomi(re.split(r"[（\-－]", name)[0]) or kana.yomi(name)
        out.append([name, cat, y] + ([note] if note else []))
    if unknown:
        raise ValueError(f"{Path(path).name}：アプリの区分にできない市の区分：{sorted(unknown)}")
    return out


def write_items(m, out, title, src_note):
    import json
    from collections import Counter
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 {m.name}（{m.code}）の品目検索のデータ（{len(out)}件）\n"
        f"// {src_note}\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        f'gomiData("{m.code}", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
