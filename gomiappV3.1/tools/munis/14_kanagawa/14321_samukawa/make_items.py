"""神奈川県 寒川町（14321）：品目検索のデータ（items.js）を作る。

元：冊子「家庭から出たごみと資源物の正しい分け方・出し方」（令和7年度改訂）の50音表（R7_wakekata_dashikata.pdf の25〜31ページ。文字で読める）
    https://www.town.samukawa.kanagawa.jp/material/files/group/13/R7_wakekata_dashikata.pdf
    → 元データ/14_神奈川県/14321_寒川町/品目/R7_wakekata_dashikata.pdf
  寒川町には品目のオープンデータがない（県のカタログ・BODIK にない。「ごみサク」は町が使っている外部の検索サイト。2026-12-10）。

読み方：1ページに表が左右2つ（品目名・分別区分・備考）。分別区分の列の横の罫線で行を決め、1文字ずつの位置で列に入れる。
  「➡「枝木・幹」を参照」のように区分のない行（参照だけ）は、参照先の品目の区分を使う（参照先が「衣類（きれいで使えるもの）」
  「衣類（破れている・汚れている）」のように区分のちがう品目に分かれているときは、それぞれの区分で出す。「または」のときは先のほう）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14321_samukawa/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14321_寒川町" / "品目" / "R7_wakekata_dashikata.pdf"
PAGES = range(24, 31)
COLS = [((48, 117), (117, 173), (173, 292)), ((317, 386), (386, 442), (442, 562))]
TO_CAT = {"可燃ごみ": "もえる", "不燃ごみ": "不燃", "プラスチック製容器包装": "プラ", "ペットボトル": "ペット", "古紙": "古紙",
          "段ボール": "かん", "かん": "かん", "びん": "びん", "衣類布類": "びん", "金属類": "金属", "廃食用油": "金属",
          "蛍光灯・水銀式体温(血圧)計": "金属", "剪定枝": "剪定", "スプレーかん": "剪定", "大型ごみ": "粗大", "特別大型ごみ": "粗大",
          "小型家電": "×", "収集・処理できないもの": "×"}
# アプリの区分は収集日の組（「かん・段ボール」「びん・衣類布類」「金属類・廃食用油・蛍光灯」「剪定枝・スプレーかん」）。
# 冊子の区分の名前は注意の頭に残す（同じ組のほかのものとまちがえないように）
HEAD = {"段ボール", "かん", "びん", "衣類布類", "金属類", "廃食用油", "蛍光灯・水銀式体温(血圧)計", "剪定枝", "スプレーかん",
        "特別大型ごみ", "小型家電", "収集・処理できないもの"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi in PAGES:
        page = doc[pi]
        ys_all = collections.defaultdict(set)
        for g in page.get_drawings():
            for it in g["items"]:
                if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 10:
                    ys_all[(round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)))].add(round(it[1].y, 1))
        chars = []
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for i, ch in enumerate(sp["chars"]):
                        x0, y0, x1, y1 = ch["bbox"]
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, ch["c"], (sp["bbox"][1], sp["bbox"][0], i)))
        head_y = min(w[3] for w in page.get_text("words") if w[4] == "分別区分")
        for cols in COLS:
            ys = []
            for y in sorted({head_y + 1} | {y for y in ys_all.get(cols[1], set()) if y > head_y}):
                if not ys or y - ys[-1] > 1:
                    ys.append(y)
            for y0, y1 in zip(ys, ys[1:]):
                cell = []
                for a, b in cols:
                    cs = sorted([c for c in chars if a <= c[0] < b and y0 < c[1] < y1], key=lambda c: c[3])
                    cell.append("".join(c[2] for c in cs))
                if cell[1].startswith("➡"):   # 「➡「枝木・幹」を参照」は区分と備考の列をまたぐ1つのマス
                    cs = sorted([c for c in chars if cols[1][0] <= c[0] < cols[2][1] and y0 < c[1] < y1], key=lambda c: c[3])
                    cell[1:] = ["", "".join(c[2] for c in cs)]
                if any(cell):
                    rows.append(cell + [pi + 1])
    return rows


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    raw, refs = [], []
    for n, c, d, p in read_rows():
        d = re.sub(r"(?<=[^\s。、）」])[\s　]+(?=\S)", "。", d.strip())   # 備考の文のあいだの空白（「すすぐ　乳白色の…」）は「。」
        name, cat, note = clean(n), clean(c).replace("（", "(").replace("）", ")"), clean(d)
        if re.fullmatch(r"[ぁ-ん]", name) and not cat:   # 50音の見出し
            continue
        if not cat:
            m = re.match(r"➡「(.+?)」", note)
            if m:
                to = re.sub(r"（[ぁ-んー・、（）]+）$", "", m[1])   # うしろの読み（ふりがな）をとる
                refs.append((name, to, note.lstrip("➡"), p))
                continue
            raise SystemExit(f"{p}ページ「{name}」：区分がありません（{note}）")
        if cat not in TO_CAT:
            raise SystemExit(f"{p}ページ「{name}」：区分「{cat}」が TO_CAT にありません")
        raw.append((name, cat, note))
    base = lambda n: re.split(r"（", n)[0]
    for name, to, ref, p in refs:
        hits = ([(n, c) for n, c, _ in raw if n == to] or [(n, c) for n, c, _ in raw if n.startswith(to)]
                or [(n, c) for n, c, _ in raw if base(n) == base(to)])
        if not hits:
            raise SystemExit(f"{p}ページ「{name}」：参照先「{to}」が表にありません")
        # 参照先に「（きれいで使えるもの）」「（破れている・汚れている）」のように区分のちがう品目があるときは、そのぶん出す
        for n, c in hits:
            raw.append((name, c, ref if len(hits) == 1 else f"{ref}（「{n}」）"))
        print(f"  参照：{name} → {'・'.join(f'{n}（{c}）' for n, c in hits)}")
    out, seen = [], set()
    for name, cat, note in raw:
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
    m = M.munis(["14321"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 寒川町（14321）の品目検索のデータ（{len(out)}件）\n"
        "// 寒川町の冊子「家庭から出たごみと資源物の正しい分け方・出し方」の50音表から。"
        "tools/munis/14_kanagawa/14321_samukawa/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14321", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
