"""山口県 長門市（35211）：「ごみの分け方・出し方（冊子版）」の「ごみ分別早見表（50音順）」から品目検索のデータ（data/35_yamaguchi/35211_nagato/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35211_nagato/make_items.py
元：山口県オープンデータカタログサイト「【長門市】ゴミの分別方法一覧」（CC BY）の
    「【長門市】令和8年度版「ごみの分け方・出し方」（冊子版）.pdf」（表紙は「令和７年度改定版」。市のページの冊子版と同じファイル）
    → 元データ/35_山口県/35211_長門市/オープンデータ/分け方出し方_冊子版_R8.pdf
早見表は 22〜33ページ（PDF の 23〜34枚目）。1ページに「品目｜分別区分」が左右2列。品目が2行のもの（「（プラスチック製）」など）は、
分別区分の行に近いほうにつける。分別区分が2行のもの（「メーカー／引渡※」）はつなぐ。
分別区分の「※」は「拠点回収も実施している」印（冊子18ページ）。

分別区分「資源」は、冊子の「資源ごみ」のページ（9ページ：ビン・缶・ペットボトル、10ページ：古紙・衣類、16ページ：電池類）の
どれにあたるかを、下の SHIGEN に品目ごとに書いた（収集日がちがうため。書いていない品目が出たら止める）。
"""
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

PDF = "オープンデータ/分け方出し方_冊子版_R8.pdf"
PAGES = range(22, 34)          # PDF の 0 から数えたページ（冊子の 22〜33ページ）

# 分別区分（「※」をのぞく）→ アプリの区分
CATS = {"燃える": "可燃", "燃えない": "不燃", "プラ": "プラ", "紙": "紙容器", "古紙類": "古紙衣類", "古紙": "古紙衣類",
        "衣類": "古紙衣類", "粗大": "粗大", "家電": "家電", "処理困難": "×", "拠点回収": "拠点", "メーカー引渡": "メーカー",
        "生活環境課までお持ち下さい（拠点）": "拠点"}
# 「資源」の品目 → 冊子の資源ごみのページの区分
SHIGEN_BIN = ["空き缶", "アルミ缶", "一升びん", "カセットボンベ（卓上）", "菓子缶", "缶（菓子、茶、海苔、粉ミルクなど）", "缶（スチール缶）",
              "缶ジュースの缶", "缶づめの上フタ", "缶づめの缶", "ガラスびん", "缶", "牛乳びん", "薬のビン（のみ薬）", "酒カップのビン",
              "酒びん", "ジュースびん", "スチール缶", "スプレー缶（液体以外）", "茶筒（金属）", "調味料の缶・びん", "ドリンクびん",
              "入浴剤の袋・容器（缶製容器）", "海苔のビン・缶", "ビールびん", "びん類", "ペットボトル", "ミルク缶"]
SHIGEN = {**{n: "びん缶ペット" for n in SHIGEN_BIN},
          "衣類（肌着、ストッキング類以外）": "古紙衣類", "着物": "古紙衣類",      # 10ページ「衣類」
          "牛乳パック": "古紙衣類",                                              # 10ページ「牛乳パックなどの内側が白色のパック類」
          "ボタン電池": "電池", "モバイルバッテリー": "電池"}                       # 16ページ「資源ごみ（電池類）」
STAR = "拠点回収もしています（冊子18ページ）"
NOTE = {"メーカー": "製造メーカーへ問い合わせる",
        "拠点": "拠点でのみ回収しているもの（冊子18ページ）", "×": "市の処理施設で処理できないもの。製造元・販売元などへ問い合わせる"}


def lines_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if t:
                out.append((ln["bbox"], t))
    return out


def rows_of(page, top=60):
    L = lines_of(page)
    rows = []
    for x0, x1, c0, c1 in [(65, 232, 232, 300), (325, 490, 490, 560)]:
        def inside(bb, a, b):
            return a <= (bb[0] + bb[2]) / 2 < b and top < bb[1] < 785
        cats = sorted([(bb, t) for bb, t in L if inside(bb, c0, c1) and t != "分別区分"], key=lambda z: z[0][1])
        merged = []
        for bb, t in cats:              # 2行の分別区分をつなぐ
            if merged and bb[1] - merged[-1][0][1] < 15:
                pb, pt = merged[-1]
                merged[-1] = ((pb[0], pb[1], pb[2], bb[3]), pt + t)
            else:
                merged.append((bb, t))
        names = [(bb, t) for bb, t in L if inside(bb, x0, x1) and t != "品目"]
        groups = [[] for _ in merged]
        for bb, t in names:
            cy = (bb[1] + bb[3]) / 2
            i = min(range(len(merged)), key=lambda k: abs((merged[k][0][1] + merged[k][0][3]) / 2 - cy))
            groups[i].append((bb[1], t))
        for (bb, t), g in zip(merged, groups):
            rows.append(("".join(x for _, x in sorted(g)), t))
    return rows


def main():
    m = M.munis(["35211"])[0]
    doc = pymupdf.open(m.src_dir / PDF)
    items, unknown, seen = [], [], set()
    for pno in PAGES:
        for name, cat in rows_of(doc[pno], 330 if pno == 22 else 60):   # 22ページの上は「早見表の見方」
            name = re.sub(r"\s+", "", name).replace("AC", "AC ")
            star = cat.endswith("※")
            cat = cat.rstrip("※")
            if not name:
                unknown.append(f"（品目なし：{cat}）")
                continue
            if cat == "資源":
                c = SHIGEN.get(name)
            else:
                c = CATS.get(cat)
            if not c:
                unknown.append(f"{name}（{cat}）")
                continue
            head = "生活環境課へ持っていく（拠点回収）" if cat.startswith("生活環境課") else NOTE.get(c, "")
            note = "。".join(x for x in (head, STAR if star else "") if x)
            if (name, c) in seen:
                continue
            seen.add((name, c))
            items.append([name, c, kana.yomi(re.sub(r"（.*?）", "", name)) or kana.yomi(name), note])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS・SHIGEN に足す）：" + "、".join(unknown))
    if len(items) < 850:
        raise SystemExit(f"品目が {len(items)} 件しかありません（冊子の形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 長門市（35211）の品目検索のデータ（{len(items)}件）\n"
        "// 長門市「ごみの分け方・出し方（冊子版）」のごみ分別早見表（50音順）（山口県オープンデータカタログサイト「【長門市】ゴミの分別方法一覧」、CC BY）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35211_nagato/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35211", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
