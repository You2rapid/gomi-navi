"""神奈川県 二宮町（14342）：品目検索のデータ（items.js）を作る。

元：町のページ「ごみの分別【品目名別索引】」の「ごみ分別索引（五十音順）」（令和7年7月版。PDF 39ページ、文字で読める）
    https://www.town.ninomiya.kanagawa.jp/mirai_dukuri/cmsfiles/contents/0000001/1464/sakuin_R07.07.pdf
    → 元データ/14_神奈川県/14342_二宮町/品目/sakuin_R07.07.pdf
  二宮町には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-16）。

読み方：表の列は №・品目・材質・分別区分・備考（見出しの位置から）。行は № の数字の高さ（ほかの字はいちばん近い № の行に入れる）。
  ・材質があれば品名のあとにかっこで足す（「アイスクリームカップ（紙製）」）。
  ・アプリの区分はカレンダーの凡例のまとまり（TO_CAT）。町の区分の名前がアプリの区分の名前とちがうときは注意の頭に入れる。
  ・戸別収集（有料）は「戸別収集（有料・予約）」、処理困難物・町で処分できないものなどは「町で収集しないもの」。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14342_ninomiya/make_items.py （--rows で読んだ行を見る）
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14342_二宮町" / "品目" / "sakuin_R07.07.pdf"
TO_CAT = {
    "可燃ごみ": "可燃", "廃食用油": "可燃", "剪定枝": "剪定", "容器プラ": "容器プラ", "ペットボトル": "ペット",
    "破砕ごみ": "破砕", "金属": "金属寝具", "寝具類": "金属寝具",
    "新聞・チラシ": "新聞雑誌", "雑誌・雑紙": "新聞雑誌", "新聞": "新聞雑誌", "チラシ": "新聞雑誌", "雑誌": "新聞雑誌", "雑紙": "新聞雑誌",
    "段ボール": "段ボール", "紙パック": "段ボール", "布類": "段ボール",
    "ビン": "ビン", "空き缶類": "缶", "家電類": "家電有害", "有害ごみ": "家電有害", "蛍光管類": "家電有害",
    "戸別収集": "戸別",
}
# 町で収集しないもの（索引の分別区分のまま注意の頭に入れる）
NOT = {"処理困難物", "購入店", "回収協力店", "拠点回収", "メーカーリサイクル", "PCリサイクル", "家電リサイクル", "産業廃棄物", "リサイクル", "その他"}
SAME = {"可燃ごみ", "剪定枝", "容器プラ", "ペットボトル", "破砕ごみ", "ビン", "空き缶類", "段ボール", "戸別収集"}


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi, page in enumerate(doc):
        sp = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    t = s["text"].strip()
                    if t:
                        x0, y0, x1, y1 = s["bbox"]
                        sp.append((t, x0, x1, (y0 + y1) / 2))
        hd = {t: (x0, x1) for t, x0, x1, y in sp if t in ("№", "品目", "材質", "分別区分", "備考")}
        if len(hd) < 5:
            raise SystemExit(f"{pi + 1}ページ：見出しがありません {hd}")
        top = min(y for t, x0, x1, y in sp if t == "№")
        c_no = hd["№"][1] + 12   # № の列の右はし
        nums = [(int(t), y) for t, x0, x1, y in sp if re.fullmatch(r"\d+", t) and x1 < c_no and y > top + 5]
        if not nums:
            continue
        c_mat = hd["材質"][0] - 30
        c_cat = (hd["材質"][1] + hd["分別区分"][0]) / 2 + 5
        c_note = hd["分別区分"][1] + 8
        cells = {n: [[], [], [], []] for n, y in nums}
        for t, x0, x1, y in sp:
            if y <= top + 5 or x1 < c_no or re.fullmatch(r"[あ-んア-ン]行|[\s　]*[あ-ん]\s*～.*", t):
                continue
            n, ny = min(nums, key=lambda q: abs(q[1] - y))
            if abs(ny - y) > 10:
                continue   # ページの下の字など
            ci = 3 if x0 >= c_note else 2 if x0 >= c_cat else 1 if x0 >= c_mat else 0
            cells[n][ci].append((y, x0, t))
        for n, ny in nums:
            name, mat, cat, note = ["".join(t for y, x, t in sorted(c)) for c in cells[n]]
            rows.append([n, name, mat, cat, note, pi + 1])
    ns = [r[0] for r in rows]
    if ns != list(range(1, len(ns) + 1)):
        bad = [(a, b) for a, b in zip(ns, ns[1:]) if b != a + 1]
        raise SystemExit(f"№ がとんでいます {bad[:5]}")
    return rows


def items():
    out, seen = [], set()
    for n, name, mat, c, d, p in read_rows():
        name, mat, c, note = norm(name), norm(mat), norm(c), norm(d)
        if mat and f"（{mat}）" not in name:   # 品名にもう材質が入っているときは足さない
            name = f"{name}（{mat}）"
        if c in TO_CAT:
            cat = TO_CAT[c]
        elif c in NOT:
            cat = "×"
        else:
            raise SystemExit(f"{p}ページ №{n}「{name}」：分別区分「{c}」がわかりません")
        if c not in SAME:
            note = f"{c}。{note}" if note else c
        if note and note[-1] not in "。）」":
            note += "。"
        if (name, cat) in seen:
            continue
        seen.add((name, cat))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, cat, y, note] if note else [name, cat, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(" | ".join(map(str, r)))
        sys.exit()
    m = M.munis(["14342"])[0]
    out = items()
    rws = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 二宮町（14342）の品目検索のデータ（{len(out)}件）\n"
        "// 二宮町の「ごみ分別索引（五十音順）」から。tools/munis/14_kanagawa/14342_ninomiya/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14342", "items", /*ITEMS-START*/[\n' + ",\n".join(rws) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
