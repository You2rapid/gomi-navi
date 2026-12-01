"""山口県 山口市（35203）：町丁 → 収集日の地区の候補。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
地図（KML）は 元データ/35_山口県/35203_山口市/地図/r2ka35203.kml

対応のさせ方（市の資料で決める）:
  1. 市の「カレンダー該当地区対照表」（PDF。住所 → カレンダーの地区。該当地区が2つ以上の住所もある）を読む
     （元データ/35_山口県/35203_山口市/<いちばん新しい年度>年度/該当地区対照表.pdf）。
  2. e-Stat の町名と同じ住所、なければ e-Stat の町名がその住所で始まる、いちばん長い住所の地区を候補にする（「大字」は取ってくらべる）。
     「小郡（８ページ参照）」「徳地（８ページ参照）」は、小郡・徳地のすべての地区（種別と自治会の区分）を候補にする。
  3. 地区が自治会で分かれている（「大内地区（①の自治会）」など）ときは、e-Stat の町名の住所のあとの部分（字の名前。例：大内御堀菅内 → 菅内）が、
     地区の自治会の名前と同じなら、その地区だけにする。同じ名前がなければ、分かれた地区をすべて候補にする（使う人がえらぶ）。
     陶・鋳銭司は、e-Stat の町名が「陶」「鋳銭司」で始まるほうの地区にする。
"""
import re

import pymupdf

import munis as M


def norm(s):
    return s.replace("ヶ", "ケ").replace("大字", "").strip()


def table(path):
    """該当地区対照表 → [(住所, [カレンダーの地区])]"""
    rows = []
    for page in pymupdf.open(path):
        if "住所フリガナ" not in page.get_text():
            continue      # 8ページ（小郡の自治会の表）
        lines = [(l["bbox"], "".join(s["text"] for s in l["spans"]).strip()) for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])]
        head = next((bb[1] + bb[3]) / 2 for bb, t in lines if t == "住所フリガナ")
        for bb, t in lines:
            x = bb[0]
            if not t or (bb[1] + bb[3]) / 2 <= head + 5:
                continue
            if x < 150:
                rows.append((t, []))
            elif x > 380 and rows and t != "カレンダー該当地区" and not t.startswith("-"):
                rows[-1][1].append(t)
    return rows


def latest(m):
    ys = sorted(p for p in m.src_dir.glob("*年度") if (p / "該当地区対照表.pdf").exists())
    if not ys:
        raise SystemExit("該当地区対照表.pdf がありません（元データ/35_山口県/35203_山口市/<年度>年度/）")
    return ys[-1] / "該当地区対照表.pdf"


def jichi(a):
    d = a.get("d", "")
    if not d.startswith("自治会："):
        return set()
    return {x for x in re.split(r"[、／：]", d[4:]) if x}


def town_info(towns, cal):
    m = M.munis(["35203"])[0]
    rows = [(norm(a), cs) for a, cs in table(latest(m))]
    addr = {}
    for a, cs in rows:
        addr.setdefault(a, [])
        addr[a] += [c for c in cs if c not in addr[a]]
    areas = cal["areas"]

    def base(n):          # 「大内地区（①の自治会）」→ 大内、「陶地区」→ 陶・鋳銭司
        b = n.split("地区")[0]
        return "陶・鋳銭司" if b in ("陶", "鋳銭司") else b

    out = []
    for t in towns:
        name = norm(t["name"])
        key = name if name in addr else max((a for a in addr if name.startswith(a)), key=len, default=None)
        if not key:
            out.append({"r": "", "c": []})
            continue
        cands = []
        for c in addr[key]:
            c2 = re.sub(r"[（(].*", "", c).strip()
            if c2 in ("小郡", "徳地"):
                cands += [i for i, a in enumerate(areas) if a["n"].startswith(c2)]
            else:
                cands += [i for i, a in enumerate(areas) if base(a["n"]) == c2]
        cands = sorted(set(cands))
        rest = name[len(key):] or (key[2:] if key[:2] in ("小郡", "徳地") else "")   # 小郡御幸町 → 御幸町（自治会の名前）
        if rest:
            hit = [i for i in cands if rest in jichi(areas[i])]
            if hit:
                cands = hit
        if any(areas[i]["n"] in ("陶地区", "鋳銭司地区") for i in cands):
            hit = [i for i in cands if name.startswith(areas[i]["n"][:-2])]
            if hit:
                cands = hit
        out.append({"r": areas[cands[0]]["r"] if cands else "", "c": cands})     # 小郡は21まで（すべての種別と自治会の区分）
    return out


def extra(cal):
    return {}
