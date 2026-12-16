"""千葉県 木更津市（12206）：品目検索のデータ（items.js）を作る。

元：「資源物とごみの分け方・出し方ガイドブック」（2025年10月、PDF）の「50音順分類ガイド」（PDF の19〜24ページ。1ページに見開き2ページ分）
    https://www.city.kisarazu.lg.jp/kurashi/gomi_recycle/gominodashikata/4856.html
    → 元データ/12_千葉県/12206_木更津市/分別の冊子/guidebook_202510.pdf
    表の列：頭の文字・品目名・細かい分け（「プラスチック製」など）・ごみの分類・出し方の注意（文字の PDF）。
    表の文字は、マスの形（find_tables）の中の字を行ごとに左から並べて読む（get_text の順だと句読点がずれるため。浦安市と同じ）。
  ・品目名のマスが下の行にまたがるとき（細かい分けがいくつもある品目）は、上の品目名を使い、「ストロー（紙製）」のようにする。
  ・ごみの分類 → 区分：燃やせるごみ・燃やせないごみ・プラスチック（→ プラスチック資源）・びん・かん・ペットボトル・粗大ごみ・小型家電・
    衣類・段ボール・紙類（雑紙・雑誌（古本）・新聞・折り込みチラシ・紙パック・紙箱）・家庭廃食油・インクカートリッジ（→ 拠点回収）・
    処理できません／家電リサイクル品（→ ×）。
  ・読みは表にないので、品目名から kana.yomi で作る。
使い方：python gomiappV3.1/tools/munis/12_chiba/12206_kisarazu/make_items.py
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12206_木更津市" / "分別の冊子" / "guidebook_202510.pdf"
CAT = {"燃やせるごみ": "燃やせるごみ", "燃やせないごみ": "燃やせないごみ", "プラスチック": "プラスチック資源",
       "びん・かん・ペットボトル": "びん・かん・ペットボトル", "粗大ごみ": "粗大ごみ", "小型家電": "小型家電", "衣類": "衣類",
       "段ボール": "段ボール", "雑紙": "紙類", "雑誌(古本)": "紙類", "新聞・折り込みチラシ": "紙類", "紙パック": "紙類", "紙箱": "紙類",
       "家庭廃食油": "家庭廃食油", "インクカートリッジ": "拠点回収", "処理できません": "×", "処理できません家電リサイクル品": "×"}
PAPER = {"雑紙": "雑紙", "雑誌(古本)": "雑誌（古本）", "新聞・折り込みチラシ": "新聞・折り込みチラシ", "紙パック": "紙パック", "紙箱": "紙箱"}


def cell_text(chars, r):
    if r is None:
        return ""
    cs = [(bb, c) for bb, c in chars if r[0] - 1 <= (bb[0] + bb[2]) / 2 <= r[2] + 1 and r[1] - 1 <= (bb[1] + bb[3]) / 2 <= r[3] + 1]
    cs.sort(key=lambda x: (round((x[0][1] + x[0][3]) / 2 / 4), x[0][0]))
    out, last = "", None
    for bb, c in cs:
        y = (bb[1] + bb[3]) / 2
        if last is not None and abs(y - last) > 3:
            out += "\n"
        out += c
        last = y
    return out


def clean(s):
    s = unicodedata.normalize("NFKC", s or "").replace("(", "（").replace(")", "）")
    s = re.sub(r"\s+", "", s)
    s = s.replace("･", "・").replace(",", "、")
    return s.strip()


def items():
    import pymupdf
    doc = pymupdf.open(SRC)
    out, seen = [], set()
    for page in doc:
        if "品目名" not in re.sub(r"\s", "", page.get_text()) or "ごみの分類" not in page.get_text():
            continue
        chars = [(c["bbox"], c["c"]) for b in page.get_text("rawdict")["blocks"] for ln in b.get("lines", [])
                 for s in ln["spans"] for c in s["chars"]]
        for t in page.find_tables().tables:
            last = ""
            for row in t.rows:
                cells = [cell_text(chars, c) for c in row.cells]
                if len(cells) != 5 or clean(cells[3]) in ("", "ごみの分類"):
                    continue
                name = clean(cells[1]) or last
                last = name
                sub = clean(cells[2])
                kind = re.sub(r"\s", "", unicodedata.normalize("NFKC", cells[3]))
                if kind not in CAT:
                    raise SystemExit(f"{page.number + 1}ページ「{name}」のごみの分類が読めません：{kind}")
                note = clean(cells[4])
                if kind in PAPER:
                    note = f"紙類の「{PAPER[kind]}」。{note}".rstrip("。") + "。" if note else f"紙類の「{PAPER[kind]}」。"
                if kind == "処理できません家電リサイクル品":
                    note = "家電リサイクル品。" + note
                n = f"{name}（{sub}）" if sub else name
                if n in seen:
                    continue
                seen.add(n)
                y = kana.yomi(re.split(r"[（(]", name)[0])
                out.append([n, CAT[kind], y] + ([note] if note else []))
    if len(out) < 450:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12206"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 木更津市（12206）の品目検索のデータ（{len(out)}件）\n"
        "// 木更津市「資源物とごみの分け方・出し方ガイドブック」（2025年10月）の50音順分類ガイド。"
        "tools/munis/12_chiba/12206_kisarazu/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12206", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
