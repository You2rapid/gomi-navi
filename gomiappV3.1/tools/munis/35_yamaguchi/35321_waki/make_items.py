"""山口県 和木町（35321）：「和木町家庭ごみ50音順分別早見表」（PDF）から品目検索のデータ（data/35_yamaguchi/35321_waki/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35321_waki/make_items.py
元：町のサイト「和木町家庭ごみ収集カレンダー」 https://www.town.waki.lg.jp/site/gomi-recycle/225.html の「和木町家庭ごみ50音順分別早見表」（PDF、26ページ）
    → 元データ/35_山口県/35321_和木町/分別の冊子/50音順分別早見表.pdf

PDF の形（文字が取り出せる）:
  列：品名（x≈100）・分別（x≈340〜440、まん中寄せ）・備考（x≈446〜）。1行の高さは約19（品名が2行のものは、間が14より近い2行をつなぐ）。左はしの「あ」「か」…は見出し。
  品名の行の y で行を決め、分別・備考はその行の高さの中の文字をつなぐ（備考が2行のもの、分別が「小型家電 回収ボック」＋「ス」のもの）。
  知らない分別が出たら止める。

区分（アプリ）：焼却ごみ → 焼却、プラマーク類 → プラ、金属・不燃ごみ → 金属不燃、ガラスの日 → ガラス、ペットボトル → ペット、
  新聞・雑誌 → 新聞雑誌、ダンボール → 段ボール、リサイクル衣類 → 衣類、粗大ごみ → 粗大（戸別収集）、食廃油 → 食廃油、
  牛乳パック → 牛乳パック（総合コミュニティセンターで回収）、小型家電回収ボックス → 小型家電、
  「-」（町では収集しない。備考に「販売店等へ」など）→ ×。備考が「販売店等へ（家電リサイクル法対象品目）」の行は 家電
  （表の「衣類乾燥機」の1行目は分別が「金属・不燃ごみ」だが、備考とカレンダー17ページのとおり家電にした）。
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

CODE = "35321"
PDF = "分別の冊子/50音順分別早見表.pdf"
CATS = {"焼却ごみ": "焼却", "プラマーク類": "プラ", "金属・不燃ごみ": "金属不燃", "ガラスの日": "ガラス", "ペットボトル": "ペット",
        "新聞・雑誌": "新聞雑誌", "ダンボール": "段ボール", "リサイクル衣類": "衣類", "粗大ごみ": "粗大", "食廃油": "食廃油",
        "牛乳パック": "牛乳パック", "小型家電回収ボックス": "小型家電", "-": "×"}
X_NAME, X_CAT, X_NOTE = (95, 330), (330, 440), 440


def nf(t):
    t = unicodedata.normalize("NFKC", t.replace("ℓ", "L")).replace("(", "（").replace(")", "）")
    return t.strip()


def join_note(ls):
    """備考の行をつなぐ。右はし近くまである行（x1>685）・「、」で終わる行・「（」で始まる行は続きの文、ほかは「。」で区切る"""
    out = ""
    for i, (s, x1) in enumerate(ls):
        s = s.strip()
        if i and not (ls[i - 1][1] > 685 or out.endswith(("、", "・")) or s.startswith(("（", "(", "・"))):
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
        heads = []
        for y, s in sorted((y, s) for x, y, s, _ in lines if X_NAME[0] < x < X_NAME[1] and y > 128):
            if heads and y - heads[-1][2] < 14:            # 品名が2行（「バッテリー（携帯電話・…パソコ」＋「ン用等）」）
                y0, s0, _ = heads[-1]
                heads[-1] = ((y0 + y) / 2, s0 + s, y)
            else:
                heads.append((y, s, y))
        for y, name, _ in heads:
            def cell(lo, hi):
                # 分別・備考の行は、いちばん近い品名の行に入れる（備考が3行のもの（行の高さより広い）もある）
                return [(s, x1) for x, yy, s, x1 in sorted(lines, key=lambda l: (l[1], l[0]))
                        if lo <= x < hi and abs(yy - y) < 13 and min(abs(yy - h[0]) for h in heads) == abs(yy - y)]
            cat = re.sub(r"\s+", "", nf("".join(s for s, _ in cell(*X_CAT))))
            note = join_note(cell(X_NOTE, 9999))
            rows.append({"page": pno + 1, "name": nf(name), "cat": cat, "note": nf(note).replace(" ・", "・").replace(" ", "")})
    return rows


def yomi_of(name):
    base = re.sub(r"（.*?）", "", name.split("※")[0]).strip()
    return kana.yomi(base)


def main():
    m = M.munis([CODE])[0]
    rows = read_rows(m.src_dir / PDF)
    items, seen, unknown = [], set(), []
    for r in rows:
        c = CATS.get(r["cat"])
        if not c:
            unknown.append(f"{r['page']}ページ「{r['name']}」（{r['cat']}）")
            continue
        if r["note"].startswith("販売店等へ（家電リサイクル法"):
            c = "家電"      # 「-」の行と、表で「金属・不燃ごみ」なのに備考が「販売店等へ（家電リサイクル法対象品目）」の行（衣類乾燥機の1行目）
        if (r["name"], c) in seen:
            continue
        seen.add((r["name"], c))
        items.append([r["name"], c, yomi_of(r["name"]), r["note"]])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 1000:
        raise SystemExit(f"品目が {len(items)} 件しかありません（PDF の形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    m.data_dir.mkdir(parents=True, exist_ok=True)
    (m.data_dir / "items.js").write_text(
        f"// 山口県 和木町（35321）の品目検索のデータ（{len(items)}件）\n"
        "// 町の「和木町家庭ごみ50音順分別早見表」（PDF）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35321_waki/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        f'gomiData("{CODE}", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    cnt = collections.Counter(x[1] for x in items)
    print(f"品目 {len(items)}件（表の行 {len(rows)}）→ {m.data_dir / 'items.js'}")
    print("　" + "、".join(f"{k} {v}" for k, v in cnt.most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
