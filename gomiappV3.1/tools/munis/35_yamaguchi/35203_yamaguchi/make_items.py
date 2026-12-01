"""山口県 山口市（35203）：「山口市ごみ分別早見表」（PDF）から品目検索のデータ（data/35_yamaguchi/35203_yamaguchi/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35203_yamaguchi/make_items.py
元：市のサイト「ごみ分別早見表」（https://www.city.yamaguchi.lg.jp/soshiki/50/159263.html）の PDF（令和8年6月24日更新）
    → 元データ/35_山口県/35203_山口市/分別の冊子/ごみ分別早見表.pdf
PDF は文字が取り出せる表（品目・分別区分・留意事項・検索ワード）。表の横線で行を分け、列は文字の位置で分ける。
品目の頭の1字（あ・い…）は50音の見出しなので外す。検索ワードは使わない。
"""
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

# 分別区分（早見表の書き方）→ アプリの区分（city.js の cats）
CATS = {
    "燃やせるごみ": "可燃", "燃やせないごみ": "不燃", "金属・小型家電": "金属", "プラ製容器包装": "プラ",
    "新聞": "古紙", "ダンボール": "古紙", "雑がみ": "古紙", "紙パック": "古紙", "紙製容器包装": "古紙", "ペットボトル": "古紙",
    "びん": "びん缶", "缶": "びん缶",
    "拠点回収": "拠点", "小型家電回収ボックス": "小型家電", "粗大ごみ": "粗大",
    "直接搬入": "持込", "羽毛リサイクル": "持込", "個別対応": "×", "受入不可": "×",
}
COLS = [58, 138, 186, 482]      # 50音の見出し｜品目｜分別区分｜留意事項｜検索ワード の境目（ポイント）


def rows(page):
    hl = sorted({round(d["rect"].y0, 1) for d in page.get_drawings()
                 if d["rect"].height < 1.5 and d["rect"].width > 500})
    chars = []      # 1字ずつ（行が列をまたいでつながっていることがあるので、字の位置で列を決める）
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for sp in l["spans"]:
                for ch in sp["chars"]:
                    chars.append((ch["bbox"], ch["c"]))
    out = []
    for y0, y1 in zip(hl, hl[1:]):
        cell = ["", "", "", "", ""]
        inrow = [(bb, c) for bb, c in chars if y0 < (bb[1] + bb[3]) / 2 < y1]
        for bb, c in sorted(inrow, key=lambda x: (round((x[0][1] + x[0][3]) / 2 / 3), x[0][0])):
            col = sum(1 for c_ in COLS if (bb[0] + bb[2]) / 2 >= c_)
            cell[col] += c
        cell = cell[1:]      # 50音の見出し（あ・い…）は使わない
        out.append(cell)
    return out


def main():
    m = M.munis(["35203"])[0]
    src = m.src_dir / "分別の冊子" / "ごみ分別早見表.pdf"
    doc = pymupdf.open(src)
    items, unknown, seen = [], [], set()
    for page in doc:
        for name, cat, note, _ in rows(page):
            if (name in ("品目", "") and not cat) or cat == "分別区分":
                continue
            if not cat:
                unknown.append(f"{name}（分別区分が空）")
                continue
            name = kana.letters(name).strip()
            cat = re.sub(r"\s+", "", cat)
            note = re.sub(r"\s+", " ", note).strip()
            c = CATS.get(cat)
            if not c:
                unknown.append(f"{name}（{cat}）")
                continue
            if cat in ("新聞", "ダンボール", "雑がみ", "紙パック", "紙製容器包装", "ペットボトル", "びん", "缶"):
                note = f"〔{cat}〕として出す" + ("。" + note if note else "")
            elif cat in ("羽毛リサイクル", "個別対応"):
                note = f"{cat}。" + note
            if (name, c) in seen:
                continue
            seen.add((name, c))
            items.append([name, c, kana.yomi(name), note])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない分別区分があります（CATS に足す）：" + "、".join(unknown[:30]) + f" ほか（{len(unknown)}）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 山口市（35203）の品目検索のデータ（{len(items)}件）\n"
        "// 山口市「ごみ分別早見表」（令和8年6月24日更新・PDF）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35203_yamaguchi/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35203", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
