"""神奈川県 大磯町（14341）：品目検索のデータ（items.js）を作る。

元：町のページ「ごみの分別で困ったらまずは「ごみの品目別50音分類お助け表」を見よう！」（HTML の表。ア行〜ワ行）
    https://www.town.oiso.kanagawa.jp/kurashi/gomi/14179.html
    → 元データ/14_神奈川県/14341_大磯町/品目/50音分類お助け表.html
  大磯町には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-16）。

読み方：「〇行の分別表」の表の行（行の頭の字・品目・分類）。分類は「古紙（汚れているものは可燃ごみ）」のように
  町の区分のあとにかっこで注意がつくので、頭の区分でアプリの区分を決め（TO_CAT）、かっこの中は注意にする。
  ・ページの上の「分別区分の追加・変更があった品目」の表は、50音の表にもう入っているかを確かめるだけ（入っていなければ止める）。
  ・アプリの区分は収集日のまとまり（カレンダーの札の色が同じもの）：ビンと廃食用油、空き缶類と不燃ごみ（小型家電もふくむ）、金属類と有害ごみ。
    町の区分の名前は注意の頭に入れる。生きビン（ビールびん）はビンの日に水色のかごへ（冊子「ごみと資源の分け方・出し方ガイドブック」）。
  ・取扱店・家電リサイクル・産業廃棄物・専門店・医療機関・美化センターに問合せ は「町で収集しないもの」（×）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14341_oiso/make_items.py
"""
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14341_大磯町" / "品目" / "50音分類お助け表.html"
TO_CAT = {
    "可燃ごみ": "可燃", "剪定枝": "剪定", "容器包装プラスチック": "容器プラ", "古紙": "古紙", "古布": "古紙",
    "ペットボトル": "ペット", "ビン": "ビン油", "生きビン": "ビン油", "廃食用油": "ビン油",
    "空き缶類": "缶不燃", "不燃ごみ": "缶不燃", "小型家電": "缶不燃", "金属類": "金属有害", "金属": "金属有害", "有害ごみ": "金属有害",
    "粗大ごみ": "粗大",
    "取扱店": "×", "家電リサイクル": "×", "産業廃棄物": "×", "専門店": "×", "医療機関": "×", "大磯町美化センター": "×",
}
# アプリの区分の名前と同じなので、注意の頭に入れなくてよい町の区分
SAME = {"可燃ごみ", "剪定枝", "容器包装プラスチック", "ペットボトル", "粗大ごみ"}


def text(x):
    x = re.sub(r"<br\s*/?>", " ", x)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", x))).strip()


def rows():
    s = SRC.read_text(encoding="utf-8")
    tbs = re.findall(r"<table.*?</table>", s, re.S)
    main, news = [], []
    for tb in tbs:
        trs = [[text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)] for tr in re.findall(r"<tr.*?</tr>", tb, re.S)]
        if "行の分別表" in tb:
            for c in trs:
                if c[-2:] == ["品目", "分類"]:
                    continue
                if len(c) == 3:
                    c = c[1:]   # 行の頭の字（ア・イ…）
                if len(c) != 2:
                    raise SystemExit(f"行が読めません {c}")
                main.append(c)
        else:
            news += [c for c in trs if c[0] != "品目"]
    if len(main) < 1000:
        raise SystemExit(f"品目が {len(main)} しかありません")
    names = {norm(n) for n, c in main}
    for c in news:
        if norm(c[0]) not in names:
            raise SystemExit(f"変更の表の「{c[0]}」が50音の表にありません")
    return main


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for n, c in rows():
        name, c = norm(n), norm(c)
        head, _, note = c.partition("（")
        note = note[:-1] if note.endswith("）") else note
        if head not in TO_CAT:
            m2 = re.match(r"(大磯町美化センター)", head)
            if not m2:
                raise SystemExit(f"「{name}」：分類「{c}」が TO_CAT にありません")
            head, note = m2[1], c
        cat = TO_CAT[head]
        if head == "大磯町美化センター":
            note = c + "。"
        elif head not in SAME:
            note = f"{head}。{note}" if note else head
        if head == "取扱店":
            note = note.replace("取扱店", "町では収集しません（取扱店へ）", 1)
        if note and note[-1] not in "。）」":
            note += "。"
        # 品名の中の「※〜」は注意へ
        if "※" in name:
            name, extra = name.split("※", 1)
            note = (note + "※" + extra + ("" if extra.endswith("。") else "。")) if extra else note
        if (name, cat) in seen:
            continue
        seen.add((name, cat))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, cat, y, note] if note else [name, cat, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14341"])[0]
    out = items()
    rws = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 大磯町（14341）の品目検索のデータ（{len(out)}件）\n"
        "// 大磯町の「ごみの品目別50音分類お助け表」から。tools/munis/14_kanagawa/14341_oiso/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14341", "items", /*ITEMS-START*/[\n' + ",\n".join(rws) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
