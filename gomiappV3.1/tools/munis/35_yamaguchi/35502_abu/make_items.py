"""山口県 阿武町（35502）：「阿武町ごみの出し方ガイドブック」（令和8年度）16〜18ページ「分別に迷う品目例」から品目検索のデータ
（data/35_yamaguchi/35502_abu/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35502_abu/make_items.py
元：町のページ「ゴミの収集について」 https://www.town.abu.lg.jp/guide/gominosyuusyuunituite/ の「ごみの出し方ガイドブック（R8.4.1）」（PDF）
    → 元データ/35_山口県/35502_阿武町/2026年度/ガイドブック.pdf

ガイドブックは画像（文字が取り出せない）で、品目の表（184行）を画像から書き写したのが、このフォルダの 品目例.tsv（品名・収集品目・備考）。
ガイドブックが新しくなったら、画像を見て 品目例.tsv を直す（calendar.py の GUIDE_MD5 で、変わったことが分かる）。
  「〃」の行は、上の行の品名（かっこの前）に、その行のかっこをつける（「油のボトル(プラ)」の下の「〃(ビン)」→「油のボトル（ビン）」）。
  備考の「(→P.6)」は「（ガイドブック6ページ）」にする。

区分（アプリ）：可燃 → 可燃、不燃 → 不燃、プラマーク → プラ、カン → カン、ビン → ビン、ペット → ペット、古紙類 → 古紙、大型 → 大型、
  表の「問」（回収窓口あり。町では収集しない）→ 回収窓口、「-」（受入不可など。町では収集しない）→ ×。
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

CODE = "35502"
TSV = Path(__file__).with_name("品目例.tsv")
CATS = {"可燃": "可燃", "不燃": "不燃", "プラマーク": "プラ", "カン": "カン", "ビン": "ビン", "ペット": "ペット",
        "古紙類": "古紙", "大型": "大型", "問": "回収窓口", "-": "×"}


def zen(t):
    t = unicodedata.normalize("NFKC", t).strip()
    return t.replace("(", "（").replace(")", "）")


def read_rows():
    rows, prev = [], ""
    for line in TSV.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, cat, note = (line.split("\t") + ["", ""])[:3]
        name = zen(name)
        if name.startswith("〃"):
            name = prev.split("（")[0] + name[1:].strip()
        prev = name
        note = re.sub(r"（→P\.(\d+)）", r"（ガイドブック\1ページ）", zen(note)).replace(" ", "。")
        rows.append({"name": name, "cat": cat.strip(), "note": note})
    return rows


def main():
    m = M.munis([CODE])[0]
    rows = read_rows()
    unknown = [f"「{r['name']}」（{r['cat']}）" for r in rows if r["cat"] not in CATS]
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    items = [[r["name"], CATS[r["cat"]], kana.yomi(re.sub(r"（.*?）", "", r["name"])), r["note"]] for r in rows]
    if len(items) != 184:
        print(f"  ！ 品目が {len(items)} 件（令和8年度は 184）。品目例.tsv を直したなら README の数も直す")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    m.data_dir.mkdir(parents=True, exist_ok=True)
    (m.data_dir / "items.js").write_text(
        f"// 山口県 阿武町（35502）の品目検索のデータ（{len(items)}件）\n"
        "// 町の「阿武町ごみの出し方ガイドブック」（令和8年度）の「分別に迷う品目例」から作ったファイルです（画像から書き写した 品目例.tsv）。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35502_abu/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        f'gomiData("{CODE}", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    cnt = collections.Counter(x[1] for x in items)
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")
    print("　" + "、".join(f"{k} {v}" for k, v in cnt.most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
