"""神奈川県 横浜市（14100）：品目検索のデータ（items.js）を作る。

元：市のページ「ごみの分別を調べる」の「ごみと資源物の出し方一覧表（令和８年２月更新）（CSV）」
    https://www.city.yokohama.lg.jp/kurashi/sumai-kurashi/gomi-recycle/gomi/dashikata.files/0141_20260209.csv
    → 元データ/14_神奈川県/14100_横浜市/分別の冊子/dashikata_r8_02.csv（Shift_JIS。列：ID・頭文字・品目名・小型家電回収対象・出し方・出し方のポイント）
    （分別検索システム「ミクショナリー」と同じ中身の一覧。オープンデータの表示（CC BY など）はない）

  ・「出し方」をアプリの区分にする（CAT）。「販売店または缶・びん・ペットボトル」のように2つあるものは、市で収集する区分にして、
    注意の頭に「販売店でも回収」のように書く。
  ・「小型家電回収対象」が◎の品目は、注意に「小型家電回収ボックスにも出せます」を足す。
  ・「出し方のポイント」のリンク（<a>）は文字だけ残す。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14100_yokohama/make_items.py
"""
import csv
import html
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14100_横浜市" / "分別の冊子" / "dashikata_r8_02.csv"

# 出し方 → (区分, 注意の頭に足す文)
CAT = {
    "燃やすごみ": ("燃やす", ""),
    "燃えないごみ": ("燃えない", ""),
    "スプレー缶": ("スプレー", ""),
    "電池類": ("電池", ""),
    "プラスチック資源": ("プラ", ""),
    "缶・びん・ペットボトル": ("缶びん", ""),
    "小さな金属類": ("金属", ""),
    "古紙(雑誌・その他の紙）": ("古紙", "古紙（雑誌・その他の紙）。"),
    "古紙（新聞）": ("古紙", "古紙（新聞）。"),
    "古紙（段ボール）": ("古紙", "古紙（段ボール）。"),
    "古紙（紙パック）": ("古紙", "古紙（紙パック）。"),
    "古布": ("古布", ""),
    "粗大ごみ": ("粗大", ""),
    "家電リサイクル": ("家電", ""),
    "パソコンリサイクル": ("家電", "パソコンリサイクル（メーカーの回収）。"),
    "販売店または缶・びん・ペットボトル": ("缶びん", "販売店でも回収しています（または缶・びん・ペットボトル）。"),
    "医療機関・薬局または燃やすごみ": ("燃やす", "医療機関・薬局へ（または燃やすごみ）。"),
    "区役所・収集事務所または燃えないごみ": ("燃えない", "区役所・収集事務所へ持ち込むか、燃えないごみ。"),
    "専用回収箱または燃やすごみ": ("燃やす", "専用回収箱へ（または燃やすごみ）。"),
    "販売店へ相談": ("×", "販売店へ相談。"),
    "販売店か回収協力店": ("×", "販売店か回収協力店へ。"),
    "登録販売店に相談": ("×", "登録販売店に相談。"),
    "(株)消火器リサイクル推進センターへ": ("×", "（株）消火器リサイクル推進センターへ。"),
    "個別に相談": ("×", "資源循環局事務所に相談。"),
    "最寄りの警察署に相談": ("×", "最寄りの警察署に相談。"),
    "トイレに流す": ("×", "トイレに流す。"),
    "収集事務所": ("×", "資源循環局事務所へ持ち込む。"),
    "その他": ("×", ""),
}


def clean(s):
    s = re.sub(r"<a [^>]*>(.*?)</a>", r"\1", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"\s+", " ", s).strip()


def yomi(name):
    """「雨合羽 あまがっぱ(ゴム・ビニール製)」のように読みが書いてあるものは、その読みを使う"""
    m = re.match(r"^(\S+?)[ 　]([ぁ-んー]+)(.*)$", name)
    if m:
        return m[2]
    # かっこの中（材質など）は読みにしない（アプリは品名そのものでも探すので。ファイルを小さくするため）
    return kana.yomi(re.split(r"[（(]", name)[0] or name)


def items():
    text = SRC.read_bytes().decode("cp932")
    rows = list(csv.reader(io.StringIO(text)))
    if rows[0][:6] != ["ID", "頭文字", "品目名", "小型家電回収対象", "出し方", "出し方のポイント"]:
        raise SystemExit(f"CSV の見出しがちがいます：{rows[0]}")
    out = []
    for r in rows[1:]:
        if len(r) < 6 or not r[2].strip():
            continue
        name, how, note = clean(r[2]), r[4].strip(), clean(r[5])
        if how not in CAT:
            raise SystemExit(f"出し方「{how}」の区分がありません（{name}）")
        c, head = CAT[how]
        d = head + note
        if r[3].strip() == "◎":
            d += ("" if not d or d.endswith("。") else "。") + "小型家電回収ボックスにも出せます。"
        out.append([name, c, yomi(name)] + ([d] if d else []))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14100"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 横浜市（14100）の品目検索のデータ（{len(out)}件）\n"
        "// 横浜市のページ「ごみの分別を調べる」の「ごみと資源物の出し方一覧表（令和８年２月更新）」CSV。"
        "tools/munis/14_kanagawa/14100_yokohama/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]（品目が多いので、ファイルを小さくするため配列の形）\n"
        'gomiData("14100", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
