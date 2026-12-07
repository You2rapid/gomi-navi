"""千葉県 千葉市（12100）：品目検索のデータ（items.js）を作る。

元：市のページ「ごみ分別事典（50音順）」の Excel 版（ページの本文はクリエイティブ・コモンズ表示 4.0 のオープンデータ）
    https://www.city.chiba.jp/kankyo/junkan/shushugyomu/gomibunbetujiten.html
    https://www.city.chiba.jp/kankyo/junkan/shushugyomu/documents/koukaiyou_gomibunbetsujiten-240510.xls
    → 元データ/12_千葉県/12100_千葉市/オープンデータ/koukaiyou_gomibunbetsujiten-240510.xls
    （読み取り専用のパスワード（Excel の決まりの "VelvetSweatshop"）でかぎがかかっているので、msoffcrypto で開く。
      シート「５０音順」の 45行目から：頭文字・品目・分別区分・出す時の注意点。品目のない行は、上の品目の注意のつづき）

  ・「分別区分」をアプリの区分にする（CAT）。「不燃ごみまたは粗大ごみ」のように2つ以上あるものは、市で収集する最初の区分にして、
    注意の頭に市の書き方のまま「不燃ごみまたは粗大ごみ。」と書く。
  ・古紙（新聞・雑誌・雑がみ・段ボール・紙パック）は区分「古紙」にまとめ、注意の頭にどの古紙かを書く。
  ・注意の中の、市のページではリンクだけの文（「家庭用パソコンリサイクルについて」「回収場所はこちらでご確認ください。」など）は入れない。
使い方：python gomiappV3.1/tools/munis/12_chiba/12100_chiba/make_items.py
必要なもの：pip install xlrd msoffcrypto-tool
"""
import io
import json
import re
import sys
from pathlib import Path

import msoffcrypto
import xlrd

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "12_千葉県" / "12100_千葉市" / "オープンデータ" / "koukaiyou_gomibunbetsujiten-240510.xls"
SHEET = "５０音順"
HEAD_ROW = ["", "品目", "分別区分", "出す時の注意点"]

# 分別区分 → (区分, 注意の頭に足す文)
CAT = {
    "可燃ごみ": ("可燃", ""),
    "可燃ごみまたは粗大ごみ": ("可燃", "可燃ごみまたは粗大ごみ。"),
    "可燃ごみ、不燃ごみ又は粗大ごみ": ("可燃", "可燃ごみ、不燃ごみ又は粗大ごみ。"),
    "市の拠点回収または可燃ごみ": ("可燃", "市の拠点回収または可燃ごみ。"),
    "不燃ごみ": ("不燃", ""),
    "不燃ごみまたは店頭回収協力店へ": ("不燃", "不燃ごみまたは店頭回収協力店へ。"),
    "不燃ごみまたは粗大ごみ": ("不燃", "不燃ごみまたは粗大ごみ。"),
    "小型家電または不燃ごみ": ("不燃", "小型家電または不燃ごみ。"),
    "小型家電、不燃ごみまたは粗大ごみ": ("不燃", "小型家電、不燃ごみまたは粗大ごみ。"),
    "小型家電、不燃ごみまたは店頭回収協力店": ("不燃", "小型家電、不燃ごみまたは店頭回収協力店。"),
    "市の拠点回収または不燃ごみ": ("不燃", "市の拠点回収または不燃ごみ。"),
    "市の拠点回収、不燃ごみまたは粗大ごみ": ("不燃", "市の拠点回収、不燃ごみまたは粗大ごみ。"),
    "有害ごみ": ("有害", ""),
    "有害ごみまたは粗大ごみ": ("有害", "有害ごみまたは粗大ごみ。"),
    "資源物（びん・缶・ﾍﾟｯﾄﾎﾞﾄﾙ）の【びん】": ("びん", "びん。"),
    "資源物（びん・缶・ﾍﾟｯﾄﾎﾞﾄﾙ）の【缶】": ("びん", "缶。"),
    "資源物（びん・缶・ﾍﾟｯﾄﾎﾞﾄﾙ）の【ﾍﾟｯﾄﾎﾞﾄﾙ】": ("びん", "ペットボトル。"),
    "購入店へ返却または資源物（びん・缶・ﾍﾟｯﾄﾎﾞﾄﾙ）の【びん】": ("びん", "購入店へ返却または資源物のびん。"),
    "資源物（古紙・布類）の【古紙（新聞）】": ("古紙", "古紙（新聞）。"),
    "資源物（古紙・布類）の【古紙（雑誌）】": ("古紙", "古紙（雑誌）。"),
    "資源物（古紙・布類）の【古紙（雑がみ）】": ("古紙", "古紙（雑がみ）。"),
    "資源物（古紙・布類）の【古紙（段ボール）】": ("古紙", "古紙（段ボール）。"),
    "資源物（古紙・布類）の【古紙（紙パック）】": ("古紙", "古紙（紙パック）。"),
    "資源物（古紙・布類）の【布類】": ("布類", ""),
    "資源物（木の枝・刈り草・葉）": ("枝", ""),
    "粗大ごみ": ("粗大", ""),
    "家電リサイクル対象": ("家電", ""),
    "小型家電": ("拠点", "小型家電。"),
    "店舗回収協力店または小型家電": ("拠点", "店舗回収協力店または小型家電。"),
    "小型家電又は市で収集しないもの": ("拠点", "小型家電又は市で収集しないもの。"),
    "市の拠点回収または店舗回収協力店": ("拠点", "市の拠点回収または店舗回収協力店。"),
    "区役所等の回収拠点へご協力ください。": ("拠点", "区役所等の回収拠点へ。"),
    "スーパー等の店頭回収へ": ("拠点", "スーパー等の店頭回収へ。"),
    "店頭回収協力店へ": ("拠点", "店頭回収協力店へ。"),
    "回収場所へ": ("拠点", "回収場所へ。"),
    "医療機関または回収薬局へ": ("×", "医療機関または回収薬局へ。"),
    "環境事業所へ申込": ("×", "環境事業所へ申し込む。"),
    "市で収集しないもの": ("×", "市で収集しないもの。"),
    "排出禁止物等": ("×", "排出禁止物等（市では収集しない）。"),
}
# 市のページではリンクだけの注意（アプリではリンクにならないので入れない）
LINK_ONLY = {"家庭用パソコンリサイクルについて", "回収場所はこちらでご確認ください。",
             "モバイル・リサイクルネットワーク（回収協力店が検索できます）", "一時多量ごみの処理について"}


def clean(s):
    return re.sub(r"\s+", " ", str(s).replace("\n", " ")).strip()


def read_rows():
    with open(SRC, "rb") as f:
        office = msoffcrypto.OfficeFile(f)
        office.load_key(password="VelvetSweatshop")
        out = io.BytesIO()
        office.decrypt(out)
    sh = xlrd.open_workbook(file_contents=out.getvalue()).sheet_by_name(SHEET)
    start = next((r + 1 for r in range(sh.nrows) if [clean(x) for x in sh.row_values(r)][:4] == HEAD_ROW), None)
    if start is None:
        raise SystemExit(f"{SRC.name} に見出し {HEAD_ROW} がありません")
    return [[clean(x) for x in sh.row_values(r)][:4] for r in range(start, sh.nrows)]


def yomi(name):
    # かっこの中（材質など）は読みにしない（アプリは品名そのものでも探すので）
    return kana.yomi(re.split(r"[（(]", name)[0] or name)


def items():
    out, notes = [], []
    for _, name, how, note in read_rows():
        if not name:
            if note and out and note not in LINK_ONLY:   # 上の品目の注意のつづき
                notes[-1].append(note)
            continue
        if how not in CAT:
            raise SystemExit(f"分別区分「{how}」の区分がありません（{name}）")
        c, head = CAT[how]
        out.append([name, c, yomi(name)])
        notes.append([head] + ([note] if note and note not in LINK_ONLY else []))
    for x, ns in zip(out, notes):
        d = ""
        for n in ns:
            if n:
                d += ("" if not d or d.endswith("。") else "。") + n
        if d:
            x.append(d)
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12100"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 千葉市（12100）の品目検索のデータ（{len(out)}件）\n"
        "// 千葉市のページ「ごみ分別事典（50音順）」の Excel 版（クリエイティブ・コモンズ表示 4.0）。"
        "tools/munis/12_chiba/12100_chiba/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12100", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
