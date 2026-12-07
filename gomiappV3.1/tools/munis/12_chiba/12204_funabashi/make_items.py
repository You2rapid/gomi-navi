"""千葉県 船橋市（12204）：品目検索のデータ（items.js）を作る。

元：市のページ「50音別ごみ分別一覧表」の Excel 版（全一覧、xlsm）
    https://www.city.funabashi.lg.jp/kurashi/gomi/001/5353.html
    https://www.city.funabashi.lg.jp/kurashi/gomi/001/5353_d/fil/all.xlsm
    → 元データ/12_千葉県/12204_船橋市/分別の冊子/all.xlsm（シート「全一覧」。更新：2026（令和8）年11月15日）
    列：頭文字・品目・収集ステーションへ（可燃・不燃・資源・有価）・粗大・備考。出す区分に「○」。
    （シート「対照用（190215）」は古い一覧なので使わない）

  ・「○」の区分をアプリの区分にする。「○」が2つ以上あるもの（可燃と粗大など）は、最初の区分（可燃→不燃→資源→有価→粗大の順）にして、
    注意の頭に「可燃ごみまたは粗大ごみ。」のように書く（くわしい分け方は備考のとおり）。
  ・「○」がないものは、備考の1行目で「リサイクル制度等で回収するごみ」→ リサイクル、ほか（市では収集しないごみ・メーカーへ など）→ ×。
  ・不燃の列の「※」（化粧品のビンのマニキュアのビン）は、備考に書いてあるので区分にしない。
使い方：python gomiappV3.1/tools/munis/12_chiba/12204_funabashi/make_items.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402
import xlsx  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12204_船橋市" / "分別の冊子" / "all.xlsm"
SHEET = "全一覧"
COLS = [(2, "可燃", "可燃ごみ"), (3, "不燃", "不燃ごみ"), (4, "資源", "資源ごみ"), (5, "有価物", "有価物"), (6, "粗大", "粗大ごみ")]


def clean(s):
    return re.sub(r"\s+", " ", str(s).replace("\n", "。").replace("。。", "。")).strip(" 。")


# 読みの直し（pykakasi では読みちがえるもの）
YOMI = {"額・額縁": "がく・がくぶち"}


def yomi(name):
    # かっこの中（材質など）は読みにしない（アプリは品名そのものでも探すので）
    base = re.split(r"[（(]", name)[0] or name
    return YOMI.get(base) or kana.yomi(base)


def items():
    rows = xlsx.sheets(SRC)[SHEET]
    head = next((i for i, r in enumerate(rows) if len(r) > 7 and r[1] == "品目" and r[7] == "備考"), None)
    if head is None or [x for x in rows[head + 1][2:6]] != ["可燃", "不燃", "資源", "有価"]:
        raise SystemExit(f"{SRC.name} の見出しがちがいます")
    out = []
    for r in rows[head + 2:]:
        r = (r + [""] * 10)[:10]
        name = re.sub(r"\s*\n\s*", "", r[1]).strip()     # 品目名の中の改行（「ウォーターサーバー用の↵ペットボトル」）は消す
        if not name:
            continue
        marks = [(c, label) for i, c, label in COLS if r[i].strip() == "○"]
        note = clean(r[7])
        extra = clean(r[9])
        if extra:
            note = (note + "。" if note else "") + extra
        if marks:
            c = marks[0][0]
            head_txt = "または".join(label for _, label in marks) + "。" if len(marks) > 1 else ""
        else:
            first = r[7].split("\n")[0]
            c = "リサイクル" if first.startswith("リサイクル制度等で回収するごみ") else "×"
            head_txt = ""
            if not note:
                raise SystemExit(f"「{name}」に区分も備考もありません")
        d = head_txt + note
        out.append([name, c, yomi(name)] + ([d] if d else []))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12204"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 船橋市（12204）の品目検索のデータ（{len(out)}件）\n"
        "// 船橋市のページ「50音別ごみ分別一覧表」の Excel 版（全一覧、2026（令和8）年11月15日更新）。"
        "tools/munis/12_chiba/12204_funabashi/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12204", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
