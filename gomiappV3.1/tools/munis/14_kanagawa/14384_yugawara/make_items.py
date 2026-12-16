"""神奈川県 湯河原町（14384）：品目検索のデータ（items.js）を作る。

元：パンフレット「ごみと資源の分け方・出し方（令和6年版）」の12〜19ページ「ごみ分別表（50音順）」（PDF。文字で読める）
    https://www.town.yugawara.kanagawa.jp/uploaded/attachment/13902.pdf
    → 元データ/14_神奈川県/14384_湯河原町/分別の冊子/13902.pdf
  湯河原町には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-16）。

読み方：表の列は 品名・分類・備考（字の x で分ける）。1行に1品目（字の高さでまとめる）。
  ・分類をアプリの区分にする（TO_CAT）。「×収集できません」は「町で収集しないもの」、布類・古着・小型家電・回収BOX は「拠点回収・回収ボックス」。
  ・備考の「「P7」」のようなパンフレットのページは取る。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14384_yugawara/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14384_湯河原町" / "分別の冊子" / "13902.pdf"
PAGES = range(11, 19)   # 12〜19ページ
TO_CAT = {
    "可燃ごみ": "可燃", "可燃ごみ・拠点回収": "可燃", "不燃ごみ": "不燃", "びん": "びん", "カン": "カン",
    "ダンボール": "資源", "紙パック": "資源", "ペットボトル": "資源", "新聞・雑かみ": "新聞", "粗大ごみ": "粗大",
    "×収集できません": "×", "布類・古着": "拠点", "小型家電": "拠点", "回収BOX設置": "拠点",
}
# 分別表と、パンフレット5ページ・収集カレンダーで区分がちがうもの → カレンダーにあわせる
NEWER = {"紙パック（牛乳などの飲料用）": ("資源", "分別表では「新聞・雑かみ」。パンフレット5ページと収集カレンダーでは「ダンボール・紙パック」（第2・4木曜日）。")}
YOMI = {"綿、綿入りのもの": "わた、わたいりのもの"}   # 読みの辞書がまちがえるもの
SAME = {"ダンボール", "ペットボトル", "可燃ごみ", "不燃ごみ", "びん", "カン", "粗大ごみ", "×収集できません"}


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi in PAGES:
        page = doc[pi]
        sp = []
        top = None
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    t = s["text"].strip()
                    if not t:
                        continue
                    if norm(t) == "品名":
                        top = s["bbox"][3]
                    sp.append((t, s["bbox"]))
        if top is None:
            raise SystemExit(f"{pi + 1}ページ：表の見出しがありません")
        lines = {}
        for t, (x0, y0, x1, y1) in sp:
            if y0 < top or y0 > 800 or x0 < 65:
                continue   # 見出し・ページ番号・50音の字
            k = next((k for k in lines if abs(k - y0) < 4), y0)
            lines.setdefault(k, []).append((x0, t))
        got = []
        for y in sorted(lines):
            cells = ["", "", ""]
            for x0, t in sorted(lines[y]):
                if x0 >= 500 and len(t) == 1:
                    continue   # ページの右はしの見出し（「分別表」の字）
                ci = 2 if x0 >= 295 else 1 if x0 >= 210 else 0
                cells[ci] += t
            if any(cells):
                got.append([y] + cells)
        # 備考が2行のとき、品名・分類は2行のまん中の高さにある。備考だけの行は、いちばん近い品名の行に足す
        named = [g for g in got if g[1]]
        for g in got:
            if not g[1]:
                if g[2]:
                    raise SystemExit(f"{pi + 1}ページ：品名がなく分類だけの行 {g}")
                near = min(named, key=lambda q: abs(q[0] - g[0]))
                near[3] = (near[3] + "。" + g[3]) if near[0] < g[0] else (g[3] + "。" + near[3])
        rows += [g[1:] + [pi + 1] for g in named]
    return rows


def items():
    out, seen = [], set()
    for name, c, note, p in read_rows():
        name, c, note = norm(name), norm(c), norm(re.sub(r"(?<=[^\x00-\x7f])[ 　]+(?=[^\x00-\x7f])", "。", note.strip()))
        if not name:
            raise SystemExit(f"{p}ページ：品名がない行 {c} {note}")
        if c not in TO_CAT:
            raise SystemExit(f"{p}ページ「{name}」：分類「{c}」が TO_CAT にありません")
        cat = TO_CAT[c]
        note = re.sub(r"「P\d+」", "", note)
        note = re.sub(r"。{2,}", "。", note).strip("。")
        if c not in SAME:
            note = f"{c}。{note}" if note else c
        if c in SAME and note == c:
            note = ""
        if note and note[-1] not in "。）」":
            note += "。"
        if name in NEWER:
            cat, note = NEWER[name][0], NEWER[name][1] + note.removeprefix(c + "。")
        if (name, cat) in seen:
            continue
        seen.add((name, cat))
        y = YOMI.get(name) or kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, cat, y, note] if note else [name, cat, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(" | ".join(map(str, r)))
        sys.exit()
    m = M.munis(["14384"])[0]
    out = items()
    rws = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 湯河原町（14384）の品目検索のデータ（{len(out)}件）\n"
        "// 湯河原町の「ごみと資源の分け方・出し方（令和6年版）」のごみ分別表（50音順）から。tools/munis/14_kanagawa/14384_yugawara/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14384", "items", /*ITEMS-START*/[\n' + ",\n".join(rws) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
