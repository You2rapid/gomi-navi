"""山口県 萩市（35204）：市のページ「ごみの分け方（50音順）」の表から品目検索のデータ（data/35_yamaguchi/35204_hagi/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35204_hagi/make_items.py
元：市のサイト「ごみの分け方（50音順）」（https://www.city.hagi.lg.jp/soshiki/32/h62019.html、2026年4月1日更新）
    → 元データ/35_山口県/35204_萩市/分別の冊子/ごみの分け方_50音順.html
表の列：（あ・い…の見出し）｜品目｜分別区分｜出し方・ワンポイント（出し方が空の行は列が2つ）。
分別区分「資源」は、地域によって出す日の分け方がちがう（萩・旭は資源ごみ①②、川上は①と②が別の日、ほかの地域は品目ごとの日）。
表には地域ごとの分け方が書いていないので、区分は表のとおり「資源ごみ」にする（推測で分けない）。
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

# 分別区分（表の書き方。空白をのぞく）→ アプリの区分（city.js の cats）
CATS = {"燃やせる": "可燃", "燃やせない": "不燃", "資源": "資源", "プラスチック製容器包装": "プラ", "大型": "大型",
        "陶器・ガラス類": "陶器ガラス", "有害ごみ": "有害", "家電４品目": "家電", "――": "×", "自己搬入可": "持込"}


def cell(t):
    t = re.sub(r"<br ?/?>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return [x.strip() for x in t.replace("　", " ").split("\n") if x.strip()]


def main():
    m = M.munis(["35204"])[0]
    page = (m.src_dir / "分別の冊子" / "ごみの分け方_50音順.html").read_text(encoding="utf-8")
    items, unknown, seen = [], [], set()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        tds = [cell(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        if len(tds) == 4:
            tds = tds[1:]
        if len(tds) == 2:
            tds.append([])
        if len(tds) != 3:
            continue
        name, cat, note = " ".join(tds[0]), "".join(tds[1]).replace(" ", ""), "。".join(x.rstrip("。") for x in tds[2])
        if not name or name.replace(" ", "").startswith("品目"):
            continue
        name = re.sub(r"(?<=[^\x00-\x7f]) (?=[^\x00-\x7f])", "", name)      # 「土 鍋」→「土鍋」
        c = CATS.get(cat)
        if not c:
            unknown.append(f"{name}（{cat}）")
            continue
        if (name, c) in seen:
            continue
        seen.add((name, c))
        items.append([name, c, kana.yomi(name), note])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない分別があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 600:
        raise SystemExit(f"品目が {len(items)} 件しかありません（ページの形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 萩市（35204）の品目検索のデータ（{len(items)}件）\n"
        "// 萩市「ごみの分け方（50音順）」（2026年4月1日更新・市のページの表）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35204_hagi/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35204", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
