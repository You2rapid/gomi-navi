"""山口県 山口市（35203）：「山口市ごみ収集カレンダー」（地区ごとの冊子 PDF）から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「ごみの分け方・出し方情報サイト」（/site/gomisigen/）→「令和8年度版ごみ収集カレンダー（ごみ分別の手引き）」（/site/gomisigen/188479.html）。
  ページに、地区ごとの PDF（「【令和8年度版】大殿地区」など28件）と「カレンダー該当地区対照表」（住所 → カレンダーの地区。PDF）がある。
  小郡地域と徳地地域は、住所ではなく自治会でカレンダーが分かれていて、ページの表（種別 → 自治会）に書いてある。
PDF のつくり：1冊28ページ（横向き）。表紙、1ページ目（ごみ出しの基本ルール）、2〜7ページがカレンダー（1ページに2か月。4・5月 … 2・3月）、
  9〜23ページが分け方・出し方。カレンダーのマスに、日付の数字（文字）と、ごみの種類のマーク（色のついた図形）がある。
  マークの色：燃やせるごみ＝赤の炎、プラ容器包装＝黒、燃やせないごみ＝紺、金属・小型家電＝金色のカメラ、古紙・ペット＝青、びん・缶＝緑。
  年末年始・祝日の休みは、カレンダーにそのまま出ている（マークがない日）。

フォルダ（元データ/35_山口県/35203_山口市/<年度>年度/）に置くもの:
  カレンダーのページ.html   … 上のページ
  該当地区対照表.pdf        … カレンダー該当地区対照表（今いる場所から探すで使う。geo.py）
  カレンダー/<番号>.pdf     … 地区ごとの PDF（番号は市のサイトのファイルの番号）
"""
import collections
import datetime as dt
import html
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.city.yamaguchi.lg.jp"
TOP = SITE + "/site/gomisigen/"
NEED = ["カレンダーのページ.html", "該当地区対照表.pdf"]
WD = "日月火水木金土"

# マークの塗りの色（PDF の図形の色、小数第2位まで）→ 区分
MARKS = {
    (0.88, 0.13, 0.15): "可燃",     # 燃やせるごみ（赤の炎）
    (0.14, 0.12, 0.12): "プラ",     # プラ容器包装（黒）
    (0.21, 0.2, 0.48): "不燃",      # 燃やせないごみ（紺）
    (0.64, 0.54, 0.32): "金属",     # 金属・小型家電（金色のカメラ）
    (0.17, 0.62, 0.85): "古紙",     # 古紙・ペット（青）
    (0.97, 0.51, 0.12): "古紙",     # 古紙・ペット②・（鋳銭司）（だいだい。大内・宮野・吉敷・平川・大歳・嘉川・陶・鋳銭司）
    (0.21, 0.61, 0.31): "びん缶",   # びん・缶（緑）
}
ORDER = ["可燃", "プラ", "不燃", "金属", "古紙", "びん缶"]
# マークの上の小さい字（自治会や地区で収集日が分かれる「古紙・ペット」「びん・缶」の印）
LABELS = ["①", "②", "③", "④", "(陶)", "(鋳銭司)"]
# カレンダーの1マスの幅（ポイント）。表の位置は、ページごとに表の線から出す
GRID = {"w": 56.0}
CAL_PAGES = range(2, 8)        # 2〜7ページ（0から数えて）

# 地域（ページの番号の順）。小郡・徳地は自治会で種別が分かれる
REGION = {"小郡": "小郡", "秋穂": "秋穂", "阿知須": "阿知須", "徳地": "徳地", "徳佐・嘉年": "阿東", "篠生・生雲・地福": "阿東"}
REGIONS = ["山口", "小郡", "秋穂", "阿知須", "徳地", "阿東"]


def paren(t):
    """「（陶）」→「(陶)」（丸数字は NFKC で数字になってしまうので、かっこだけ直す）"""
    return t.strip().replace("（", "(").replace("）", ")")


def clean(t):
    return re.sub(r"[\s　​]+", "", unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", "", t))))


def page_title(year):
    return f"令和{year - 2018}年度版ごみ収集カレンダー"


# ---------- ダウンロード ----------
def download(year, dest, web, plan):
    top = web.text(web.get(TOP))
    url = next((u for u, label in web.links(top, TOP) if clean(label).startswith(page_title(year))), None)
    if not url:
        plan.problem(f"ごみ情報サイトに「{page_title(year)}」がありません（{TOP}）")
        return
    raw = web.get(url)
    page = web.text(raw)
    plan.add(url, Path(dest) / "カレンダーのページ.html", raw)
    for u, label in web.links(page, url):
        if clean(label).startswith("カレンダー該当地区対照表") and u.endswith(".pdf"):
            plan.add(u, Path(dest) / "該当地区対照表.pdf")
    for r in pdf_links(page, year):
        plan.add(r["url"], Path(dest) / "カレンダー" / r["file"])


def pdf_links(page, year):
    """ページの「【令和8年度版】○○地区」の PDF → [{"name": 地区名（「地区」と「（阿東地域）」を取ったもの）, "file", "url"}]"""
    out = []
    for href, label in re.findall(r'<a[^>]+href="([^"]*?/uploaded/attachment/\d+\.pdf)"[^>]*>(.*?)</a>', page, re.S):
        t = clean(label)
        m = re.match(rf"【令和{year - 2018}年度版】(.+?)地区(\(阿東地域\))?\[PDF", t)
        if not m:
            continue
        out.append({"name": m.group(1), "file": href.rsplit("/", 1)[1], "url": SITE + href if href.startswith("/") else href})
    return out


def jichikai(page):
    """ページの小郡・徳地の表 → {種別: [(地区, 自治会の並び)]}。小郡は地区がない（""）"""
    out = {}
    for area in ("小郡", "徳地"):
        m = re.search(rf"ごみ収集カレンダー\s*[（(]\s*{area}地域\s*[）)]", page)
        if not m:
            raise SystemExit(f"カレンダーのページに「ごみ収集カレンダー（{area}地域）」の表がありません")
        seg = page[m.start():]
        seg = seg[:seg.index("</table>")]
        kind = None
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", seg, re.S):
            tds = [clean(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if not tds or tds[0] == "種別":
                continue
            if area == "小郡":
                kind, sub, names = tds[0], "", tds[-1]
            else:
                if len(tds) >= 4 or (len(tds) == 3 and tds[0].startswith("徳地")):
                    kind = tds[0]
                sub, names = tds[-2], tds[-1]
            out.setdefault(kind, []).append((sub, names))
    return out


# ---------- PDF の読み取り ----------
def read_pdf(path, year):
    """2〜7ページのカレンダーを読む → {日付: [(区分, 印)]}（印は「①」「(陶)」など。ないときは None）。
    マスの位置は、ページの表の線（横線）と、月の表の白い四角（幅392）から出す（ページによって表の高さが少しちがう）。
    日付は、マスの中の数字（文字）で決める。1つのマスに2つの日（「1/8」「24/31」）があり、そこにマークがあると止まる"""
    doc = pymupdf.open(path)
    days = {}
    for pi, pno in enumerate(CAL_PAGES):
        page = doc[pno]
        spans = [s for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
        months = [unicodedata.normalize("NFKC", s["text"]).strip() for s in spans if s["size"] >= 50]
        want = [int((pi * 2 + b + 3) % 12 + 1) for b in range(2)]
        if months != [str(x) for x in want]:
            raise SystemExit(f"{path.name}：{pno + 1}ページの月が {months}（{want} のはず）")
        drs = page.get_drawings()
        boxes = sorted((d["rect"] for d in drs if d.get("fill") and tuple(round(x, 2) for x in d["fill"]) == (1.0, 1.0, 1.0)
                        and abs(d["rect"].width - 7 * GRID["w"]) < 2 and d["rect"].height > 300), key=lambda r: r.x0)
        boxes = [r for i, r in enumerate(boxes) if i == 0 or abs(r.x0 - boxes[i - 1].x0) > 5]
        if len(boxes) != 2:
            raise SystemExit(f"{path.name}：{pno + 1}ページに月の表が {len(boxes)}（2つのはず）")
        hl = sorted({round(d["rect"].y0, 1) for d in drs if d["type"] == "s" and d["rect"].height < 1 and d["rect"].width > 300})
        nums = [(s["bbox"], int(re.sub(r"\D", "", s["text"]))) for s in spans
                if 20 <= s["size"] <= 40 and re.sub(r"\D", "", s["text"]) and len(re.sub(r"\D", "", s["text"])) <= 2]
        marks = []
        for d in drs:
            if not d.get("fill"):
                continue
            k = MARKS.get(tuple(round(x, 2) for x in d["fill"]))
            if k:
                r = d["rect"]
                marks.append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, k))
        labels = [((sp["bbox"][0] + sp["bbox"][2]) / 2, (sp["bbox"][1] + sp["bbox"][3]) / 2, paren(sp["text"]))
                  for sp in spans if sp["size"] <= 12 and paren(sp["text"]) in LABELS]
        for b, box in enumerate(boxes):
            m = want[b]
            y = year if m >= 4 else year + 1
            rows = [v for v in hl if box.y0 + 5 < v < box.y1 - 5] + [box.y1]
            if len(rows) != 6:
                raise SystemExit(f"{path.name}：{pno + 1}ページの {m}月の表の行が {len(rows) - 1}（5のはず）")
            cells = collections.defaultdict(list)       # (列, 行) → [日]
            for bb, n in nums:
                x, yc = bb[2] - 2, (bb[1] + bb[3]) / 2
                if not (box.x0 < x < box.x1 and rows[0] < yc < rows[-1]):
                    continue
                c = int((x - box.x0) // GRID["w"])
                r = next(i for i in range(5) if rows[i] <= yc < rows[i + 1])
                cells[(c, r)].append(n)
            last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(1)).day
            seen = sorted(n for v in cells.values() for n in v)
            if seen != list(range(1, last + 1)):
                raise SystemExit(f"{path.name}：{m}月の日付の数字がそろいません：{seen}")
            for (c, r), ns in cells.items():
                for n in ns:
                    if (dt.date(y, m, n).weekday() + 1) % 7 != c:
                        raise SystemExit(f"{path.name}：{m}月{n}日の曜日の列がちがいます")
                x0, y0, y1 = box.x0 + c * GRID["w"], rows[r], rows[r + 1]
                ms = [(cx, k) for cx, cy, k in marks if x0 < cx < x0 + GRID["w"] and y0 < cy < y1]
                ks = {k for cx, k in ms}
                if ks and len(ns) > 1:
                    raise SystemExit(f"{path.name}：{m}月{ns}日は1つのマスに2つの日があり、マークがどちらの日か分かりません")
                if not ks:
                    continue
                got = {(k, None) for k in ks}
                for lx, ly, lab in labels:
                    if not (x0 < lx < x0 + GRID["w"] and y0 < ly < y1):
                        continue
                    near = [(abs(cx - lx), k) for cx, k in ms if k in ("古紙", "びん缶")]
                    if not near:
                        raise SystemExit(f"{path.name}：{m}月{ns[0]}日の「{lab}」の近くに古紙・びん缶のマークがありません")
                    k = min(near)[1]
                    got.discard((k, None))
                    got.add((k, lab))
                days[dt.date(y, m, ns[0])] = sorted(got, key=lambda t: (ORDER.index(t[0]), t[1] or ""))
    return days


def rules_of(days):
    occ = collections.defaultdict(list)
    for d, ks in days.items():
        for c in ks:
            occ[c].append(d)
    rules, moved = {}, collections.defaultdict(list)
    for c in ORDER:
        ds = occ.get(c)
        if not ds:
            continue
        wds = collections.Counter((d.weekday() + 1) % 7 for d in ds)
        main = sorted(w for w, n in wds.items() if n >= len(ds) * 0.25)
        wtxt = "・".join(WD[w] for w in main)
        per = sum(wds[w] for w in main) / len(main)
        if per >= 40:      # 毎週の区分だけ、いつもの曜日でない日を「振替」にする（月1・2回の区分は曜日が決まっていない）
            for d in ds:
                if (d.weekday() + 1) % 7 not in main:
                    moved[d.isoformat()].append(c)
        if per >= 40:
            rules[c] = f"毎週{wtxt}曜日"
        else:
            rules[c] = f"月{max(1, round(len(ds) / 12))}回 {wtxt}曜日（日はカレンダーで確認）"
    return rules, {k: sorted(v, key=ORDER.index) for k, v in sorted(moved.items())}


# 地区名のよみ（該当地区対照表の住所のフリガナから。篠生は住所にないので、同じ地区の「阿東篠目（しのめ）」のよみを使った）
YOMI = {"陶": "すえ", "鋳銭司": "すぜんじ", "大殿": "おおどの", "白石": "しらいし", "湯田": "ゆだ", "仁保": "にほ", "小鯖": "おさば", "大内": "おおうち", "宮野": "みやの",
        "吉敷": "よしき", "平川": "ひらかわ", "大歳": "おおとし", "陶・鋳銭司": "すえ・すぜんじ", "名田島・秋穂二島": "なたじま・あいおふたじま",
        "嘉川": "かがわ", "佐山": "さやま", "秋穂": "あいお", "阿知須": "あじす", "徳佐・嘉年": "とくさ・かね",
        "篠生・生雲・地福": "しのめ・いくも・じふく", "小郡": "おごおり", "徳地": "とくぢ"}


def yomi_of(n):
    import kana   # tools/lib（update_year.py から呼ばれるときは読み込める）
    head = re.match(r"(小郡|徳地)(.*)", n)
    if head:
        return YOMI[head.group(1)] + kana.yomi(head.group(2))
    if n not in YOMI:
        raise SystemExit(f"地区「{n}」のよみが YOMI にありません（該当地区対照表のフリガナを見て足す）")
    return YOMI[n]


# ---------- 1ページ目：自治会ごとの「古紙・ペット」「びん・缶」の収集日の区分 ----------
def page1_lines(doc):
    out = []
    for b in doc[1].get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = paren("".join(sp["text"] for sp in l["spans"]))
            if t and l["bbox"][0] > 420:
                out.append((l["bbox"], t))
    return out


def split_names(t):
    return [x for x in re.split(r"[\s、●]+", t) if x]


def groups_columns(doc, keep):
    """「古紙・ペット①」「古紙・ペット②」の見出しの下の列 → {印: [自治会]}。keep(名前) が True のものだけ残す"""
    lines = page1_lines(doc)
    heads = [(bb, lab) for bb, t in lines for lab in LABELS[:4] if t.replace(" ", "").replace("　", "").startswith("古紙・ペット" + lab)]
    if len(heads) < 2:
        return {}
    heads.sort(key=lambda h: h[0][0])
    top = max(bb[3] for bb, _ in heads)
    out = {lab: [] for _, lab in heads}
    for bb, t in lines:
        if (bb[1] + bb[3]) / 2 < top or any(t.replace(" ", "").replace("　", "").startswith(x) for x in ("古紙・ペット", "びん・缶")):
            continue
        lab = [lab for hb, lab in heads if hb[0] - 40 <= bb[0]]
        if not lab:
            continue
        out[lab[-1]] += [x for x in split_names(t) if keep(x) and x not in out[lab[-1]]]
    return out


def groups_ogori(doc, names):
    """小郡の「収集エリア一覧表」（古紙・ペットの印 → 自治会名）のうち、この種別の自治会（names）の行 → {印: [自治会]}"""
    lines = page1_lines(doc)
    labs = sorted([(bb, t) for bb, t in lines if t in LABELS[:4] + ["-", "－", "―", "ー"]], key=lambda x: x[0][1])
    if not labs:
        return {}
    ys = [(bb[1] + bb[3]) / 2 for bb, _ in labs]
    cuts = [(ys[i] + ys[i + 1]) / 2 for i in range(len(ys) - 1)]
    rows = [[] for _ in labs]
    x_lab = max(bb[2] for bb, _ in labs)
    for bb, t in lines:
        if bb[0] <= x_lab or t in ("自治会名",) or (bb[1] + bb[3]) / 2 < ys[0] - 12:
            continue
        yc = (bb[1] + bb[3]) / 2
        i = sum(1 for c in cuts if yc > c)
        rows[i] += [x for x in t.split("、") if x]
    out = {}
    for (bb, lab), ns in zip(labs, rows):
        if ns and all(n in names for n in ns):
            out.setdefault(lab if lab in LABELS else None, []).extend(ns)
    return out


def make_calendar(folder, year):
    folder = Path(folder)
    page = (folder / "カレンダーのページ.html").read_text(encoding="utf-8")
    if page_title(year) not in clean(page):
        raise SystemExit(f"カレンダーのページ.html が {page_title(year)} のページではありません")
    links = pdf_links(page, year)
    if len(links) < 20:
        raise SystemExit(f"カレンダーの PDF が {len(links)} しか見つかりません")
    html_groups = jichikai(page)
    res = {"year": year, "schedules": {}, "areas": []}
    for r in links:
        p = folder / "カレンダー" / r["file"]
        if not p.exists():
            raise SystemExit(f"PDF がありません：{p}（download_sources.py で保存する）")
        doc = pymupdf.open(p)
        days = read_pdf(p, year)
        name = r["name"]
        head = re.match(r"(小郡|徳地)", name)
        region = REGION.get(head.group(1) if head else name, "山口")
        cut = [8, 0] if "8時までに" in unicodedata.normalize("NFKC", doc[2].get_text()).replace(" ", "") else None
        html_d, html_names = "", set()
        if head:
            kind = f"徳地({name[2:]})" if head.group(1) == "徳地" else name + "地区"
            rows = html_groups.get(kind)
            if not rows:
                raise SystemExit(f"{name}：ページの表に「{kind}」の自治会がありません")
            html_d = "自治会：" + "／".join(f"{sub}：{ns}" if sub else ns for sub, ns in rows)
            html_names = {x for _, ns in rows for x in ns.split("、")}
        labs = sorted({lab for v in days.values() for _, lab in v if lab}, key=LABELS.index)
        if not labs:
            groups = {None: (name + "地区", html_d)}
        else:
            if name == "陶・鋳銭司":
                g = {"(陶)": None, "(鋳銭司)": None}
            elif head and head.group(1) == "小郡":
                g = groups_ogori(doc, html_names)
            elif head:
                g = groups_columns(doc, lambda x: x in html_names)
            else:
                parts = set(name.split("・"))
                g = groups_columns(doc, lambda x: x not in parts)
            if set(g) != set(labs) or any(v == [] for v in g.values()):
                raise SystemExit(f"{name}：カレンダーの印 {labs} と、1ページ目の自治会の区分 {list(g)} が合いません")
            if head and {x for v in g.values() for x in v} != html_names:
                raise SystemExit(f"{name}：1ページ目の自治会と、ページの表の自治会がちがいます："
                                 f"{sorted(html_names - {x for v in g.values() for x in v})} / {sorted({x for v in g.values() for x in v} - html_names)}")
            groups = {}
            for lab in labs:
                if g[lab] is None:      # 陶・鋳銭司は地区で分かれる
                    groups[lab] = (lab.strip("()") + "地区", "")
                else:
                    groups[lab] = (f"{name}地区（{lab}の自治会）", "自治会：" + "、".join(g[lab]))
        for lab, (aname, d) in groups.items():
            sdays = {}
            for day, v in days.items():
                cs = sorted({k for k, l_ in v if l_ is None or l_ == lab}, key=ORDER.index)
                if cs:
                    sdays[day] = cs
            rules, moved = rules_of(sdays)
            sname = name + (lab or "")
            res["schedules"][sname] = {"rules": rules, "days": {d_.isoformat(): c for d_, c in sorted(sdays.items())}, "moved": moved}
            if cut:
                res["schedules"][sname]["cut"] = cut
            print(sname, r["file"], len(sdays), "日", rules, cut or "")
            a = {"r": region, "n": aname, "s": sname, "y": yomi_of(aname.split("地区")[0]) + "ちく"}
            if d:
                a["d"] = d
            res["areas"].append(a)
    print("地区", len(res["areas"]), "日程", len(res["schedules"]))
    return res
