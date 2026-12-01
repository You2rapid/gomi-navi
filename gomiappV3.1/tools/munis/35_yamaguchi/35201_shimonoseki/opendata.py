"""山口県 下関市（35201）：オープンデータから品目検索のデータ（data/35_yamaguchi/35201_shimonoseki/items.js）を作る。

このファイルのきまり（どの自治体も同じ形。tools/update_opendata.py から使う）:
  DATASETS  … 使うオープンデータ（用途・データセットのページ・保存する名前・どのファイルか）
              保存先は 元データ/<県>/<自治体>/オープンデータ/
  build(src) … src（上のフォルダ）のファイルからアプリのデータを作って書く。作ったものの説明（文字列のリスト）を返す

元：山口県オープンデータカタログサイト「【下関市】ゴミの分別方法一覧」（CC BY、ファイルは 2024年4月版 352012_garbage_separation_202404.csv）
（「【下関市】ゴミ集積所一覧」は、市が公開していない。収集日のオープンデータもない）
"""
import csv
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

DATASETS = [
    {"use": "品目", "url": "https://yamaguchi-opendata.jp/ckan/dataset/352012_garbage_separation",
     "file": "garbage_separation.csv", "pick": lambda r: r["format"] == "CSV"},
]

# オープンデータの分別区分 → (アプリの区分, 注意の頭に書くこと)
CATS = {
    "燃やせるごみ": ("可燃", ""),
    "プラスチック製容器包装": ("プラ", ""),
    "びん･缶": ("びん缶", ""),
    "ペットボトル": ("ペット", ""),
    "新聞紙": ("古紙", "古紙の〔新聞紙〕として出す"),
    "雑誌類": ("古紙", "古紙の〔雑誌類〕として出す"),
    "ダンボール": ("古紙", "古紙の〔ダンボール〕として出す"),
    "燃やせないごみ": ("不燃", ""),
    "燃やせないごみ・有害ごみ㋑": ("不燃", ""),
    "有害ごみ㋐": ("有害", "有害ごみ㋐（水銀使用廃製品）"),
    "有害ごみ㋑": ("有害", "有害ごみ㋑（水銀使用廃製品以外）"),
    "粗大ごみ": ("粗大", ""),
    "特定家庭用機器": ("家電", ""),
    "": ("×", ""),
}
# 品名の「※」：しものせきごみ百科の50音順ごみ分別早見表の注のとおり（区分が燃やせないごみのときだけ書く）
STAR = "電池類を取りはずせない場合は「有害ごみ㋑」（30cm角未満の物に限る）"


def read_csv(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp932"):
        try:
            return list(csv.reader(io.StringIO(raw.decode(enc))))
        except UnicodeDecodeError:
            pass
    raise SystemExit(f"{path} の文字コードが読めません")


def clean_note(s):
    s = re.sub(r"[ 　]*P\d+(・\d+)*参照", "", s.strip())      # 冊子（2024年版）のページ番号は、今の冊子とちがうので外す
    s = re.sub(r"[ 　]+", "。", s.strip())
    return s.strip("。")


def build(src):
    src = Path(src)
    rows = read_csv(src / "garbage_separation.csv")
    head = rows[0]
    if head[2:5] != ["ゴミの品目", "分別区分", "注意点"]:
        raise SystemExit(f"CSV の見出しが思っていたものとちがいます：{head}")
    items, unknown, seen = [], [], set()
    for r in rows[1:]:
        n, cat, note = kana.letters(r[2]).strip(), r[3].strip(), clean_note(r[4])
        if not n:
            continue
        if cat not in CATS:
            unknown.append(f"{n}（{cat}）")
            continue
        c, pre = CATS[cat]
        star = n.endswith("※")
        n = n.rstrip("※ 　")
        parts = [p for p in (pre, STAR if star and c == "不燃" else "", note) if p]
        if c == "×" and not note:
            unknown.append(f"{n}（区分も注意も空）")
            continue
        key = (n, c)
        if key in seen:
            continue
        seen.add(key)
        items.append([n, c, kana.yomi(n), "。".join(parts)])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    m = M.munis(["35201"])[0]
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 下関市（35201）の品目検索のデータ（{len(items)}件）\n"
        "// 山口県オープンデータカタログサイト「【下関市】ゴミの分別方法一覧」（CC BY）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/update_opendata.py 35201 で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35201", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    return [f"品目 {len(items)}件（CSV {len(rows) - 1}行） → {m.data_dir / 'items.js'}"]
