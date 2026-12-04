"""神奈川県 川崎市（14130）：品目検索のデータ（items.js）を作る。

元：市のページ「ごみの分別に迷ったら」（あ〜わ行の HTML の表。列：品目・分別区分・出し方のポイント）
    https://www.city.kawasaki.jp/kurashi/category/261-1-10-2-0-0-0-0-0-0.html
    → 元データ/14_神奈川県/14130_川崎市/分別の冊子/分別に迷ったら.html
  （パンフレット「資源物とごみの分け方・出し方」（令和8年2月）の分別一覧は画像だけの PDF なので使わない。市のページが先：決まり A4）

  ・「分別区分」に区分がいくつも書いてあるもの（「小物金属または粗大ごみ」など）は、いちばん先に書いてある区分をアプリの区分にして、
    注意の頭に「区分：小物金属または粗大ごみ。」と市の書き方のまま書く。
  ・表の「出し方のポイント」が2行に分かれている品目（rowspan）は、1つの注意にまとめる。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14130_kawasaki/make_items.py
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14130_川崎市" / "分別の冊子" / "分別に迷ったら.html"

# 分別区分の言葉 → アプリの区分（文の中でいちばん先に出てくるものを使う）
WORDS = [
    ("普通ごみ", "普通"), ("小物金属", "小物"), ("粗大ごみ受付センター", "粗大"), ("粗大ごみ", "粗大"),
    ("プラスチック資源", "プラ"), ("ミックスペーパー", "MP"), ("缶ペットボトル", "缶びん"), ("空き缶", "缶びん"),
    ("空きびん", "缶びん"), ("使用済み乾電池", "缶びん"), ("資源集団回収", "集団"), ("拠点回収", "×"),
    ("市では収集しません", "×"), ("処理困難物", "×"), ("生活環境事業所", "×"), ("購入店", "×"),
]
SIMPLE = {"普通ごみ", "小物金属", "粗大ごみ", "プラスチック資源", "ミックスペーパー", "缶ペットボトル", "空きびん", "使用済み乾電池", "資源集団回収"}


def clean(s):
    s = re.sub(r"<br\s*/?>", "／", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"[ \t　]+", " ", s).strip(" ／")
    return re.sub(r"(／\s*)+", "／", s)


def cat_of(text):
    best = None
    for w, c in WORDS:
        i = text.find(w)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, c)
    if not best:
        raise SystemExit(f"分別区分「{text}」の区分がわかりません")
    return best[1]


def items():
    t = SRC.read_text(encoding="utf-8")
    out = []
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if not cells or cells[0] == "品目":
                continue
            if len(cells) == 1:          # 上の品目の「出し方のポイント」の2行目（rowspan）
                if cells[0]:
                    out[-1][3] = (out[-1][3] + "。" if out[-1][3] and not out[-1][3].endswith("。") else out[-1][3]) + cells[0]
                continue
            if len(cells) != 3:
                raise SystemExit(f"表の行が読めません：{cells}")
            name, how, note = cells
            c = cat_of(how)
            head = "" if how in SIMPLE else f"区分：{how.replace('／', ' ')}。"
            out.append([name, c, kana.yomi(re.split(r"[（(]", name)[0] or name).replace("っっ", "っ"), head + note])
    return [x if x[3] else x[:3] for x in out]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14130"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 川崎市（14130）の品目検索のデータ（{len(out)}件）\n"
        "// 川崎市のページ「ごみの分別に迷ったら」の表。tools/munis/14_kanagawa/14130_kawasaki/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14130", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
