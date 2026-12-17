"""京都府 木津川市（26214）：品目検索のデータ（data/26_kyoto/26214_kizugawa/items.js）を作る。

木津川市には品目のオープンデータがない。市の「ごみの分別と出し方ガイドブック」の「ごみ分別区分早見表（50音順）」（PDF、22ページ。文字入り）を読む。
表は「品目｜区分（色の札。2つあるものもある）｜出し方」。区分の札は文字ではなく色のついた四角と図形なので、四角の色で区分を決める
（色と区分は表の横の凡例のとおり）。札の高さの行の、左の文字を品目、右の文字を出し方にする（右はしの凡例の文字は読まない）。
区分が2つ（「小型家電」と「不燃」など）のものは、1つ目をアプリの区分にして、注意の頭に「○○または○○。」と書く。

ガイドブックが新しくなったら、元データ/26_京都府/26214_木津川市/分別の冊子/ に置き直し、下の BOOKLET_PDF を直して動かす。

使い方（gomi フォルダで）: python gomiappV3.1/tools/munis/26_kyoto/26214_kizugawa/make_items.py
"""
import collections
import json
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

# 元にした冊子（状況一覧で見る）：元データ/26_京都府/26214_木津川市/ からの場所・名前・発行した月
BOOKLET_PDF = "分別の冊子/ごみ分別早見表.pdf"
BOOKLET_TITLE = "ごみの分別と出し方ガイドブック（ごみ分別区分早見表）"
BOOKLET_DATE = "2021-05"
X_CAT0, X_CAT1, X_NOTE, X_END = 225, 270, 264, 545     # 札の四角のある横の位置・出し方の始まり・出し方の終わり（右の凡例より左）

# 札の四角の色 → (早見表の区分の名前, アプリの区分)。表の横の凡例の色
COLOR = {
    "#facd89": ("可燃ごみ", "可燃"), "#b0dcd5": ("容器包装", "プラ"), "#addef8": ("燃やさないごみ", "不燃"),
    "#b9dcad": ("ペットボトル", "ペット"), "#d1bada": ("蛍光灯", "蛍光灯"), "#bbc4e1": ("粗大ごみ", "粗大"),
    "#d7be9d": ("古紙回収", "古紙"), "#f3a694": ("使用済電池", "電池"), "#a0ca95": ("使用済小型家電", "小型家電"),
    "#e60012": ("収集不可", "×"),
}


def hexcol(fill):
    return "#%02x%02x%02x" % tuple(round(x * 255) for x in fill[:3])


def read_booklet(path):
    rows, problems = [], []
    for pn, page in enumerate(pymupdf.open(path), 1):
        boxes = []
        for g in page.get_drawings():
            r = g["rect"]
            if g.get("fill") and 9 < r.height < 16 and 26 < r.width < 30 and X_CAT0 < r.x0 < X_CAT1:
                col = hexcol(g["fill"])
                if col not in COLOR:
                    problems.append(f"{pn}ページ：知らない札の色 {col}")
                    continue
                boxes.append(((r.y0 + r.y1) / 2, r.x0, COLOR[col]))
        lines = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                lines.append((ln["bbox"], "".join(s["text"] for s in ln["spans"])))
        # 札を行ごとにまとめる（同じ行の札は高さが1ほどずれることがある）
        groups = []
        for y, x, c in sorted(boxes):
            if groups and abs(groups[-1][0] - y) < 3:
                groups[-1][1].append((x, c))
            else:
                groups.append([y, [(x, c)]])
        for y, labs in groups:
            cats = [c for _, c in sorted(labs)]
            name = "".join(t for bb, t in lines if 35 < bb[0] < X_CAT0 and abs((bb[1] + bb[3]) / 2 - y) < 6).strip()
            note = " ".join(t.strip() for bb, t in lines if X_NOTE <= bb[0] < X_END and abs((bb[1] + bb[3]) / 2 - y) < 6).strip()
            if not name:
                problems.append(f"{pn}ページ：品目の読めない行（{cats}）")
                continue
            rows.append((name.replace("　", " ").strip(), cats, note.replace("　", " ")))
    return rows, problems


def build(src_dir):
    rows, problems = read_booklet(src_dir / BOOKLET_PDF)
    out, seen = [], set()
    for n, cats, d in rows:
        if n in seen:
            continue
        seen.add(n)
        notes = []
        if len(cats) > 1:
            notes.append("または".join(c[0] for c in cats) + "。")
        if d:
            notes.append(d)
        x = {"n": n, "c": cats[0][1], "y": kana.yomi(n)}
        if notes:
            x["d"] = "".join(notes)
        out.append(x)
    return out, problems


if __name__ == "__main__":
    m = M.munis(["26214"])[0]
    items, problems = build(m.src_dir)
    for p in problems:
        print("  ？", p)
    print(" ", dict(collections.Counter(x["c"] for x in items)))
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 京都府 木津川市（26214）の品目検索のデータ（{len(items)}件）\n"
        f"// 木津川市「{BOOKLET_TITLE}」の表。tools/munis/26_kyoto/26214_kizugawa/make_items.py で作る\n"
        "// 1行に1品目：{n:品名, c:区分, y:読み, d:注意}\n"
        'gomiData("26214", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(items), "件 →", path)
