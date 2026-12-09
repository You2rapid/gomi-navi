"""神奈川県 綾瀬市（14218）：品目検索のデータ（items.js）を作る。

元：冊子「資源とごみの分け方・出し方ガイドブック」（令和7年度発行）の「ごみ分別一覧表」（guide2025-04.pdf の1〜10ページ。文字で読める PDF）
    https://www.city.ayase.kanagawa.jp/material/files/group/21/guide2025-04.pdf
    → 元データ/14_神奈川県/14218_綾瀬市/品目/guide2025-04.pdf
  綾瀬市には品目のオープンデータがない（県のカタログ・BODIK にない。アプリ「さんあ～る」のデータは公開なし。2026-12-09）。

読み方：1ページに表が左右2つ（品名・区分・分別・出し方のポイント）。区分の列の横の罫線（幅 約37pt）で行と列を決め、
  品名の列は区分の列の左 91pt、ポイントの列は右 125pt。1文字ずつの位置で列に入れ、並べる順は文字のかたまり（span）の順。
  区分はアプリの区分に置きかえる（TO_CAT）。ポイントの頭の「①プラスチック」「⑨小型家電・金属類」などは資源物の種類なので、そのまま注意に残す。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14218_ayase/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14218_綾瀬市" / "品目" / "guide2025-04.pdf"
PAGES = range(0, 10)
TO_CAT = {"可燃ごみ": "もえる", "プラスチック": "プラ", "資源物": "資源", "無価物": "無価", "粗大ごみ": "粗大", "収集できません": "×", "その他": "×"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi in PAGES:
        page = doc[pi]
        segs = collections.Counter()
        for g in page.get_drawings():
            for it in g["items"]:
                if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 10:
                    segs[(round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)), round(it[1].y, 1))] += 1
        span = collections.Counter((a, b) for a, b, y in segs)
        cats = sorted({(a, b) for (a, b), n in span.items() if n > 15 and 33 < b - a < 41})
        if len(cats) != 2:
            raise SystemExit(f"{pi + 1}ページ：区分の列が2つ見つかりません（{cats}）")
        words = page.get_text("words")
        chars = []
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for i, ch in enumerate(sp["chars"]):
                        x0, y0, x1, y1 = ch["bbox"]
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, ch["c"], (sp["bbox"][0], i)))
        for cat in cats:
            cols = (("n", (cat[0] - 91, cat[0])), ("c", cat), ("d", (cat[1], cat[1] + 125)))
            head_y = min(w[3] for w in words if w[4] == "区分" and cat[0] <= (w[0] + w[2]) / 2 < cat[1])
            ys = []
            for y in sorted({head_y + 2} | {y for a, b, y in segs if a <= (cat[0] + cat[1]) / 2 <= b and y > head_y + 3}):
                if not ys or y - ys[-1] > 1:
                    ys.append(y)
            for y0, y1 in zip(ys, ys[1:]):
                cell = {}
                for key, (a, b) in cols:
                    cs = [c for c in chars if a <= c[0] < b and y0 < c[1] < y1]
                    lines_ = collections.defaultdict(list)
                    for c in cs:
                        k = next((k for k in lines_ if abs(k - c[1]) < 4.5), c[1])
                        lines_[k].append(c)
                    cell[key] = "".join("".join(c[2] for c in sorted(v, key=lambda c: c[3])) for _, v in sorted(lines_.items()))
                if cell["n"] or cell["c"]:
                    cell["p"] = pi + 1
                    rows.append(cell)
    return rows


def clean(s, note=False):
    # 「①」「⑨」などは資源物の種類の番号なので NFKC で「1」「9」にしない
    s = "".join(c if "①" <= c <= "⑳" else unicodedata.normalize("NFKC", c) for c in s).replace("(", "（").replace(")", "）")
    if note:   # ポイントの文のあいだの空白（「⑨小型家電・金属類 電池を…」「家電リサイクル法対象 出し方は…」）は「。」にする
        s = re.sub(r"(?<=[^\s。、）」])\s+(?=\S)", "。", s.strip())
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for r in read_rows():
        name, cat, note = clean(r["n"]), clean(r["c"]), clean(r["d"], note=True)
        if not name:
            raise SystemExit(f"{r['p']}ページ：品名のない行（区分 {cat}・{note}）")
        if cat not in TO_CAT:
            raise SystemExit(f"{r['p']}ページ「{name}」：区分「{cat}」が TO_CAT にありません")
        app = TO_CAT[cat]
        if cat == "その他":   # 電池・インクカートリッジ・入れ歯など。冊子のページの出し方を見る
            note = "その他（集積所ではなく、冊子の出し方を見る）。" + note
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
    m = M.munis(["14218"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 綾瀬市（14218）の品目検索のデータ（{len(out)}件）\n"
        "// 綾瀬市の冊子「資源とごみの分け方・出し方ガイドブック」の「ごみ分別一覧表」から。"
        "tools/munis/14_kanagawa/14218_ayase/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14218", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
