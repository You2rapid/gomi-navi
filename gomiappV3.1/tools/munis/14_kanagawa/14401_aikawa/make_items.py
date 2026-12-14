"""神奈川県 愛川町（14401）：品目検索のデータ（items.js）を作る。

元：「新分別の手引き」（令和3年10月発行。町のページ「新分別の手引き」の日本語版 PDF）の50音の品目表（14〜23ページ。文字で読める）
    https://www.town.aikawa.kanagawa.jp/material/files/group/15/aikawa_gomi_guide_2021_.pdf
    → 元データ/14_神奈川県/14401_愛川町/品目/新分別の手引き.pdf
  愛川町には品目のオープンデータがない（県のカタログ・BODIK にない。町の「ごみ出し検索」はページの検索。2026-12-14）。
  手引きは「毎年度発行しません」とあり、令和3年版がいまの版。

読み方：1ページに表が1つ（行・品目名・分別区分・出し方のポイント）。行（y）ごとに、x の位置で列に分ける。
  ・品目名の列の先頭の「あ」「い」などは50音の見出し（x が左のはしの行）なので取る。
  ・分別区分の字が無い行は、上の行の品目名・出し方のつづき。
  ・分別区分は「資源Ａ 不燃ごみ」のように大きい区分と小さい区分。アプリの区分は大きい区分（TO_CAT）、小さい区分は注意の頭に入れる。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14401_aikawa/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14401_愛川町" / "品目" / "新分別の手引き.pdf"
PAGES = range(13, 23)
TO_CAT = {"もやすごみ": "もやす", "資源A": "資源A", "資源B": "資源B", "資源C": "プラ", "粗大ごみ": "粗大", "大型粗大ごみ": "粗大",
          "町では処理できないごみ": "×", "廃食用油": "×", "家電リサイクル": "×",
          "タイヤ・バッテリー": "×"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi in PAGES:
        # 列の左はし：見出し「分別区分」「出し方のポイント」の位置から（ページの左右で8ずれる）
        hd = {w[4]: w[0] for w in doc[pi].get_text("words") if w[4] in ("分別区分", "出し方のポイント")}
        cols = (0, hd["分別区分"] - 55, hd["出し方のポイント"] - 62)
        left = hd["分別区分"] - 230
        frags = []
        for b in doc[pi].get_text("dict")["blocks"]:
            for sp in (sp for ln in b.get("lines", []) for sp in ln["spans"]):   # span ごと（1行に列2つの字が入ることがある）
                text = sp["text"].strip()
                x0, y0, x1, y1 = sp["bbox"]
                if not text or (y0 + y1) / 2 <= 49 or y0 > 800 or sp["size"] >= 10:   # 見出しの行と、ページ番号
                    continue
                ci = sum(1 for c in cols if c <= x0) - 1
                if ci == 0 and x0 < left + 10:
                    text = text[1:]   # 50音の見出し（あ・い…）
                    if not text:
                        continue
                m = re.search(r"(資源[ＡＢＣABC]|もやすごみ|大型粗大ごみ|粗大ごみ|町では処理できないごみ|家電リサイクル|廃食用油)$", text)
                if ci == 0 and m:   # 長い品目名のとき、区分の字（資源A など）が品目名の列に入る
                    frags.append(((y0 + y1) / 2, x0, 1, m[1]))
                    text = text[:m.start()].strip()
                frags.append(((y0 + y1) / 2, x0, ci, text))
        # 区分の字の行を品目の行にする（「資源C」と「プラスチック製容器包装」が2行のときは1つ）
        anchors = []
        for y, x, ci, t in sorted(f for f in frags if f[2] == 1):
            R = r"資源[ＡＢＣABC]"
            if anchors and (abs(y - anchors[-1][0]) < 2 or (abs(y - anchors[-1][0]) < 9 and (re.fullmatch(R, anchors[-1][1]) or re.fullmatch(R, t)))):
                anchors[-1][1] = f"{t} {anchors[-1][1]}" if re.fullmatch(R, t) and abs(y - anchors[-1][0]) >= 2 else f"{anchors[-1][1]} {t}"
                anchors[-1][0] = (anchors[-1][0] + y) / 2 if abs(y - anchors[-1][0]) >= 2 else anchors[-1][0]
            else:
                anchors.append([y, t, [], []])
        for y, x, ci, t in sorted(frags):
            if ci == 1:
                continue
            a = min(anchors, key=lambda a: abs(a[0] - y))
            if abs(a[0] - y) > 12:
                raise SystemExit(f"{pi + 1}ページ y={y:.0f}「{t}」：どの品目の行かわかりません")
            a[2 if ci == 0 else 3].append(t)
        for y, cat, names, notes in anchors:
            rows.append(["".join(names), cat, "".join(notes), pi + 1])
    return rows


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for n, c, d, p in read_rows():
        name = clean(n)
        cs = unicodedata.normalize("NFKC", c).split()
        cs = [x for x in cs if re.fullmatch(r"資源[ABC]", x)] + [x for x in cs if not re.fullmatch(r"資源[ABC]", x)]
        if not cs or cs[0] not in TO_CAT:
            raise SystemExit(f"{p}ページ「{name}」：分別区分「{c}」が TO_CAT にありません")
        cat = TO_CAT[cs[0]]
        if cs[0] == "資源C" and cs[1:] and cs[1] == "剪定枝":
            cat = "枝"
        if cs[0] == "資源C" and cs[1:] and cs[1] == "廃食用油":
            cat = "×"   # 手引きでは資源C の欄だが、美化プラントへの持ち込みだけ
        note = clean(d).replace("※", "。").replace("。。", "。").lstrip("。")
        sub = "".join(cs[1:]) if cat not in ("プラ", "枝") else ""
        if cs[0] in ("廃食用油", "大型粗大ごみ", "家電リサイクル", "タイヤ・バッテリー"):
            sub = cs[0]
        if sub:
            note = f"{sub}。{note}" if note else sub
        if note and note[-1] not in "。）」":
            note += "。"
        if (name, cat) in seen:
            continue
        seen.add((name, cat))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, cat, y, note] if note else [name, cat, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r[3], " | ".join(r[:3]))
        sys.exit()
    m = M.munis(["14401"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 愛川町（14401）の品目検索のデータ（{len(out)}件）\n"
        "// 愛川町の「新分別の手引き」の50音の品目表から。tools/munis/14_kanagawa/14401_aikawa/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14401", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
