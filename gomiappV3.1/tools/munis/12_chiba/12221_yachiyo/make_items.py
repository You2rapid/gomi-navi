"""千葉県 八千代市（12221）：品目検索のデータ（items.js）を作る。

元：市の「家庭から出る資源物・ごみの分け方検索」（https://www.city.yachiyo.lg.jp/garbage-item/search/search.php）の
    「分別区分でさがす」の10区分の結果のページ（search.php?ctg=1〜10&search=1）
    → 元データ/12_千葉県/12221_八千代市/分別の冊子/分け方検索/ctg1.html〜ctg10.html
    品目ごとに「分別区分」「排出場所」「出し方のポイント」「備考」がある（1つの品目は1つの区分だけ）。

  ・アプリの区分：可燃ごみ・不燃ごみ・有害ごみ はそのまま。びん類・缶・金属類・ペットボトル（資源物）は「びん・缶類・ペットボトル」、
    紙類・布類（資源物）は「紙・布類」（カレンダーの札と同じまとめ方）。拠点回収・粗大ごみはそのまま、処理不可は「×」。
  ・注意は「出し方のポイント」と「備考」（‐ は入れない）。
  ・読みは市の検索に読みがないので、品名から kana.yomi で作る。
使い方：python gomiappV3.1/tools/munis/12_chiba/12221_yachiyo/make_items.py
"""
import html as H
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12221_八千代市" / "分別の冊子" / "分け方検索"
CTG = {1: ("可燃ごみ", "可燃ごみ"), 2: ("不燃ごみ・有害ごみ", "不燃ごみ・有害ごみ"), 3: ("びん類（資源物）", "びん・缶類・ペットボトル"),
       4: ("缶・金属類（資源物）", "びん・缶類・ペットボトル"), 5: ("ペットボトル（資源物）", "びん・缶類・ペットボトル"),
       6: ("紙類（資源物）", "紙・布類"), 7: ("布類（資源物）", "紙・布類"), 8: ("拠点回収", "拠点回収"),
       9: ("粗大ごみ", "粗大ごみ"), 10: ("処理不可", "×")}


def clean(s):
    s = H.unescape(re.sub(r"<br\s*/?>", "\n", s))
    s = unicodedata.normalize("NFKC", re.sub(r"<[^>]+>", "", s)).strip()
    if s in ("‐", "-", "—", "─"):
        return ""
    parts = [re.sub(r"^[・\s]+", "", x).strip() for x in s.split("\n")]
    s = "。".join(x.rstrip("。") for x in parts if x)
    return s.replace("(", "（").replace(")", "）")


def items():
    out, names = [], set()
    for i, (label, cat) in CTG.items():
        t = (SRC / f"ctg{i}.html").read_text(encoding="utf-8")
        m = re.search(r"情報が(?:<span>)?(\d+)件", t)
        boxes = re.findall(r'<div class="garbage_result_box">(.*?)<div class="link">', t, re.S)
        if not m or int(m[1]) != len(boxes):
            raise SystemExit(f"ctg{i}.html の件数が合いません（{m and m[1]}・{len(boxes)}）")
        for b in boxes:
            name = clean(re.search(r'acc_title">(.*?)</h2>', b, re.S)[1])
            dd = {k: v for k, v in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", b, re.S)}
            if clean(dd["分別区分"]) != label:
                raise SystemExit(f"{name} の区分が {clean(dd['分別区分'])}（{label} のはず）")
            note = "。".join(x for x in (clean(dd.get("出し方のポイント", "")), clean(dd.get("備考", ""))) if x)
            if name in names:
                raise SystemExit(f"品名が2回あります：{name}")
            names.add(name)
            y = kana.yomi(re.split(r"[（(]", name)[0])
            out.append([name, cat, y] + ([note] if note else []))
    if len(out) < 1000:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    return sorted(out, key=lambda x: (x[2], x[0]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12221"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 八千代市（12221）の品目検索のデータ（{len(out)}件）\n"
        "// 八千代市「家庭から出る資源物・ごみの分け方検索」の分別区分ごとの結果。"
        "tools/munis/12_chiba/12221_yachiyo/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12221", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
