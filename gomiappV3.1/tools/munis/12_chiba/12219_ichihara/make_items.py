"""千葉県 市原市（12219）：品目検索のデータ（items.js）を作る。

元：
  1. 市のページ「家庭ごみ分別辞典」 https://www.city.ichihara.lg.jp/gomi/1013245.html の表（ごみの名称・分別区分・収集に出す際の注意）
     → 元データ/12_千葉県/12219_市原市/分別の冊子/家庭ごみ分別辞典.html
  2. 「プラスチック資源 分別早見表」（ちはら台西・ちはら台南の先行回収。令和8年10月から）の「● プラ」の行
     https://www.city.ichihara.lg.jp/gomi/kateigomi/1014008.html
     → 元データ/12_千葉県/12219_市原市/分別の冊子/84c40473_0908_756d1e12_50_fa8baece.pdf

  ・分別区分をアプリの区分にする（AREA）。有害ごみは city.js の dayAs で燃やさないごみの日につなぐ。
  ・早見表の「● プラ」の品目は「プラスチック資源」の区分にして、注意の頭に「ちはら台西・ちはら台南（先行回収）だけ。ほかの地区は燃やすごみ。」と書く。
    ちはら台西・南のほかの地域では、city.js の regionDayAs で燃やすごみの日につなぐ。早見表の「● プラ」以外の行（可燃・不燃・有害・資源など）は、
    分別辞典とおなじことなので入れない。分別辞典と同じ品名のものは、品名のあとに「（ちはら台西・南）」をつける。
  ・読みは品名から作る（kana.yomi）。
使い方：python gomiappV3.1/tools/munis/12_chiba/12219_ichihara/make_items.py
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

DIR = M.SOURCES / "12_千葉県" / "12219_市原市" / "分別の冊子"
JITEN = DIR / "家庭ごみ分別辞典.html"
HAYAMI = DIR / "84c40473_0908_756d1e12_50_fa8baece.pdf"
AREA = {
    "燃やすごみ": ("燃やすごみ", ""),
    "燃やさないごみ": ("燃やさないごみ", ""),
    "有害ごみ": ("有害ごみ", ""),
    "資源物": ("資源物", ""),
    "粗大ごみ": ("粗大ごみ", ""),
    "市では処理等できないもの": ("×", ""),
}
PLA_HEAD = "ちはら台西・ちはら台南（先行回収）だけ。ほかの地区は燃やすごみ。"


def clean(s):
    s = H.unescape(re.sub(r"<br\s*/?>", "。", s))
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[ \t　\r\n]+", " ", s).strip()
    return re.sub(r"。+", "。", s).strip(" 。")


def yomi(name):
    return kana.yomi(re.split(r"[（(]", name)[0]) or kana.yomi(name)


def jiten():
    t = JITEN.read_text(encoding="utf-8")
    rows = re.findall(r'<tr id="table-\d+">\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>', t, re.S)
    if len(rows) < 900:
        raise SystemExit(f"{JITEN.name} の行が少なすぎます（{len(rows)}）")
    out = []
    for name, kind, note in rows:
        name, kind, note = clean(name), clean(kind), clean(note)
        if kind not in AREA:
            raise SystemExit(f"「{name}」の分別区分「{kind}」がわかりません")
        c, head = AREA[kind]
        d = head + note
        out.append([name, c, yomi(name)] + ([d] if d else []))
    return out


def hayami():
    import pymupdf
    lines = []
    for p in pymupdf.open(HAYAMI):
        for ln in p.get_text().splitlines():
            ln = unicodedata.normalize("NFKC", ln).strip()
            if re.match(r"^●\s*\S+[:：]", ln) or ln in ("プラスチック資源 分別早見表", "50音順", "品目", "分類", "備考"):
                continue
            if ln:
                lines.append(ln)
    recs, cur = [], None
    for ln in lines:
        if re.fullmatch(r"[ぁ-ん]", ln):
            cur = {"name": "", "kind": None, "note": ""}
            recs.append(cur)
            continue
        if cur is None:
            continue
        if cur["kind"] is None:
            m = re.match(r"(.*?)●\s*(\S+)$", ln)
            if m:
                cur["name"] += m[1]
                cur["kind"] = m[2]
            else:
                cur["name"] += ln
        else:
            cur["note"] += ln
    out = []
    for r in recs:
        if not r["kind"]:
            raise SystemExit(f"早見表の「{r['name']}」の分類が読めません")
        if r["kind"] != "プラ":
            continue
        name = r["name"].replace("(", "（").replace(")", "）").strip()
        note = re.sub(r"\s+", "", r["note"]).replace("or", "か").rstrip("。")
        out.append([name, "プラスチック資源", yomi(name), PLA_HEAD + note])
    if len(out) < 150:
        raise SystemExit(f"早見表の「プラ」の行が少なすぎます（{len(out)}）")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12219"])[0]
    a, b = jiten(), hayami()
    have = {x[0] for x in a}
    for x in b:      # 分別辞典と同じ品名（「ハンガー（プラスチック製）」など）は、先行回収のものとわかる名前にする
        if x[0] in have:
            x[0] += "（ちはら台西・南）"
    out = a + b
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 千葉県 市原市（12219）の品目検索のデータ（{len(out)}件）\n"
        f"// 市原市のページ「家庭ごみ分別辞典」の表（{len(a)}件）と、ちはら台西・南の先行回収の「プラスチック資源 分別早見表」の「プラ」の品目（{len(b)}件）。"
        "tools/munis/12_chiba/12219_ichihara/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("12219", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    from collections import Counter
    print(len(out), "件 →", path, path.stat().st_size, "bytes", dict(Counter(x[1] for x in out)))
