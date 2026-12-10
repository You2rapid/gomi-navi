"""神奈川県 三浦市（14210）：品目検索のデータ（items.js）を作る。

元：冊子「ごみと資源物の分け方・出し方」の「分別区分早見表」（P22-P44.pdf の1〜22ページ。文字で読める）
    https://www.city.miura.kanagawa.jp/material/files/group/39/P22-P44.pdf
    → 元データ/14_神奈川県/14210_三浦市/品目/P22-P44.pdf
  三浦市には品目のオープンデータがない（県のカタログ・BODIK にない。市の「ごみ出し検索」はページの検索。2026-12-10）。

読み方：1ページに表が1つ（品目名・品目区分・出し方・留意点など）。区分の列の横の罫線（いちばん多い3つのつながった線）で列と行を決め、
  1文字ずつの位置で列に入れる。区分はアプリの区分に置きかえる（TO_CAT）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14210_miura/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14210_三浦市" / "品目" / "P22-P44.pdf"
PAGES = range(0, 22)
TO_CAT = {"燃せるごみ": "もえる", "びん缶": "びん", "金物類": "びん", "新聞紙": "紙", "雑誌": "紙", "段ボール": "紙", "紙パック": "紙",
          "その他の紙": "紙", "プラ製容器包装": "プラ", "ペットボトル": "ペット", "枝木草葉類": "枝", "不燃ごみ": "不燃",
          "古着古布": "古着", "蛍光管類": "古着", "破砕できないごみ": "古着", "粗大ごみ": "粗大", "市では収集しません": "×",
          "酒販売店へ": "×", "販売店・電気店": "×", "メーカー回収": "×", "購入店へ": "×", "拠点回収": "×"}
# アプリの区分は収集日の組（「びん缶、金物類」「新聞紙、雑誌、段ボール、紙パック、その他の紙」「古着古布、蛍光管類、破砕できないごみ」）。
# 冊子の区分の名前は注意の頭に残す
HEAD = {"びん缶", "金物類", "新聞紙", "雑誌", "段ボール", "紙パック", "その他の紙", "古着古布", "蛍光管類", "破砕できないごみ",
        "酒販売店へ", "販売店・電気店", "メーカー回収", "購入店へ", "拠点回収"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi in PAGES:
        page = doc[pi]
        segs = collections.defaultdict(set)
        for g in page.get_drawings():
            for it in g["items"]:
                if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 10:
                    segs[(round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)))].add(round(it[1].y, 1))
        top = sorted(segs, key=lambda k: -len(segs[k]))[:3]
        top.sort()
        if not (top[0][1] == top[1][0] and top[1][1] == top[2][0]):
            raise SystemExit(f"{pi + 1}ページ：表の列が読めません（{top}）")
        cols = [(a, b) for a, b in top]
        head_y = max(w[3] for w in page.get_text("words") if w[4] == "出し方・留意点など")
        chars = []
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for i, ch in enumerate(sp["chars"]):
                        x0, y0, x1, y1 = ch["bbox"]
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, ch["c"], (round(sp["bbox"][1]), sp["bbox"][0], i)))
        ys = []
        for y in sorted({head_y + 1} | {y for y in segs[top[1]] if y > head_y}):
            if not ys or y - ys[-1] > 1:
                ys.append(y)
        for y0, y1 in zip(ys, ys[1:]):
            cell = ["".join(c[2] for c in sorted([c for c in chars if a <= c[0] < b and y0 < c[1] < y1], key=lambda c: c[3])) for a, b in cols]
            if any(x.strip() for x in cell):
                rows.append(cell + [pi + 22])
    return rows


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for n, c, d, p in read_rows():
        d = re.sub(r"(?<=[^\s。、）」])\u3000+(?=\S)", "。", d.strip())   # 文のあいだの全角の空白は「。」（半角の空白は消す）
        name, cat, note = clean(n), clean(c), clean(d)
        if re.fullmatch(r"[ぁ-ん]", name) and not cat:
            continue
        if not name or cat not in TO_CAT:
            raise SystemExit(f"P.{p}「{name}」：区分「{cat}」が TO_CAT にありません")
        app = TO_CAT[cat]
        if cat in HEAD:
            note = f"{cat}。" + note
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
            print(r[3], " | ".join(r[:3]))
        sys.exit()
    m = M.munis(["14210"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 三浦市（14210）の品目検索のデータ（{len(out)}件）\n"
        "// 三浦市の冊子「ごみと資源物の分け方・出し方」の分別区分早見表から。tools/munis/14_kanagawa/14210_miura/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14210", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
