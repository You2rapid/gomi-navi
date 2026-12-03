"""山口県 美祢市（35213）：「家庭ごみの分別ガイド」（令和6年4月発行、令和6〜8年度共通）の「索引（五十音順）」から
品目検索のデータ（data/35_yamaguchi/35213_mine/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35213_mine/make_items.py
元：市のページ「家庭ごみの出し方一覧」 https://www2.city.mine.lg.jp/useful/gomidashi/4770.html の
    「家庭ごみの分別ガイド（美祢地域版・美東地域版・秋芳地域版）」（PDF）→ 元データ/35_山口県/35213_美祢市/分別の冊子/ガイド_<地域>.pdf
    （山口県オープンデータカタログサイトの「【美祢市】ゴミの分別方法一覧」は令和3年4月版の古いガイドなので使わない）

分別のしかたが地域でちがう（美東地域は「固形燃料化できないごみ」「ふとん・革製品・靴」…、秋芳地域は「陶磁器類」…）。
アプリの品目は1つの区分しか持てないので、区分は **美祢地域版** の索引の分類にし、美東・秋芳地域版の分類がちがう品目は、
注意に「美東地域は○○、秋芳地域は○○」と、その地域版の分類の書き方のまま足す。
美東・秋芳地域版の分類がちがう品目には、5つめに「地域 → その地域で出す日のカレンダーの札」を入れる（DAY。品目の「次に出せる日」に使う。
分類が同じ品目は、city.js の regionDayAs（地域 → 品目の区分 → 札）で決まる）。
美祢地域版にない品目（美東・秋芳地域版だけにある品目）は入れない（数を表示する）。
索引の分類の「金額類」は「金属類」の誤字なので直す（README に書いた）。
索引の表：1ページに「品目｜分類」が左右2列。左はしの「あ」「い」…は見出し。
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

REGIONS = ["美祢", "美東", "秋芳"]
FIX = {"金額類": "金属類"}
# 美祢地域版の分類 → アプリの区分
CATS = {"固形燃料化": "可燃", "衣類": "衣類", "びん類": "びん", "硬質プラスチック類": "硬質プラ", "その他のごみ": "その他",
        "缶類": "缶", "金属類": "金属", "紙リサイクルステーション": "拠点", "リサイクルステーション": "拠点",
        "家電4品目": "家電", "パソコンリサイクル": "PC", "有害ごみ": "有害", "持込禁止": "×"}
NOTE = {"拠点": "リサイクルステーションへ（美祢地域）", "×": "市では収集・処理できないもの。販売店か処理業者へ",
        "家電": "家電リサイクル法の対象。販売店などへ", "PC": "パソコンリサイクル（メーカーなど）へ",
        "有害": "生活環境課・各出張所・伊佐公民館の回収場所へ（美祢地域）"}
# 地域版の分類 → その地域で出す日のカレンダーの札（"" は収集日に出さない。リストは札がいくつか）
# 美東：カレンダーの札が分類ごと。秋芳：カレンダーの上の欄「固形燃料化できない指定袋で出してください。※金属類、硬質プラスチック類、
# 陶磁器・ガラス類、その他に分別して」と、ガイドの見出し「固形燃料化できないごみ〈金属類〉〈硬質プラスチック類〉〈陶磁器・ガラス類〉〈その他のごみ〉」
DAY = {
    "美東": {"固形燃料化": "可燃", "固形燃料化できないごみ": "東不燃", "金属類": "東金属", "金属類※金属部のみ": "東金属",
             "ふとん・革製品・靴": "東布団", "衣類・毛布類": "東衣類", "ペットボトル": "東ペット", "新聞・広告": "東新聞",
             "段ボール": "東段ボール", "雑誌・紙類": "東雑誌", "缶類": "東缶", "硬質プラスチック類": "東硬質",
             "びん類": ["東透明", "東茶色", "東その他"], "有害ごみ": "", "持込禁止": "", "家電4品目": "", "パソコンリサイクル": ""},
    "秋芳": {"固形燃料化": "可燃", "固形燃料化できないごみ": "秋不燃", "陶磁器類": "秋不燃", "その他のごみ": "秋不燃",
             "金属類": "秋不燃", "硬質プラスチック類": "秋不燃", "缶類": "秋缶", "びん類": ["秋透明", "秋茶色", "秋その他"],
             "有害ごみ": "", "リサイクルステーション": "", "持込禁止": "", "家電4品目": "", "パソコンリサイクル": ""},
}


def day_of(r, cats):
    """地域版の分類（1つかいくつか）→ 札（1つなら文字、いくつかならリスト、ないなら ""）"""
    out = []
    for c in cats:
        v = DAY[r].get(plain(c))
        if v is None:
            raise SystemExit(f"{r}地域版の分類「{c}」の出す日が決まっていません（DAY に足す）")
        for x in (v if isinstance(v, list) else [v]):
            if x and x not in out:
                out.append(x)
    return out[0] if len(out) == 1 else out if out else ""


def nf(t):
    return unicodedata.normalize("NFKC", t)


def plain(cat):
    return re.sub(r"\(.*?\)$", "", cat) if cat.startswith("固形燃料化") else cat


def read_index(path):
    """[(品目, 分類)]（冊子の書き方のまま）"""
    out = []
    for page in pymupdf.open(path):
        if "品　　　　目" not in page.get_text():
            continue
        # 1字ずつ、どの列か決める（「ブラウン管ディスプレイ一体型パソコン」のように、品目と分類が1つの語になっていることがある）
        rows = collections.defaultdict(list)
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for ch in sp["chars"]:
                        x0, y0 = ch["bbox"][0], ch["bbox"][1]
                        if y0 < 33 or y0 > 800 or not ch["c"].strip():
                            continue
                        if "Bold" in sp["font"] and (x0 < 50 or 300 < x0 < 327):
                            continue           # 五十音の見出し
                        rows[round(ln["bbox"][1])].append((x0, ch["c"]))
        pairs = {0: [], 1: []}
        for y, ws in sorted(rows.items()):
            cols = [[], [], [], []]
            for x, c in sorted(ws):
                cols[0 if x < 182 else 1 if x < 327 else 2 if x < 458 else 3].append(c)
            for side, (a, b) in enumerate(((0, 1), (2, 3))):
                name, cat = "".join(cols[a]), "".join(cols[b])
                if not name and not cat:
                    continue
                prev = pairs[side]
                # 2行にわたる行（品目だけ・分類だけの行）をつなぐ
                if prev and (not prev[-1][1] and cat and not name):
                    prev[-1] = (prev[-1][0], cat)
                elif prev and (not prev[-1][0] and name and not cat):
                    prev[-1] = (name, prev[-1][1])
                else:
                    prev.append((name, cat))
        for side in (0, 1):
            out += pairs[side]
    bad = [p for p in out if not p[0] or not p[1]]
    if bad:
        raise SystemExit(f"{path.name}：品目か分類が空の行があります {bad[:10]}")
    return [(nf(n).replace(" ", ""), FIX.get(nf(c), nf(c))) for n, c in out]


def main():
    m = M.munis(["35213"])[0]
    idx = {r: read_index(m.src_dir / "分別の冊子" / f"ガイド_{r}.pdf") for r in REGIONS}
    other = {r: collections.defaultdict(list) for r in REGIONS[1:]}
    for r in REGIONS[1:]:
        for n, c in idx[r]:
            if c not in other[r][n]:
                other[r][n].append(c)
    items, unknown, seen = [], [], set()
    mine_names = {n for n, _ in idx["美祢"]}
    for name, cat in idx["美祢"]:
        base = re.sub(r"\(.*?\)$", "", cat) if cat.startswith("固形燃料化") else cat
        c = CATS.get(base)
        if not c:
            unknown.append(f"{name}（{cat}）")
            continue
        notes = []
        if cat != base:
            notes.append(re.search(r"\((.*?)\)$", cat).group(1))
        if NOTE.get(c):
            notes.append(NOTE[c])
        # 地域版の分類が美祢地域版とちがうもの（「固形燃料化(50㎝角に切る)」と「固形燃料化」は同じとみる）
        diff, rd = {}, {}
        for r in REGIONS[1:]:
            oc = other[r].get(name)
            if oc and [plain(x) for x in oc] != [plain(cat)]:
                diff[r] = "・".join(oc)
                rd[f"{r}地域"] = day_of(r, oc)
        if len(diff) == 2 and diff["美東"] == diff["秋芳"]:
            notes.append(f"美東・秋芳地域は「{diff['美東']}」")
        elif diff:
            notes.append("、".join(f"{r}地域は「{v}」" for r, v in diff.items()))
        if (name, c) in seen:
            continue
        seen.add((name, c))
        row = [name, c, kana.yomi(re.sub(r"\(.*?\)", "", name)) or kana.yomi(name), "。".join(notes)]
        items.append(row + [rd] if rd else row)
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    only = {r: sorted(set(other[r]) - mine_names) for r in REGIONS[1:]}
    for r, ns in only.items():
        print(f"{r}地域版だけにある品目（入れない）{len(ns)}：" + "、".join(ns))
    if len(items) < 800:
        raise SystemExit(f"品目が {len(items)} 件しかありません（冊子の形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 美祢市（35213）の品目検索のデータ（{len(items)}件）\n"
        "// 美祢市「家庭ごみの分別ガイド」（令和6年4月発行）の索引（五十音順）から自動で作ったファイルです。区分は美祢地域版、美東・秋芳地域版でちがうものは注意に書いた。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35213_mine/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意, （地域でちがうとき）{地域: その地域で出す日の札}]\n"
        'gomiData("35213", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    cnt = collections.Counter(x[1] for x in items)
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}  {dict(cnt)}")
    print(f"地域で分類がちがう品目 {sum(1 for x in items if '地域は「' in x[3])}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
