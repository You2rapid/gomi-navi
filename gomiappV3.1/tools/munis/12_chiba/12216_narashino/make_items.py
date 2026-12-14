"""千葉県 習志野市（12216）：品目検索のデータ（items.js）を作る。

元：市の「ごみの出し方50音別分類表」（あ行〜わ行の10ページ）
    https://www.city.narashino.lg.jp/kurashi/gomi/gomi/gomi_dashikata50/index.html
    → 元データ/12_千葉県/12216_習志野市/分別の冊子/50音別分類表/agyo.html 〜 wagyo.html
    表の列：品目・形態・材質等・ごみの種類・出し方/備考。1つの品目が形態で何行かに分かれるとき、品目のマスは rowspan でつながっている。

  ・品名は「品目（形態・材質等）」（形態がなければ品目だけ）。
  ・区分はごみの種類のまま（燃えるごみ・燃えないごみ・資源物・有害ごみ・粗大ごみ）。「市で処理できないごみ」は「×」、「雑がみ」は資源物。
  ・注意は出し方/備考。読みは市の表にないので、品目から kana.yomi で作る。
使い方：python gomiappV3.1/tools/munis/12_chiba/12216_narashino/make_items.py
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

SRC = M.SOURCES / "12_千葉県" / "12216_習志野市" / "分別の冊子" / "50音別分類表"
PAGES = ["agyo", "kagyo", "sagyo", "tagyo", "nagyo", "hagyo", "magyo", "yagyo", "ragyo", "wagyo"]
CAT = {"燃えるごみ": "燃えるごみ", "燃えないごみ": "燃えないごみ", "資源物": "資源物", "雑がみ": "資源物", "有害ごみ": "有害ごみ",
       "粗大ごみ": "粗大ごみ", "市で処理できないごみ": "×", "市で処理できないもの": "×"}


def clean(s):
    s = H.unescape(re.sub(r"<br\s*/?>", "。", s))
    s = unicodedata.normalize("NFKC", re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").strip()
    s = re.sub(r"\s+", " ", s).replace("(", "（").replace(")", "）")
    return re.sub(r"。+", "。", s).strip(" 。")


def table_rows(t):
    """rowspan をほどいた4列の行"""
    out = []
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        carry = {}                      # 列 → (のこりの行数, 値)
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            tds = re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", tr, re.S)
            if not tds:
                continue
            row, col = [], 0
            it = iter(tds)
            while col < 4:
                if col in carry and carry[col][0] > 0:
                    row.append(carry[col][1])
                    carry[col] = (carry[col][0] - 1, carry[col][1])
                    col += 1
                    continue
                td = next(it, None)
                if td is None:
                    break
                v = clean(td[1])
                rs = re.search(r'rowspan="(\d+)"', td[0])
                if rs and int(rs[1]) > 1:
                    carry[col] = (int(rs[1]) - 1, v)
                row.append(v)
                col += 1
            if len(row) != 4 or next(it, None) is not None:
                raise SystemExit(f"表の行が読めません：{row}")
            out.append(row)
    return out


def items():
    out, seen = [], set()
    for p in PAGES:
        for name, form, kind, note in table_rows((SRC / f"{p}.html").read_text(encoding="utf-8")):
            if name == "品目":
                continue
            if kind not in CAT:
                raise SystemExit(f"{p}.html「{name}」のごみの種類が読めません：{kind}")
            full = f"{name}（{form}）" if form else name
            if full in seen:
                continue
            seen.add(full)
            y = kana.yomi(re.split(r"[（(、・,]", name)[0])
            out.append([full, CAT[kind], y] + ([note] if note else []))
    if len(out) < 500:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12216"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 習志野市（12216）の品目検索のデータ（{len(out)}件）\n"
        "// 習志野市「ごみの出し方50音別分類表」。tools/munis/12_chiba/12216_narashino/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12216", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
