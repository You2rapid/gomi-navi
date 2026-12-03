"""山口県 柳井市（35212）：オープンデータ「ゴミの分別方法一覧」（CSV）から品目検索のデータ（data/35_yamaguchi/35212_yanai/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35212_yanai/make_items.py
元：山口県オープンデータカタログサイト「【柳井市】ゴミの分別方法一覧（令和6年3月15日時点）」（CC BY）の CSV
    → 元データ/35_山口県/35212_柳井市/オープンデータ/garbage_separation.csv（.meta.json つき）
    取り直すとき：python -c で tools/lib/opendata.py の fetch（README のとおり）

CSV の列：品目・分別区分・注意点・料金種別・料金・料金備考・備考。
分別区分 → アプリの区分は下の CATS。知らない分別区分が出たら止める。
注意（アプリの4つ目）には、CSV の注意点・備考と、粗大ごみの料金（「粗大ごみ収集券」の金額）を入れる。
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

CSV = "オープンデータ/garbage_separation.csv"
CATS = {"可燃ごみ": "可燃", "不燃ごみ": "不燃", "カン・金属類": "カン金属", "ビン・乾電池": "ビン電池", "ペットボトル": "PET",
        "古紙": "古紙", "粗大ごみ（戸別収集）": "粗大", "粗大ごみ（自己搬入）": "粗大持込", "収集できないごみ": "×"}
# 区分ごとに、どの品目にも同じに書いてある備考（区分の説明に書いたので、品目の注意には入れない）
SAME_NOTE = {"カン金属", "古紙", "粗大"}


def main():
    m = M.munis(["35212"])[0]
    path = m.src_dir / CSV
    rows = list(csv.DictReader(path.open(encoding="cp932")))
    head = "ゴミの分別方法_"
    items, unknown, seen = [], [], set()
    common = {}
    for r in rows:
        c = CATS.get(r[head + "分別区分"].strip())
        if c in SAME_NOTE:
            common.setdefault(c, set()).add(r[head + "備考"].strip() + "|" + (r[head + "注意点"].strip() if c == "粗大" else ""))
    for c, v in common.items():
        if len(v) != 1:
            raise SystemExit(f"{c} の備考が品目ごとにちがいます（SAME_NOTE を直す）：{v}")
    for r in rows:
        name = r[head + "品目"].strip()
        cat = r[head + "分別区分"].strip()
        c = CATS.get(cat)
        if not c:
            unknown.append(f"{name}（{cat}）")
            continue
        notes = []
        if c != "粗大":
            notes.append(r[head + "注意点"].strip())
        if c not in SAME_NOTE:
            notes.append(r[head + "備考"].strip())
        fee, yen = r[head + "料金種別"].strip(), r[head + "料金"].strip()
        if c == "粗大":
            if fee != "有料" or not yen.isdigit():
                raise SystemExit(f"{name}：粗大ごみの料金が読めません（{fee} {yen}）")
            notes.append(f"粗大ごみ収集券 {int(yen):,}円")
        elif c == "粗大持込":
            notes.append(f"自己搬入（{fee}。{r[head + '料金備考'].strip().rstrip('。')}）")
        note = "。".join(x.rstrip("。") for x in notes if x)
        if (name, c) in seen:
            continue
        seen.add((name, c))
        items.append([name, c, kana.yomi(name.split("（")[0]) or kana.yomi(name), note])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 190:
        raise SystemExit(f"品目が {len(items)} 件しかありません（CSV の形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 柳井市（35212）の品目検索のデータ（{len(items)}件）\n"
        "// 山口県オープンデータカタログサイト「【柳井市】ゴミの分別方法一覧（令和6年3月15日時点）」（CC BY）の CSV から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35212_yanai/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35212", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
