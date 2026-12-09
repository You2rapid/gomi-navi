"""神奈川県 海老名市（14215）：品目検索のデータ（items.js）を作る。

元：冊子「資源とごみの分別ガイド」（令和7年3月発行）の「資源とごみの分別ガイド（50音順）」（20〜30ページ。文字で読める PDF）
    https://www.city.ebina.kanagawa.jp/guide/kurashi/wakekata/1009153.html
    → 元データ/14_神奈川県/14215_海老名市/品目/分別ガイド.pdf
  海老名市には品目のオープンデータがない（県のカタログ・BODIK にない。市の「ごみサク」はデータの公開なし。2026-12-09）。

読み方：1ページに表が左右2つ。表の横の罫線で行を、罫線の左右のはしで列（品名・区分・出し方のポイント）を分ける（ページごとに位置がちがう）。
  品名の列の左の、50音の見出しの文字（「う」「え」）はのぞく。区分はアプリの区分に置きかえる（TO_CAT）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14215_ebina/make_items.py （--rows で読んだ行を見る）
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14215_海老名市" / "品目" / "分別ガイド.pdf"
PAGES = range(20, 31)   # 0 から数えたページ（冊子の20〜30ページ）
TO_CAT = {"燃やせる": "もえる", "燃やせない": "もえない", "金物類": "資源", "その他プラ": "資源", "小型家電": "資源", "蛍光管・電球": "資源",
          "乾電池": "資源", "缶": "資源", "びん": "資源", "缶類": "資源", "びん類": "資源", "ペットボトル": "ペット",
          "容プラ": "容器プラ", "食用油": "油", "使用済み食用油": "油", "布": "紙布", "ペーパー": "紙布", "本・雑誌類": "紙布", "新聞": "紙布",
          "段ボール": "紙布", "紙パック": "紙布", "粗大ごみ": "粗大", "排出禁止": "×", "剪定枝": "剪定枝", "落葉・雑草": "もえる", "紙おむつ": "もえる"}
HEAD = {"金物類": "家庭用金物類", "その他プラ": "その他プラスチック", "小型家電": "小型家電", "蛍光管・電球": "蛍光管・電球", "乾電池": "乾電池",
        "缶": "缶", "缶類": "缶", "びん": "びん", "びん類": "びん", "ペーパー": "ミックスペーパー", "本・雑誌類": "本・雑誌類", "新聞": "新聞",
        "段ボール": "段ボール", "紙パック": "紙パック", "布": "布"}


def segs(page):
    c = collections.Counter()
    for g in page.get_drawings():
        for it in g["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 40:
                c[(round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)), round(it[1].y, 1))] += 1
    return list(c)


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi in PAGES:
        page = doc[pi]
        ss = segs(page)
        ranges = collections.Counter((a, b) for a, b, y in ss)
        cols = []
        for a, b in sorted((a, b) for (a, b), n in ranges.items() if n > 3 and 45 < b - a < 110):
            if not any(abs(a - c) <= 1 and abs(b - d) <= 1 for c, d in cols):   # 1pt ずれた同じ罫線はひとつに
                cols.append((a, b))
        # 左右の表それぞれ（品名・区分・出し方のポイント）
        tables = []
        for a, b in cols:
            if 70 <= b - a <= 76:
                cat = next((c for c in cols if abs(c[0] - b) <= 1 and 48 <= c[1] - c[0] <= 54), None)
                note = next((c for c in cols if cat and abs(c[0] - cat[1]) <= 1 and c[1] - c[0] > 90), None)
                if cat and note:
                    tables.append(((a, b), cat, note))
        if len(tables) != 2:
            raise SystemExit(f"{pi + 1}ページ：表が2つ見つかりません（{cols}）")
        head_y = min(w[3] for w in page.get_text("words") if w[4] == "出し方のポイント")
        chars = []   # 1文字ずつ（品名と区分の文字が1つの「単語」につながっていることがあるため）
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for ch in sp["chars"]:
                        x0, y0, x1, y1 = ch["bbox"]
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, ch["c"], round(y0)))
        for name, cat, note in tables:
            ys = sorted({y for a, b, y in ss if b >= name[1] - 1 and a <= name[0] + 2 and y > head_y})
            for y0, y1 in zip(ys, ys[1:]):
                cell = {}
                for key, (a, b) in (("n", name), ("c", cat), ("d", note)):
                    cs = [c for c in chars if a <= c[0] < b and y0 < c[1] < y1]
                    lines_ = collections.defaultdict(list)
                    for c in cs:
                        k = next((k for k in lines_ if abs(k - c[1]) < 4), c[1])
                        lines_[k].append(c)
                    cell[key] = "".join("".join(c[2] for c in sorted(v)) for _, v in sorted(lines_.items()))
                if cell["n"] or cell["c"]:
                    cell["p"] = pi + 1
                    rows.append(cell)
    return rows


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for r in read_rows():
        name, cat, note = clean(r["n"]), clean(r["c"]), clean(r["d"])
        if not name:
            raise SystemExit(f"{r['p']}ページ：品名のない行（区分 {cat}）")
        if cat not in TO_CAT:
            raise SystemExit(f"{r['p']}ページ「{name}」：区分「{cat}」が TO_CAT にありません")
        app = TO_CAT[cat]
        if app == "剪定枝":
            app = "×"
            note = "剪定枝は予約制の戸別収集。" + note
        if cat == "落葉・雑草":
            note = "落ち葉・雑草。" + note + "（モデル地区（東柏ケ谷・柏ケ谷・望地と、杉久保・社家・中野・門沢橋・上河内・中河内・本郷）は、令和8年10月5日から落ち葉・雑草の日に集積所へ）"
        if cat == "紙おむつ":
            note = "紙おむつ（無料）。" + note
        if cat in HEAD:
            note = f"{HEAD[cat]}。" + note
        if note and note[-1] not in "。）」":
            note += "。"
        if (name, app) in seen:
            continue
        seen.add((name, app))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r["p"], r["n"], "|", r["c"], "|", r["d"])
        sys.exit()
    m = M.munis(["14215"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 海老名市（14215）の品目検索のデータ（{len(out)}件）\n"
        "// 海老名市の冊子「資源とごみの分別ガイド」の「資源とごみの分別ガイド（50音順）」（20〜30ページ）から。"
        "tools/munis/14_kanagawa/14215_ebina/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14215", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
