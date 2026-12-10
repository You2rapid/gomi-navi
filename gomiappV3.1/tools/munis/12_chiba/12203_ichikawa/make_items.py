"""千葉県 市川市（12203）：品目検索のデータ（items.js）を作る。

元：市のページ「資源物とごみの分別辞典（検索）」の「市川市ごみ分別辞典データ一覧」（Excel）
    https://www.city.ichikawa.lg.jp/page/7674.html
    https://www.city.ichikawa.lg.jp/uploaded/attachment/57149.xlsx
    → 元データ/12_千葉県/12203_市川市/分別の冊子/57149.xlsx（シート「20260828_HP掲載用データ」）
    列：品目・ふりがな・分類・備考。

  ・分類をアプリの区分にする（AREA）。カレンダーの日は city.js の dayAs で、帯の色の4つ（燃やす・燃やさない・プラ・紙布）につなぐ。
  ・「雑がみ」は紙類の区分にして、注意の頭に「雑がみ（紙類）。」と書く。
  ・小型家電・インクカートリッジ・ボタン電池は「拠点」（回収ボックス・協力店）、家電リサイクル法・パソコン・オートバイ・消火器・
    在宅医療廃棄物・市で収集や受入ができないものは「×」。注意の頭に市の分類の名前を書く。
  ・読みは市の「ふりがな」（よみと別名を「、」で区切ったもの）をそのまま使う。
使い方：python gomiappV3.1/tools/munis/12_chiba/12203_ichikawa/make_items.py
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

SRC = M.SOURCES / "12_千葉県" / "12203_市川市" / "分別の冊子" / "57149.xlsx"
# 市の分類 → (アプリの区分, 注意の頭に書くこと)
AREA = {
    "燃やすごみ": ("燃やす", ""),
    "燃やさないごみ": ("不燃", ""),
    "有害ごみ": ("有害", ""),
    "小型充電式電池類": ("電池", ""),
    "ビン・カン": ("ビンカン", ""),
    "剪定枝": ("剪定枝", ""),
    "プラスチック製容器包装": ("容器包装", ""),
    "ペットボトル": ("ペット", ""),
    "紙類": ("紙類", ""),
    "雑がみ": ("紙類", "雑がみ（紙類）。"),
    "布類": ("布類", ""),
    "大型ごみ": ("大型", ""),
    "小型家電": ("拠点", "小型家電。"),
    "インクカートリッジ": ("拠点", "インクカートリッジ。"),
    "ボタン電池": ("拠点", "ボタン電池。"),
    "家電リサイクル法": ("×", "家電リサイクル法の対象。"),
    "パソコン": ("×", "パソコン。"),
    "オートバイ（原付含む）": ("×", "オートバイ（原付含む）。"),
    "消火器": ("×", "消火器。"),
    "在宅医療廃棄物": ("×", "在宅医療廃棄物。"),
    "市で収集や受入ができないもの": ("×", "市で収集や受入ができないもの。"),
}


def clean(s):
    s = str(s).replace("_x000D_", "").replace("\r", "")
    s = re.sub(r"[ \t　]+", " ", s)
    s = re.sub(r"\s*\n\s*", "。", s.strip())
    return re.sub(r"。+", "。", s).strip(" 。")


def items():
    rows = list(xlsx.sheets(SRC).values())[0]
    head = rows[0]
    if [x.strip() for x in head[1:5]] != ["品目", "ふりがな", "分類", "備考"]:
        raise SystemExit(f"{SRC.name} の見出しがちがいます：{head}")
    out = []
    for r in rows[1:]:
        r = (r + [""] * 5)[:5]
        name = clean(r[1]).replace("。", "")
        if not name:
            continue
        kind = r[3].strip()
        if kind not in AREA:
            raise SystemExit(f"「{name}」の分類「{kind}」がわかりません")
        c, head_txt = AREA[kind]
        y = unicodedata.normalize("NFKC", r[2]).strip() or kana.yomi(re.split(r"[（(]", name)[0])
        d = head_txt + clean(r[4])
        out.append([name, c, y] + ([d] if d else []))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12203"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 市川市（12203）の品目検索のデータ（{len(out)}件）\n"
        "// 市川市のページ「資源物とごみの分別辞典（検索）」の「市川市ごみ分別辞典データ一覧」（Excel、2026年8月28日）。"
        "tools/munis/12_chiba/12203_ichikawa/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12203", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    from collections import Counter
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
