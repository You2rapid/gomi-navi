"""千葉県 松戸市（12207）：品目検索のデータ（items.js）を作る。

元：市のページ「家庭ごみの分別早見表」（あ行〜ら行・わ の10ページ。HTML の表）
    https://www.city.matsudo.chiba.jp/kurashi/gomi_shinyou/hayamihyou/index.html
    → 元データ/12_千葉県/12207_松戸市/分別の冊子/<ページの名前>.html（a-gyo.html … ra-gyo_wa.html）
    列：品目例・分別区分・備考。

  ・分別区分の名前をアプリの区分にする（AREA）。「不燃ごみ/粗大ごみ」のように2つ以上あるものは、最初の区分にして、
    注意の頭に「不燃ごみまたは粗大ごみ。」と書く（くわしい分け方は備考のとおり）。
  ・「※不燃ごみ・資源ごみの日に回収」（枝・落ち葉・草）は、不燃ごみの区分にして、注意の頭に「不燃ごみ・資源ごみの日に収集。」と書く
    （カレンダーには「剪定枝・落葉・草は不燃ごみの日に収集」、市のページには「当分の間「不燃ごみ」・「資源ごみ」の日に収集」とある）。
  ・「回収協力店へ」（ペットボトル）・「直接持ち込み」・「※集積所には出せません」は「拠点」（集積所に出さないもの）、
    「※市では取り扱いません」「※道路維持課へ相談してください」などは「×」。
使い方：python gomiappV3.1/tools/munis/12_chiba/12207_matsudo/make_items.py
"""
import html as H
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12207_松戸市" / "分別の冊子"
PAGES = ["a-gyo", "ka-gyo-ka_ki", "ka-gyo-ku_ko", "sa-gyo", "ta-gyo", "na-gyo", "ha-gyo", "ma-gyo", "ya-gyo", "ra-gyo_wa"]
# 市の分別区分の名前 → (アプリの区分, 注意に書く名前)
AREA = [
    (r"可燃ごみ", "可燃", "可燃ごみ"),
    (r"不燃ごみ", "不燃", "不燃ごみ"),
    (r"有害ごみ", "有害", "有害ごみ"),
    (r"資源ごみ[（(]紙類・布類[)）]", "紙布", "資源ごみ（紙類・布類）"),
    (r"資源ごみ[（(]ビン類・缶類[)）]", "ビン缶", "資源ごみ（ビン類・缶類）"),
    (r"リサイクルするプラスチック(ごみ)?", "リプラ", "リサイクルするプラスチック"),
    (r"その他のプラスチックなど(の)?ごみ", "他プラ", "その他のプラスチックなどのごみ"),
    (r"粗大ごみ", "粗大", "粗大ごみ"),
    (r"廃食油回収モデル事業", "拠点", "廃食油回収モデル事業"),
    (r"回収協力店へ", "拠点", "回収協力店へ"),
    (r"直接持ち込み", "拠点", "直接持ち込み"),
    (r"※集積所には出せません", "拠点", "集積所には出せません"),
    (r"市が収集しない・できないごみ|市では収集しない、できないごみ", "×", "市が収集しない・できないごみ"),
    (r"※(松戸)?市(では|で)取り扱い(ません|できません)。?", "×", "市では取り扱いません"),
    (r"※道路維持課へ相談してください", "×", "道路維持課へ相談"),
]
# 読みの直し（pykakasi では読みちがえるもの）
YOMI = {}


def cell_text(c):
    s = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", c)))
    return s.replace("\xa0", " ").replace("\r", "")


def clean(s):
    s = re.sub(r"[ \t　]+", " ", s)
    s = re.sub(r"\s*\n\s*", "。", s.strip())
    return re.sub(r"。+", "。", s).replace("。。", "。").strip(" 。")


def area(name):
    for pat, c, label in AREA:
        if re.fullmatch(pat, name.strip()):
            return c, label
    raise SystemExit(f"分別区分「{name}」がわかりません")


def yomi(name):
    base = re.split(r"[（(]", name)[0] or name
    return YOMI.get(base) or kana.yomi(base)


def rows():
    out = []
    for p in PAGES:
        t = (SRC / f"{p}.html").read_text(encoding="utf-8")
        for tb in re.findall(r"<table.*?</table>", t, re.S):
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
                c = [cell_text(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                if not c or c[0].strip() == "品目例":
                    continue
                if len(c) not in (2, 3):
                    raise SystemExit(f"{p}：表の行が読めません {c}")
                out.append((clean(c[0]).replace("。", ""), c[1].strip(), clean(c[2]) if len(c) > 2 else ""))
    return out


def items():
    out = []
    for name, kubun, note in rows():
        if not name:
            continue
        if kubun.startswith("※不燃ごみ・資源ごみの日に"):
            c, head = "不燃", "不燃ごみ・資源ごみの日に収集。"
        else:
            parts = [area(x) for x in re.split(r"\s*/\s*", kubun.replace("\n", "")) if x.strip()]
            c = parts[0][0]
            head = "または".join(lb for _, lb in parts) + "。" if len(parts) > 1 else ""
            if c in ("×", "拠点") and len(parts) == 1 and not note:
                note = parts[0][1]
        d = head + note
        out.append([name, c, yomi(name)] + ([d] if d else []))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12207"])[0]
    out = items()
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 松戸市（12207）の品目検索のデータ（{len(out)}件）\n"
        "// 松戸市のページ「家庭ごみの分別早見表」（あ行〜わ、2025年4月1日更新）。"
        "tools/munis/12_chiba/12207_matsudo/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12207", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    from collections import Counter
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
