"""千葉県 浦安市（12227）：品目検索のデータ（items.js）を作る。

元：「ごみと資源物の分け方・出し方ルールブック」（2026年11月改訂、PDF）の50音の分別一覧（20〜29ページ）
    https://www.city.urayasu.lg.jp/todokede/gomi/dashikata/1004685.html
    → 元データ/12_千葉県/12227_浦安市/分別の冊子/2026pannfu.pdf
    表の列：頭の文字・ごみの種類・分別区分・出し方・ワンポイント（文字の PDF）。
    表の文字は、マスの形（find_tables）の中の字を行ごとに左から並べて読む（get_text の順だと句読点がずれるため）。

  ・区分は分別区分の最初の区分（燃やせるごみ・燃やせないごみ・有害ごみ・資源物・粗大ごみ・小型家電・市で処理できないもの・直接搬入対応のみ）。
    「資源物（燃やせるごみ）」のように（ ）でほかの区分もある品目は、注意の頭に「燃やせるごみになる場合もある」と書く。
  ・資源物は、出し方の文で「びん・缶・ペットボトル」か「紙類」か、それ以外（拠点回収など）かが分かれるので、区分は「資源物」のまま。
  ・「市で処理できないもの」は「×」、「直接搬入対応のみ」（クリーンセンターに自分で持ち込む）は「持ち込み」。読みは表にないので、ごみの種類から kana.yomi で作る。
使い方：python gomiappV3.1/tools/munis/12_chiba/12227_urayasu/make_items.py
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12227_浦安市" / "分別の冊子" / "2026pannfu.pdf"
CAT = {"燃やせるごみ": "燃やせるごみ", "燃やせないごみ": "燃やせないごみ", "有害ごみ": "有害ごみ", "資源物": "資源物",
       "粗大ごみ": "粗大ごみ", "市で処理できないもの": "×", "直接搬入対応のみ": "持ち込み", "小型家電": "小型家電"}


def cell_text(chars, r):
    if r is None:
        return ""
    cs = [(bb, c) for bb, c in chars if r[0] - 1 <= (bb[0] + bb[2]) / 2 <= r[2] + 1 and r[1] - 1 <= (bb[1] + bb[3]) / 2 <= r[3] + 1]
    cs.sort(key=lambda x: (round((x[0][1] + x[0][3]) / 2 / 4), x[0][0]))
    lines, last = [], None
    for bb, c in cs:
        y = (bb[1] + bb[3]) / 2
        if last is None or abs(y - last) > 3:
            lines.append("")
        lines[-1] += c
        last = y
    return lines


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", " ", s).strip()


def items():
    import pymupdf
    doc = pymupdf.open(SRC)
    out, seen = [], set()
    for page in doc:
        if "ごみの種類" not in page.get_text() or "分別区分" not in page.get_text():
            continue
        chars = [(c["bbox"], c["c"]) for b in page.get_text("rawdict")["blocks"] for ln in b.get("lines", [])
                 for s in ln["spans"] for c in s["chars"]]
        for t in page.find_tables().tables:
            for row in t.rows:
                cells = [cell_text(chars, c) for c in row.cells]
                if len(cells) != 4 or "".join(cells[1]) in ("",) or "".join(cells[0]) == "ごみの種類":
                    continue
                name = clean("".join(cells[1]))
                kinds = [clean(x) for x in cells[2] if clean(x)]
                note = clean("".join(cells[3]))
                allk = "".join(kinds)
                main = re.match(r"[^（]*", allk)[0]
                if main not in CAT:
                    raise SystemExit(f"{page.number + 1}ページ「{name}」の分別区分が読めません：{kinds}")
                rest = [x for x in re.split(r"[（）、]+", allk[len(main):]) if x]
                if rest:
                    note = f"{'・'.join(rest)}になる場合もある。{note}"
                if name in seen:
                    continue
                seen.add(name)
                y = kana.yomi(re.split(r"[（(]", name)[0])
                out.append([name, CAT[main], y] + ([note] if note else []))
    if len(out) < 400:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12227"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 浦安市（12227）の品目検索のデータ（{len(out)}件）\n"
        "// 浦安市「ごみと資源物の分け方・出し方ルールブック」（2026年11月改訂）の50音の分別一覧。"
        "tools/munis/12_chiba/12227_urayasu/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12227", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
