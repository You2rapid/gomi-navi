"""神奈川県 座間市（14216）：品目検索のデータ（items.js）を作る。

元：冊子「ごみ・資源物分別ガイド」【令和8年3月現在】の「品目リスト（50音別）」（10〜21ページ。文字で読める PDF）
    https://www.city.zama.kanagawa.jp/kurashi/gomi/bunbetsu/1002120.html
    → 元データ/14_神奈川県/14216_座間市/品目/R07guide02.pdf
  座間市には品目のオープンデータがない（県のカタログ・BODIK にない。LINE の分別回答のデータは公開なし。2026-12-09）。

読み方：1ページに表が1つ（品名・排出区分・出し方のアドバイス）。表の横の罫線で行を、罫線の左右のはしで列を分ける。
  品名と区分の文字が1つの単語につながっているところがあるので、1文字ずつの位置で列に分ける（海老名市と同じ）。
  区分はアプリの区分に置きかえる（TO_CAT）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14216_zama/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14216_座間市" / "品目" / "R07guide02.pdf"
TO_CAT = {"燃やすごみ": "もえる", "草木類": "もえる", "燃えないごみ": "もえない", "プラスチック製容器包装": "プラ", "ペットボトル": "ペット",
          "紙": "資源", "缶・ビン": "資源", "服・布": "資源", "廃食用油": "資源", "粗大ごみ": "粗大", "排出禁止": "×"}
HEAD = {"草木類": "草木類（燃やすごみの日に別の袋で）", "紙": "紙", "缶・ビン": "缶・ビン", "服・布": "服・布", "廃食用油": "廃食用油"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi, page in enumerate(doc):
        segs = collections.Counter()
        for g in page.get_drawings():
            for it in g["items"]:
                if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 30:
                    segs[(round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)), round(it[1].y, 1))] += 1
        span = collections.Counter((a, b) for a, b, y in segs)
        name = next(((a, b) for (a, b), n in span.most_common() if n > 5 and 95 < b - a < 110), None)
        cat = next(((a, b) for (a, b), n in span.most_common() if n > 5 and 45 < b - a < 55 and name and abs(a - name[1]) <= 1), None)
        note = next(((a, b) for (a, b), n in span.most_common() if n > 5 and b - a > 300 and cat and abs(a - cat[1]) <= 1), None)
        if not (name and cat and note):
            raise SystemExit(f"{pi + 1}ページ：表の列が見つかりません（{span.most_common(8)}）")
        words = page.get_text("words")
        head_y = min(w[3] for w in words if w[4] == "出し方のアドバイス")
        ys = sorted({y for a, b, y in segs if abs(a - cat[0]) <= 2 and abs(b - cat[1]) <= 2 and y > head_y - 1})
        chars = []
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for i, ch in enumerate(sp["chars"]):
                        x0, y0, x1, y1 = ch["bbox"]
                        # 並べる順は（span の左はし, span の中の順）。全角の「、」のあとの「「」は位置が重なるため
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, ch["c"], (sp["bbox"][0], i)))
        for y0, y1 in zip(ys, ys[1:]):
            cell = {}
            for key, (a, b) in (("n", name), ("c", cat), ("d", note)):
                cs = [c for c in chars if a <= c[0] < b and y0 < c[1] < y1]
                lines_ = collections.defaultdict(list)
                for c in cs:
                    k = next((k for k in lines_ if abs(k - c[1]) < 4.5), c[1])
                    lines_[k].append(c)
                cell[key] = "".join("".join(c[2] for c in sorted(v, key=lambda c: c[3])) for _, v in sorted(lines_.items()))
            if cell["n"] or cell["c"]:
                cell["p"] = pi + 10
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
            raise SystemExit(f"{r['p']}ページ：品名のない行（区分 {cat}・{note}）")
        if cat not in TO_CAT:
            raise SystemExit(f"{r['p']}ページ「{name}」：区分「{cat}」が TO_CAT にありません")
        app = TO_CAT[cat]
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
    m = M.munis(["14216"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 座間市（14216）の品目検索のデータ（{len(out)}件）\n"
        "// 座間市の冊子「ごみ・資源物分別ガイド」の「品目リスト（50音別）」（10〜21ページ）から。"
        "tools/munis/14_kanagawa/14216_zama/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14216", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
