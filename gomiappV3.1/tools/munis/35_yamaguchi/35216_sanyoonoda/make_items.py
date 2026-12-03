"""山口県 山陽小野田市（35216）：「50音順ごみ分別早見表」（市のページの表）から品目検索のデータ（data/35_yamaguchi/35216_sanyoonoda/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35216_sanyoonoda/make_items.py
元：市のサイト「50音順ごみ分別早見表」（https://www.city.sanyo-onoda.lg.jp/soshiki/14/gomibunbetu.html、2026年10月1日更新）
    → 元データ/35_山口県/35216_山陽小野田市/分別の冊子/50音順ごみ分別早見表.html
    （同じ内容の PDF：50音順ごみ分別早見表.pdf。ページの表のほうが読みやすいので、表を使う）
表の列：音順（あ・い…の見出し）｜品目｜分別｜注意事項。
分別が空の行は、注意事項が「市では収集不可」「販売店・専門業者へご相談を」で始まるものと、波板（材質不明・スレートは収集不可）を「市で収集できないもの」にする。
それ以外の分別が空の行（ホイール・肥料）は、区分が書いていないので入れない（推測しない）。
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

# 分別（早見表の書き方）→ アプリの区分（city.js の cats）
CATS = {
    "燃やせるごみ": "可燃", "燃やせないごみ": "不燃", "空びん": "びん",
    "古紙類": "古紙ペット", "ペットボトル": "古紙ペット",
    "空かん": "かん布発泡", "古着・布類": "かん布発泡", "発泡スチロール": "かん布発泡",
    "大型ごみ": "大型", "リサイクル家電": "家電", "パソコン": "パソコン",
    "使用済小型家電リサイクルボックス": "小型家電",
    "電池回収ボックス": "電池", "充電式電池回収ボックス": "電池",
    "環境衛生センターへ持込のみ": "持込",
}
# 区分が2つ以上の品目をまとめた区分：どれとして出すかを注意に書く
SUB = {"古紙類", "ペットボトル", "空かん", "古着・布類", "発泡スチロール", "電池回収ボックス", "充電式電池回収ボックス"}


def cell(t):
    t = re.sub(r"<br ?/?>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return [x.strip() for x in t.replace("　", " ").split("\n") if x.strip()]


def main():
    m = M.munis(["35216"])[0]
    src = m.src_dir / "分別の冊子" / "50音順ごみ分別早見表.html"
    page = src.read_text(encoding="utf-8")
    items, unknown, skipped, seen = [], [], [], set()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        tds = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        if len(tds) != 4:
            continue
        _, name, cat, note = (cell(x) for x in tds)
        name, cat = " ".join(name), "".join(cat)
        if not name or name.startswith("品目"):
            continue
        note = "。".join(x.rstrip("。") for x in note)
        if not cat:
            if note.startswith(("市では収集不可", "販売店・専門業者へご相談を")) or (name.startswith("波板") and "市では収集不可" in note):
                c = "×"
            else:
                skipped.append(f"{name}（{note}）")
                continue
        else:
            c = CATS.get(cat)
            if not c:
                unknown.append(f"{name}（{cat}）")
                continue
            if cat in SUB:
                note = f"〔{cat}〕として出す" + ("。" + note if note else "")
        if (name, c) in seen:
            continue
        seen.add((name, c))
        items.append([name, c, kana.yomi(name), note])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない分別があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 500:
        raise SystemExit(f"品目が {len(items)} 件しかありません（ページの形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 山陽小野田市（35216）の品目検索のデータ（{len(items)}件）\n"
        "// 山陽小野田市「50音順ごみ分別早見表」（2026年10月1日更新・市のページの表）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35216_sanyoonoda/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35216", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")
    for s in skipped:
        print("  入れなかった（分別が空）：" + s)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
