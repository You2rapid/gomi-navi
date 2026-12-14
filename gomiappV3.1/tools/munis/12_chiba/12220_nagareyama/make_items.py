"""千葉県 流山市（12220）：品目検索のデータ（items.js）を作る。

元：市のページ「家庭ごみの分け方・出し方50音表」のオープンデータ「ごみ分別表」（Excel。CC BY 4.0。令和8年8月20日からの改訂版）
    https://www.city.nagareyama.chiba.jp/life/1002401/1002416/1002419/index.html
    https://www.city.nagareyama.chiba.jp/_res/projects/default_project/_page_/001/002/419/gomibunbetsu1019.xlsx
    → 元データ/12_千葉県/12220_流山市/分別の冊子/gomibunbetsu1019.xlsx（シート「ごみ分別表（R8改訂版）」）
    列：No・カナ・品目・燃やすごみ・容器包装プラスチック・燃やさないごみ・粗大ごみ、持込判断・有害危険ごみ・資源物・各種リサイクル法・
        処理困難物、その他・ＨＰ掲出・備考（ＨＰ用）。区分の列に ○・★（指定品目）・△（一部）・「切断」「中身」などの印がある。

  ・アプリの区分は、左の列から見て最初に ○（〇）か ★ のある列。なければ最初に印のある列（「切断」「中身」なども）。
    同じ品目でいくつかの区分に印がある（大きさ・素材・部分で分かれる）ので、注意に市の備考をそのまま入れる。
  ・各種リサイクル法・処理困難物、その他の列は「×」（市で収集しないもの）。
  ・「ペットボトル（飲料用）」は区分の列に印がない（キャップ・ラベルが容器包装プラスチック）ので、ペットボトルの区分にする。
  ・ＨＰ掲出に ○ のない行は入れない。読みは市の「カナ」（半角カタカナ）をひらがなにしたもの。
使い方：python gomiappV3.1/tools/munis/12_chiba/12220_nagareyama/make_items.py
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402
import xlsx  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12220_流山市" / "分別の冊子" / "gomibunbetsu1019.xlsx"
HEAD = ["No", "カナ", "品目", "燃やすごみ", "容器包装プラスチック", "燃やさないごみ", "粗大ごみ、持込判断", "有害危険ごみ", "資源物",
        "各種リサイクル法", "処理困難物、その他", "ＨＰ掲出", "備考（ＨＰ用）"]
COLS = ["燃やすごみ", "容器包装プラスチック類", "燃やさないごみ", "粗大ごみ", "有害危険ごみ", "資源物", "×", "×"]


def clean(s):
    s = unicodedata.normalize("NFKC", str(s)).replace("\r", "")
    s = re.sub(r"\n\s*\n+", "。", s.strip())
    s = re.sub(r"\s*\n\s*(?=[→※(])", "", s)     # 「燃やさないごみ」の次の行「→1m未満のもの」はつなげる
    s = re.sub(r"\s*\n\s*", "。", s)
    s = re.sub(r"[ 　]+", " ", s).replace("(", "（").replace(")", "）")
    return re.sub(r"。+", "。", s).strip(" 。")


def items():
    rows = list(xlsx.sheets(SRC).values())[0]
    head = [re.sub(r"\s+", "", x) for x in rows[0][1:14]]
    if head != [re.sub(r"\s+", "", x) for x in HEAD]:
        raise SystemExit(f"{SRC.name} の見出しがちがいます：{rows[0]}")
    out, skip = [], []
    for r in rows[1:]:
        r = (r + [""] * 14)[:14]
        name = clean(r[3]).replace("。", " ")
        if not name or r[12].strip() != "○":
            continue
        marks = [x.strip() for x in r[4:12]]
        i = next((k for k, m in enumerate(marks) if re.search(r"[○〇★]", m)), None)
        if i is None:
            i = next((k for k, m in enumerate(marks) if m), None)
        if name.startswith("ペットボトル"):
            c = "ペットボトル"
        elif i is None:
            skip.append(name)
            continue
        else:
            c = COLS[i]
        y = "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in unicodedata.normalize("NFKC", r[2]).strip())
        if not y or not re.fullmatch(r"[ぁ-んー・ ]+", y):
            y = kana.yomi(re.split(r"[（(]", name)[0])
        d = clean(r[13])
        out.append([name, c, y] + ([d] if d else []))
    if skip:
        print(f"区分の印がない品目 {len(skip)}（入れない）：{'・'.join(skip[:20])}")
    if len(out) < 1000:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12220"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 流山市（12220）の品目検索のデータ（{len(out)}件）\n"
        "// 流山市のオープンデータ「ごみ分別表」（Excel、令和8年改訂版。CC BY 4.0）。"
        "tools/munis/12_chiba/12220_nagareyama/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12220", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    from collections import Counter
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
