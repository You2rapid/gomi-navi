"""山口県 上関町（35341）：「ごみ分別裏カレンダー令和8年度」（と祝島地区版）の表から品目検索のデータ
（data/35_yamaguchi/35341_kaminoseki/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35341_kaminoseki/make_items.py
元：町のページ「ごみ」 https://www.town.kaminoseki.lg.jp/ごみ.html の「ごみ分別裏カレンダー令和8年度」「…（祝島地区）」（PDF。画像）
    → 元データ/35_山口県/35341_上関町/分別の冊子/裏カレンダー.pdf・裏カレンダー_祝島.pdf

PDF は画像（文字が取り出せない）なので、表（ごみの種類・分別）を画像から書き写したのが、このフォルダの 分別表.tsv（249行）と 分別表_祝島.tsv（240行）。
裏カレンダーが新しくなったら、画像を見て TSV を直す。

区分：分別の文の中で、いちばん前に出てくることばで決める（「枠は金属類の日、ナイロン網は燃えるごみ」→ 空缶・金属類）。分別の文はそのまま注意に入れる。
  燃える… → 燃える、金属類・金属ごみ → 缶金属、ガラス・灰類・灰・ガラス → ガラス、リサイクルビン → ビン、古紙・紙パック → 古紙、
  ペットボトル回収ボックス → ペット、小型家電リサイクル → 小型家電、家電リサイクル → 家電、PCリサイクル → パソコン、粗大ごみ → 粗大、
  販売店・購入店 → ×、どれもない（「分別してから出す」）→ 分別。
祝島地区：分別の文が本土の表とちがう品目は、注意に「祝島地区：…」を足し、区分がちがえば、行の5つめに {"祝島": 札} を入れる
  （燃える・古紙・小型家電は祝島のカレンダーの札、ほかは ""＝カレンダーに日がない（随時・持ち込み））。祝島の表にない品目はそのまま。
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

CODE = "35341"
HERE = Path(__file__).parent
KEYS = [("小型家電リサイクル", "小型家電"), ("PCリサイクル", "パソコン"), ("家電リサイクル", "家電"), ("燃える", "燃える"),
        ("金属類", "缶金属"), ("金属ごみ", "缶金属"), ("ガラス・灰", "ガラス"), ("灰・ガラス", "ガラス"), ("リサイクルビン", "ビン"),
        ("古紙・紙パック", "古紙"), ("ペットボトル回収ボックス", "ペット"), ("粗大ごみ", "粗大"), ("販売店", "×"), ("購入店", "×"),
        ("祝島支所", "×"), ("祝島自治会", "祝島自治会"), ("缶・ビン置", "置き場")]
IWAI_LABEL = {"燃える": "燃える", "古紙": "古紙", "小型家電": "小型家電"}


def zen(t):
    t = unicodedata.normalize("NFKC", t).strip()
    return re.sub(r"\s+", " ", t.replace("(", "（").replace(")", "）"))


def classify(text):
    t = text.replace(" ", "")
    hits = [(t.find(k), i, c) for i, (k, c) in enumerate(KEYS) if k in t]
    return min(hits)[2] if hits else "分別"


def read(name):
    out = collections.OrderedDict()
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        item, text = line.split("\t")
        out[zen(item)] = zen(text)
    return out


def main():
    m = M.munis([CODE])[0]
    main_t, iwai = read("分別表.tsv"), read("分別表_祝島.tsv")
    items = []
    for name, text in main_t.items():
        c = classify(text)
        if c in ("祝島自治会", "置き場"):
            raise SystemExit(f"「{name}」：本土の表に祝島のことば（{text}）があります")
        note = text
        row = [name, c, kana.yomi(re.sub(r"（.*?）", "", name)), note]
        it = iwai.get(name)
        if it is not None and it != text:
            row[3] = f"{text}。祝島地区：{it}"
            ci = classify(it)
            label = IWAI_LABEL.get(ci, "")
            if ci != c:
                row.append({"祝島": label})
        items.append(row)
    only_iwai = [n for n in iwai if n not in main_t]
    if only_iwai:
        print("  祝島の表だけにある品目（入れていない）：" + "、".join(only_iwai))
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    m.data_dir.mkdir(parents=True, exist_ok=True)
    (m.data_dir / "items.js").write_text(
        f"// 山口県 上関町（35341）の品目検索のデータ（{len(items)}件）\n"
        "// 町の「ごみ分別裏カレンダー令和8年度」（と祝島地区版）の表から作ったファイルです（画像から書き写した 分別表.tsv・分別表_祝島.tsv）。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35341_kaminoseki/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意, {地域: 札}（地域で出す日がちがうとき）]\n"
        f'gomiData("{CODE}", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    cnt = collections.Counter(x[1] for x in items)
    print(f"品目 {len(items)}件（祝島で区分がちがう {sum(1 for x in items if len(x) > 4)}件）→ {m.data_dir / 'items.js'}")
    print("　" + "、".join(f"{k} {v}" for k, v in cnt.most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
