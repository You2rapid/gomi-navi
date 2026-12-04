"""神奈川県 川崎市（14130）：品目検索のデータ（items.js）を作る。

元：市のオープンデータ「ごみの分別オープンデータ（令和8年11月16日現在）」（CSV、Shift_JIS。川崎市ごみ分別アプリの分別データ）
    ページ「ごみ分別アプリを配信しています！」 https://www.city.kawasaki.jp/300/page/0000075059.html
    ファイル https://www.city.kawasaki.jp/300/cmsfiles/contents/0000075/75059/GarbageSortingList_ja.csv
    → 元データ/14_神奈川県/14130_川崎市/分別の冊子/GarbageSortingList_ja.csv
    ライセンス：クリエイティブ・コモンズ 表示（ページの表示は CC BY 4.0、市のオープンデータ利用規約は CC BY 2.1 JP）。出典表示で商用可。
    列：ID・頭文字・品目名・読み・類似語・出し方（一覧）・出し方（詳細）・出し方のポイント・URL1

  ・区分は「出し方（一覧）」。「出し方（詳細）」に別の区分があるもの（大きさで変わるものなど）は、注意の頭に
    「区分：小物金属または粗大ごみ。」と書く。「出し方（詳細）」が区分でない文のとき（4件）は、注意の頭に入れる。
  ・「その他」（家電リサイクル・市で収集しないもの・販売店に相談など、出し方がいろいろ）はアプリの区分「他」にする。
  ・読みは CSV の「読み」（かっこの前まで）。
  ・注意は「出し方のポイント」。「/」は区切りなので「。」か「／」でつなぐ。
    「令和8年4月から全市で「プラスチック資源」の収集を開始します／として収集します。収集曜日と収集場所は…」の文
    （1000件あまり）は、もう始まったことのお知らせで、ファイルが大きくなるのではぶく。
    「令和7年11月から充電式電池等の収集方法が変わります。」（もう変わった）もはぶく。
    リンクの文字「（WEBで見る）」もリンクがないのではぶく。
  ・items.js を小さくするため、注意の文は NFKC でそろえ、何度も出てくる長い文を意味を変えずに短くする（SHORT。
    「〜として出してください。」→「〜。」、小型家電・充電池の文、生活環境事業所の電話番号の一覧 → 画面の下のお問い合わせ先）。
    「区分：AまたはB。」は、注意の文にBの区分名が出てこないときだけ書く。
  ・類似語（ちがう言い方）は、items.js が大きくなりすぎるので入れない（品名で探す）。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14130_kawasaki/make_items.py
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14130_川崎市" / "分別の冊子" / "GarbageSortingList_ja.csv"
HEAD = ["ID", "頭文字", "品目名", "読み", "類似語", "出し方（一覧）", "出し方（詳細）", "出し方のポイント", "URL1"]

# 出し方（一覧）→ アプリの区分（city.js の cats）
CAT = {
    "普通ごみ": "普通", "空き缶・ペットボトル": "缶びん", "空きびん": "缶びん", "使用済み乾電池": "缶びん",
    "ミックスペーパー": "MP", "プラスチック資源": "プラ", "小物金属": "小物", "粗大ごみ": "粗大",
    "資源集団回収": "集団", "その他": "他",
}
DROP = [
    re.compile(r"令和8年4月から全市で「プラスチック資源」\s?(の収集を開始します|として収集します)。"
               r"(収集曜日と収集場所は「プラスチック製容器包装」と同じです。)?"),
    re.compile(r"令和7年11月から充電式電池等?の収集方法が変わります。"),
    re.compile(r"[（(]WEBで見る[）)]"),
]
# items.js を小さくするため、何度も出てくる長い文を、意味を変えずに短くする（上から順に）
SHORT = [
    (r"最?長辺30cm未満で、30cm×15cmの回収ボックスの投入口に入るものは小型家電として(も)?出すことができますので、回収にご協力ください。",
     "長辺30cm未満で回収ボックスの投入口（30cm×15cm）に入るものは、小型家電の回収にも出せます。"),
    (r"透明な袋に入れ、口をしっかり結び「充電池」等と貼り紙をして資源物の集積所に出してください。",
     "透明な袋に入れて口を結び、「充電池」などと貼り紙をして資源物集積所へ。"),
    (r"(内蔵している)?充電式電池が、破損・変形・膨張している場合は、他の電池と分けて透明な袋に入れ、「充電池膨張」等と貼り紙をして出してください。",
     "電池が破損・変形・膨張しているときは、ほかの電池と分けて透明な袋に入れ、「充電池膨張」などと貼り紙をする。"),
    (r"【生活環境事業所】/*川崎区にお住いの方/+川崎生活環境事業所[：:]044-266-5747/+幸区・中原区にお住いの方/+中原生活環境事業所[：:]044-411-9220/+"
     r"高津区・宮前区にお住いの方/+宮前生活環境事業所[：:]044-866-9131/+多摩区・麻生区にお住いの方/+多摩生活環境事業所[：:]044-933-4111",
     "（生活環境事業所の電話番号は、画面の下のお問い合わせ先）"),
    (r"として出してください", ""),
]


def tidy(s):
    s = s.replace("　", " ").strip()
    return re.sub(r"\s+", " ", s)


def note(text):
    text = unicodedata.normalize("NFKC", text).replace("㎝", "cm").replace("(", "（").replace(")", "）")
    for r in DROP:
        text = r.sub("", text)
    for a, b in SHORT:
        text = re.sub(a, b, text)
    parts = [tidy(p) for p in text.split("/")]
    out = ""
    for p in parts:
        if not p:
            continue
        if out and not out.endswith(("。", "）", "】")):
            out += "／"
        out += p
    return out


def items():
    rows = list(csv.reader(open(SRC, encoding="cp932", newline="")))
    if rows[0] != HEAD:
        raise SystemExit(f"CSV の列がかわりました（{rows[0]}）。make_items.py を直す")
    out, seen, unknown = [], set(), []
    for r in rows[1:]:
        if len(r) < 8 or not r[2].strip():
            continue
        name, yomi, kubun, more, point = tidy(r[2]), tidy(r[3]), tidy(r[5]), tidy(r[6]), r[7]
        c = CAT.get(kubun)
        if not c:
            unknown.append(f"{name}（{kubun}）")
            continue
        if name in seen:
            continue
        seen.add(name)
        d = []
        if more and more != kubun and more not in CAT:
            point = more + "/" + point
        d.append(note(point))
        if more in CAT and more != kubun and more not in d[0]:   # 別の区分のこともあるのに、注意に書いていないとき
            d.insert(0, f"区分：{kubun}または{more}。")
        y = re.split(r"[（(]", yomi)[0].strip() or kana.yomi(re.split(r"[（(]", name)[0] or name)
        if not re.fullmatch(r"[ぁ-ゖー・ 0-9０-９a-zA-Z]+", y):
            y = kana.yomi(y)
        row = [name, c, y, "".join(d)]
        out.append(row if row[3] else row[:3])
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない出し方があります（CAT に足す）：" + "、".join(unknown))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14130"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 川崎市（14130）の品目検索のデータ（{len(out)}件）\n"
        "// 川崎市のオープンデータ「ごみの分別オープンデータ（令和8年11月16日現在）」（クリエイティブ・コモンズ 表示）を改変して作った。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/14_kanagawa/14130_kawasaki/make_items.py で作り直す\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14130", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
