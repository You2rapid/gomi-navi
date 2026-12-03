"""山口県 平生町（35344）：「品目別分類表」（熊南総合事務組合、PDF）から品目検索のデータ（data/35_yamaguchi/35344_hirao/items.js）を作る。
田布施町（tabuse の make_items.py）と同じ表（同じ PDF）なので、作り方も同じ。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35344_hirao/make_items.py
元：町のサイト「品目別分類表」 https://www.town.hirao.lg.jp/soshiki/kankyo/gomi/seikatsu/teiki_shushu/2891.html の PDF「品目別分類表（50音順）」（21ページ）
    → 元データ/35_山口県/35344_平生町/分別の冊子/品目別分類表.pdf
    （田布施町・平生町のごみを集める熊南総合事務組合の表。田布施町のサイトの PDF と同じファイル）

PDF の形（文字が取り出せる）:
  列：品目（x≈61）・分類（x≈250〜320）・掲載ページ（x≈220。使わない）・分類する際の留意事項（x≈330〜）。
  1行の高さは 21.87 で、1ページ34行。品目の行の y で行を決め、分類・留意事項はその行の高さの中の文字をつなぐ
  （分類が2行のもの：「不燃性粗大ごみ」＋「（熊南）」、留意事項が2行のもの）。
  知らない分類が出たら止める。

区分（アプリ）：燃えるごみ → 可燃、ガレキ類 → ガレキ、びん → ビン、缶・金属 → 缶金属（缶と金属は別々の袋。注意に書く）、
  ペットボトル → ペット、古紙・古着 → 古紙、不燃性粗大ごみ（熊南）→ 不燃粗大、可燃性粗大ごみ（周東）→ 可燃粗大、
  家電リサイクル → 家電、パソコンリサイクル → PC、収集・搬入不可 → ×。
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

CODE = "35344"
PDF = "分別の冊子/品目別分類表.pdf"
CATS = {"燃えるごみ": "可燃", "ガレキ類": "ガレキ", "びん": "ビン", "缶": "缶金属", "金属": "缶金属", "ペットボトル": "ペット",
        "古紙": "古紙", "古着": "古紙", "不燃性粗大ごみ": "不燃粗大", "可燃性粗大ごみ": "可燃粗大", "家電リサイクル": "家電", "パソコンリサイクル": "PC",
        "収集・搬入不可": "×"}
# 缶と金属は同じ日に、別々の袋で出す（カレンダー「缶・金属（別々の袋に入れて）」）
BAGNOTE = {"缶": "缶の袋へ（金属とは別の袋）", "金属": "金属の袋へ（缶とは別の袋）"}
YOMI = {}
X_CAT, X_PAGE, X_NOTE = (240, 326), (205, 240), 326     # 留意事項の2行目「（熊南）」は x≈328 から


def nf(t):
    t = unicodedata.normalize("NFKC", t).replace("(", "（").replace(")", "）").replace("~", "～")
    return re.sub(r"\s+", "", t) if not re.search(r"[A-Za-z0-9] [A-Za-z0-9]", t) else t.strip()


def join_note(ls):
    """留意事項の行をつなぐ。右はし近くまである行（x1>540）・「、」「の」「は」で終わる行・「（」で始まる行は続きの文、ほかは「。」で区切る"""
    out = ""
    for i, (s, x1) in enumerate(ls):
        if i and not (ls[i - 1][1] > 540 or out.endswith(("、", "の", "は")) or s.startswith(("（", "("))):
            out += "。"
        out += s
    return out


def read_rows(path):
    doc = pymupdf.open(path)
    rows = []
    for pno, page in enumerate(doc):
        lines = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                s = "".join(sp["text"] for sp in ln["spans"]).strip()
                if s:
                    x0, y0, x1, y1 = ln["bbox"]
                    lines.append((x0, (y0 + y1) / 2, s, x1))
        heads = sorted([(y, s) for x, y, s, _ in lines if 55 < x < X_PAGE[0] and y > 56])     # x≈61。左はしの「あ」「い」…（見出しの字）は除く
        for y, name in heads:
            def cell(lo, hi):
                return [(s, x1) for x, yy, s, x1 in sorted(lines, key=lambda l: (l[1], l[0])) if lo <= x < hi and abs(yy - y) < 10.5]
            cat = nf("".join(s for s, _ in cell(*X_CAT)))
            note = join_note(cell(X_NOTE, 9999))
            rows.append({"page": pno + 1, "name": unicodedata.normalize("NFKC", name).replace("(", "（").replace(")", "）"),
                         "cat": cat, "note": unicodedata.normalize("NFKC", note).replace("(", "（").replace(")", "）")})
    return rows


def yomi_of(name):
    base = re.sub(r"（.*?）", "", name)
    return YOMI.get(base) or kana.yomi(base)


def main():
    m = M.munis([CODE])[0]
    rows = read_rows(m.src_dir / PDF)
    items, seen, unknown = [], set(), []
    for r in rows:
        c = CATS.get(r["cat"])
        if not c:
            unknown.append(f"{r['page']}ページ「{r['name']}」（{r['cat']}）")
            continue
        note = r["note"]
        if r["cat"] in BAGNOTE:
            note = BAGNOTE[r["cat"]] + ("。" + note if note else "")
        if (r["name"], c) in seen:
            continue
        seen.add((r["name"], c))
        items.append([r["name"], c, yomi_of(r["name"]), note])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 600:
        raise SystemExit(f"品目が {len(items)} 件しかありません（PDF の形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    m.data_dir.mkdir(parents=True, exist_ok=True)
    (m.data_dir / "items.js").write_text(
        f"// 山口県 平生町（35344）の品目検索のデータ（{len(items)}件）\n"
        "// 熊南総合事務組合の「品目別分類表」（PDF、町のサイト）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35344_hirao/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        f'gomiData("{CODE}", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    cnt = collections.Counter(x[1] for x in items)
    print(f"品目 {len(items)}件（表の行 {len(rows)}）→ {m.data_dir / 'items.js'}")
    print("　" + "、".join(f"{k} {v}" for k, v in cnt.most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
