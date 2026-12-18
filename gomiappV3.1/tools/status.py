"""自治体ごとのデータの状況を1枚の表（状況一覧）にする。

使い方（gomi フォルダで実行）:
  python gomiappV3.1/tools/status.py          ← 元データ/状況一覧.html を作る（ブラウザで開いて見る）
  python gomiappV3.1/tools/status.py --web    ← あわせて、市のサイトに次の年度のカレンダーが出ているかも調べる（少し時間がかかる）
  python gomiappV3.1/tools/status.py --date=2027-04-10   ← その日に見たらどうなるかを試す

表に出すもの:
  収集日（何年度か・地区の数・祝日のデータと年度が合っているか）、品目（件数・区分の書きまちがい）、
  設定（区分・色）、今いる場所から探す（町の数・地区が決まらない町の数）、
  元データ（今の年度と次の年度のファイルがそろっているか・分別の冊子・地図）、道具（calendar.py・geo.py・README）、
  商用利用（license.json：使っている資料の利用条件・許可が必要か・確かめた日）と、オープンデータを使っているか・古くなっていないか、
  住所（郵便番号一覧の正式な町名とくらべて、収集日の地区が見つからない町・収集日の町名が正式な町名に無いもの・PDF の読み取りで気になったところ）
"""
import datetime as dt
import html
import json
import re
import sys
import unicodedata
import urllib.parse
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import munis as M  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_muni as CM  # noqa: E402

OK, WARN, BAD = "ok", "warn", "bad"

# 人口（令和2年国勢調査。tools/build_population.py で作る）。{コード5けた: 人口}。都道府県は "14000" の形
_POPF = Path(__file__).resolve().parent / "lib" / "population.json"
POP = json.loads(_POPF.read_text(encoding="utf-8"))["pop"] if _POPF.exists() else {}


# 1つの市を地域で2つに分けたときの、それぞれの人口（市の資料にないので、e-Stat の町丁の人口（令和2年）を地域ごとに足したもの）
_APPF = Path(__file__).resolve().parent / "munis" / "公式アプリ.json"
APPS = json.loads(_APPF.read_text(encoding="utf-8")).get("自治体", {}) if _APPF.exists() else {}


def app_badge(code):
    """市が案内している会社のアプリ（tools/munis/公式アプリ.json）の印"""
    return "".join(f'<em class="app" title="{h(a.get("メモ", ""))}">{h(a["アプリ"])}</em>' for a in APPS.get(code.rstrip("s"), []))


def app_html(code):
    xs = APPS.get(code.rstrip("s"), [])
    if not xs:
        return ""
    li = "".join(f'<li><b>{h(a["アプリ"])}</b>（{h(a.get("確かめた日", ""))}）'
                 + (f'　<a href="{h(a["ウェブ版"])}" target="_blank" rel="noopener">ウェブ版</a>' if a.get("ウェブ版") else "")
                 + (f'　<a href="{h(a["出どころ"])}" target="_blank" rel="noopener">出どころ</a>' if a.get("出どころ") else "")
                 + (f'<br><small>{h(a["メモ"])}</small>' if a.get("メモ") else "") + "</li>" for a in xs)
    return f'<h4>市が案内しているアプリ（tools/munis/公式アプリ.json）</h4><ul class="chk">{li}</ul>'


SPLIT_POP = {"12217": 373951, "12217s": 52517}   # 柏市：柏地域・沼南地域


# 外国語（3.2）：用意している言語と、アプリに出す言語（gomiappV3.2/i18n/langs.js）。訳の進み具合は tools/check_tr.js から
V32 = Path(__file__).resolve().parents[2] / "gomiappV3.2"


def lang_rows():
    import subprocess, os
    try:
        out = subprocess.run(["node", str(V32 / "tools" / "check_tr.js")], cwd=V32, capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "GOMI_LANG": "all", "GOMI_JSON": "1"}, timeout=120)
        rows = json.loads(out.stdout)
    except Exception:
        return None
    src = (V32 / "i18n" / "langs.js").read_text(encoding="utf-8")
    jp = dict(re.findall(r'code: "(\w+)".*?jp: "([^"]+)"', src))
    names = dict(re.findall(r'code: "(\w+)", name: "([^"]+)"', src))
    for r in rows:
        r["jp"], r["name"] = jp.get(r["code"], r["code"]), names.get(r["code"], "")
    return rows


def lang_html():
    rows = lang_rows()
    if rows is None:
        return ('<details class="sec" id="s-lang"><summary><h2>外国語（3.2）</h2></summary>'
                '<p class="howto">言語の表を作れませんでした（node が動くか見てください）。</p></details>')
    n_on = sum(1 for r in rows if r["on"])
    tr_ = []
    for r in rows:
        ok = r["file"]
        if r["catAll"]:
            cat = f'{r["catAll"] - r["catMiss"]}/{r["catAll"]}'
            cls = OK if r["catMiss"] == 0 else WARN if r["catMiss"] * 10 < r["catAll"] else BAD
        else:
            cat, cls = "（訳さない）", OK
        ui = "—" if r["uiMiss"] is None else f'{r["uiAll"] - r["uiMiss"]}/{r["uiAll"]}'
        ucls = BAD if r["uiMiss"] is None else OK if r["uiMiss"] == 0 else WARN
        tr_.append(f'<tr><td class="name"><label class="pub"><input type="checkbox" data-lang="{h(r["code"])}"{" checked" if r["on"] else ""}{"" if ok else " disabled"}> 出す</label>'
                   f' <b>{h(r["jp"])}</b> <small>{h(r["name"])}（{h(r["code"])}）</small></td>'
                   f'<td class="c {OK if ok else BAD}"><b>{"あり" if ok else "まだない"}</b></td>'
                   f'<td class="c {ucls}"><b>{ui}</b></td><td class="c {cls}"><b>{cat}</b></td>'
                   f'<td class="c"><b>{len(r["trCities"])}</b><small>{h("・".join(r["trCities"]))}</small></td></tr>')
    return (f'<details class="sec" id="s-lang"><summary><h2>外国語（3.2）<span class="cnt">出している {n_on + 1}/{len(rows) + 1}（日本語をふくむ）</span></h2></summary>'
            '<p class="howto">「出す」にチェックした言語が、アプリ（gomiappV3.2）の言語の一覧に出ます（日本語はいつも出ます）。'
            'チェックを変えると <code>gomiappV3.2/i18n/langs.js</code> が書きかわります。アプリに届くのは GitHub Desktop で push したあとです。'
            '言語のファイルがまだない言語はえらべません。</p>'
            '<div class="wrap"><table class="pt lang"><thead><tr><th>言語</th><th>言語のファイル</th><th>画面の文字</th><th>区分の名前の訳</th><th>出し方・品目まで訳した市</th></tr></thead><tbody>'
            + "".join(tr_) + '</tbody></table></div><pre class="log" id="log-lang" hidden></pre></details>')


def pop_of(code):
    if code in SPLIT_POP:
        return SPLIT_POP[code]
    return POP.get(code[:2] + "000" if len(code) == 2 else code[:5])


def pop_txt(n, unit="人"):
    """人口を短く：1万人以上は「17.3万人」、それより少ないと「9,300人」"""
    if not n:
        return ""
    return f"{n / 10000:,.1f}万{unit}" if n >= 10000 else f"{n:,}{unit}"
INFO = "info"   # 知っておくこと（数えない）


def fiscal_year(d):
    return d.year if d.month >= 4 else d.year - 1


def reiwa(y):
    return f"令和{y - 2018}年度"


def check_muni(m, now_fy, holidays_year, geo_cities, web=None, today=None, zips=None):
    """1つの自治体を調べて、(列ごとの [状態, 表示, くわしく]) と、気をつけることの一覧を返す"""
    notes, row = [], {}
    today = today or dt.date.today()

    def note(level, text, how=None, key=None):
        """how：クリックで開く「どうすればよいか」（HTML）。なければ自治体の README.md を案内する"""
        notes.append((level, text, how or f"<p>くわしくは <code>gomiappV3.1/tools/munis/{h(m.path)}/README.md</code> を見てください。</p>", key))

    # ---- 設定（city.js）----
    try:
        city = m.read("city")
        cats = city["cats"]
        bad_order = [c for c in city.get("order", []) if c not in cats] + [c for c in city.get("calOrder", []) if c not in cats]
        no_color = [k for k, c in cats.items() if not c.get("color")]
        lv = BAD if bad_order or no_color else OK
        if bad_order:
            note(BAD, f"city.js：order・calOrder に、cats にない区分があります（{'・'.join(bad_order)}）")
        if no_color:
            note(BAD, f"city.js：色のない区分があります（{'・'.join(no_color)}）")
        row["city"] = (lv, f"区分 {len(cats)}", f"出す時刻 {city['cut'][0]}:{city['cut'][1]:02d}")
    except Exception as e:
        city, cats = None, {}
        row["city"] = (BAD, "読めません", str(e))
        note(BAD, f"city.js が読めません：{e}")

    # ---- 収集日（calendar.js）----
    try:
        cal = m.read("calendar")
        y = cal["year"]
        days = sum(len(s["days"]) for s in cal["schedules"].values())
        unknown = sorted({c for s in cal["schedules"].values() for ks in s["days"].values() for c in ks if c not in cats})
        lv = OK
        detail = f"地区 {len(cal['areas'])}・日程 {len(cal['schedules'])}"
        if y < now_fy:
            lv = BAD
            note(BAD, f"収集日が {reiwa(y)} のままです（今は {reiwa(now_fy)}）",
                 steps(f"市のサイトから新しいカレンダーを保存：<code>python gomiappV3.1/tools/download_sources.py {now_fy}</code>",
                       f"収集日を作り直す：<code>python gomiappV3.1/tools/update_year.py {now_fy}</code>",
                       "アプリをブラウザで開いて、いくつかの地区を市のカレンダーと見くらべる",
                       "GitHub Desktop で Commit → Push origin"))
        if y != holidays_year:
            lv = max(lv, WARN, key=[OK, WARN, BAD].index)
            note(WARN, f"収集日（{reiwa(y)}）と祝日のデータ（{reiwa(holidays_year)}）の年度がちがいます",
                 steps(f"内閣府の「国民の祝日」CSV を <code>元データ/全国/{y}年度/syukujitsu.csv</code> に保存する（download_sources.py でも保存される）",
                       f"<code>python gomiappV3.1/tools/update_year.py {y}</code> で作り直す"))
        if unknown:
            lv = BAD
            note(BAD, f"calendar.js に city.js にない区分があります（{'・'.join(unknown)}）")
        ye = cal.get("yearEnd") or {}
        if ye.get("tentative"):
            lv = max(lv, WARN, key=[OK, WARN, BAD].index)
            note(WARN, f"年末年始の休みが仮（{'〜'.join(ye.get('off', []))}）のままです",
                 steps("市のホームページで「年末年始の家庭ごみ収集の日程」を探す（毎年10〜11月ごろに出る）",
                       f"<code>gomiappV3.1/tools/munis/{h(m.path)}/calendar.py</code> の <code>YEAR_END</code> に、休みの期間と、その日だけ収集しない区分を足す",
                       f"<code>python gomiappV3.1/tools/update_year.py {y} {m.code}</code> で作り直す"))
        empty = [s for s, v in cal["schedules"].items() if not v["days"]]
        if empty:
            lv = BAD
            note(BAD, f"収集日が1日もない日程があります（{'・'.join(empty)}）")
        row["cal"] = (lv, reiwa(y), detail)
    except Exception as e:
        cal = None
        row["cal"] = (BAD, "読めません", str(e))
        note(BAD, f"calendar.js が読めません：{e}")

    # ---- 品目（items.js）----
    try:
        items = m.read("items")
        names = [x[0] if isinstance(x, list) else x["n"] for x in items]
        cs = [x[1] if isinstance(x, list) else x["c"] for x in items]
        bad_c = sorted({c for c in cs if c not in cats})
        no_read = sum(1 for x in items if isinstance(x, list) and not x[2])
        lv = BAD if bad_c else (WARN if len(items) < 100 else OK)
        if bad_c:
            note(BAD, f"items.js に city.js にない区分があります（{'・'.join(bad_c)}）")
        if len(items) < 100:
            note(WARN, f"品目が {len(items)} 件と少なめです（冊子の例だけなど）",
                 "<p>オープンデータの「ゴミの分別方法一覧」があれば、それに切り替えると品目が増えます（<code>opendata.py</code>）。"
                 "なければ市の分別の冊子から足します。</p>")
        if no_read:
            note(WARN, f"読み（ひらがな）のない品目が {no_read} 件あります（ひらがなで探せません）")
        dup = len(names) - len(set(names))
        mk = m.module("make_items")
        bk = getattr(mk, "BOOKLET", None) if mk else None
        src = ""
        if bk and Path(bk).exists():
            nb = sum(1 for x in Path(bk).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#"))
            src = f"冊子（{getattr(mk, 'BOOKLET_DATE', '')}）{nb}件＋ほか {max(len(items) - nb, 0)}件"
            bdate = getattr(mk, "BOOKLET_DATE", "")
            if bdate and (today - dt.date.fromisoformat(bdate + "-01")).days > 400:
                note(WARN, f"品目の元にした冊子「{getattr(mk, 'BOOKLET_TITLE', '')}」（{bdate}）から1年以上たっています",
                     steps("市のホームページで、新しい冊子（毎年3月ごろ）が出ていないか見る",
                           f"出ていたら元データに保存して、<code>gomiappV3.1/tools/munis/{h(m.path)}/{h(Path(bk).name)}</code> を新しい冊子と見くらべて直す（Claude に頼む）",
                           f"<code>python gomiappV3.1/tools/munis/{h(m.path)}/make_items.py</code> で作り直す"))
        row["items"] = (lv, f"{len(items):,} 件", "・".join(x for x in [src, f"同じ名前 {dup} 件" if dup else ""] if x))
    except Exception as e:
        row["items"] = (BAD, "読めません", str(e))
        note(BAD, f"items.js が読めません：{e}")

    # ---- 今いる場所から探す（geo）----
    g = geo_cities.get(m.code)
    if not g:
        has_tool = (m.tool_dir / "geo.py").exists()
        row["geo"] = (WARN, "なし", "geo.py はある（build_geo.py を実行）" if has_tool else "geo.py がない")
        note(WARN, "今いる場所から探すの地図がありません")
    else:
        towns = g["towns"]
        if "line" in g:
            row["geo"] = (OK, f"町丁 {len(towns)}", f"境目の線で{'・'.join(g.get('sides', []))}")
        else:
            none = sum(1 for t in towns if not t.get("c"))
            row["geo"] = (OK if none <= len(towns) * 0.1 else WARN, f"町丁 {len(towns)}", f"地区が決まらない町 {none}")
            if none > len(towns) * 0.1:
                note(WARN, f"地区が決まらない町が {none} あります",
                     steps(f"<code>gomiappV3.1/tools/munis/{h(m.path)}/geo.py</code> の町名と地区の対応表を見直す",
                           f"<code>python gomiappV3.1/tools/build_geo.py {m.pref}</code> で作り直す"))

    # ---- 住所（郵便番号・PDF の読み取り）----
    address_check(m, cal, g, zips, row, note)
    # 住所の列から飛べるように、住所の最初の注意に印（addr-<コード>）を付ける
    i = next((i for i, n in enumerate(notes) if n[1].startswith("住所：") and not n[3]), None)
    if i is not None:
        notes[i] = notes[i][:3] + (f"addr-{m.code}",)

    # ---- 元データ ----
    mod = m.module("calendar")
    need = getattr(mod, "NEED", []) if mod else []
    years = sorted(int(p.name[:4]) for p in m.src_dir.glob("*年度") if p.name[:4].isdigit()) if m.src_dir.exists() else []
    def complete(y):
        return need and all((m.year_dir(y) / f).exists() for f in need)
    # アプリの収集日の年度（データの元）と、その次の年度（次に入れるもの）
    cal_y = cal["year"] if cal else now_fy
    next_y = cal_y + 1
    cur_ok, next_ok = complete(cal_y), complete(next_y)
    books = sorted(p.name for p in (m.src_dir / "分別の冊子").glob("*")) if (m.src_dir / "分別の冊子").exists() else []
    mk = m.module("make_items")
    if mk and getattr(mk, "BOOKLET_PDF", None):   # 冊子を年度のフォルダなどに置いているとき（京都市）
        if (m.src_dir / mk.BOOKLET_PDF).exists():
            books.append(Path(mk.BOOKLET_PDF).name)
        else:
            note(WARN, f"品目の元にした冊子が元データにありません（{mk.BOOKLET_PDF}）",
                 f"<p>市のサイトから冊子（PDF）を保存して、<code>元データ/{h(m.src_dir.relative_to(M.SOURCES).as_posix())}/{h(mk.BOOKLET_PDF)}</code> に置きます。</p>")
    kml = (m.src_dir / "地図" / f"r2ka{m.code}.kml").exists() or any((m.src_dir / "地図").glob("r2ka*.kml"))   # 区のある市は区ごとの地図
    lv = OK if cur_ok and books and kml else WARN
    if not cur_ok:
        note(WARN, f"今の収集日の元にした 元データ/{m.src_dir.relative_to(M.SOURCES).as_posix()}/{cal_y}年度/ のファイルがそろっていません",
             steps(f"<code>python gomiappV3.1/tools/download_sources.py {cal_y} {m.code}</code> で保存し直す",
                   "市のサイトにもう無いときは、なくてもアプリは動きます。足りないファイル：" + h("・".join(f for f in need if not (m.year_dir(cal_y) / f).exists()))))
    if not books and not m.module("make_items"):
        note(WARN, "分別の冊子（品目の元にした資料）が元データにありません",
             f"<p>市のサイトから分別の冊子（PDF）を保存して、<code>元データ/{h(m.src_dir.relative_to(M.SOURCES).as_posix())}/分別の冊子/</code> に置きます。</p>")
    if not kml:
        note(WARN, "地図（e-Stat の KML）が元データにありません",
             f"<p>e-Stat（政府統計の総合窓口）の「境界データ」で、国勢調査の小地域（町丁・字等）の {m.code} の KML を保存し、"
             f"<code>元データ/{h(m.src_dir.relative_to(M.SOURCES).as_posix())}/地図/r2ka{m.code}.kml</code> に置きます。</p>")
    # 古い年度の元データ：新しい年度を公開して2か月たったら（その年度の6月から）、前の年度のフォルダは消してよい（tools/AGENT.md「毎年の更新」）。
    # 収集日のデータ（calendar.js）は GitHub の履歴に残る。冊子・地図・オープンデータは年度に関係なく使うので消さない
    limit = cal_y if today >= dt.date(cal_y, 6, 1) else cal_y - 1
    old = [y for y in years if y < limit]
    if old:
        sizes = {y: sum(f.stat().st_size for f in m.year_dir(y).rglob("*") if f.is_file()) for y in old}
        mb = sum(sizes.values()) / 1e6
        note(WARN, f"消してよい古い年度の元データがあります（{'・'.join(f'{y}年度' for y in old)}、{mb:,.0f}MB）",
             f"<p>今の年度（{cal_y}年度）のデータを公開して2か月たったので、前の年度の市の資料は使いません。"
             "アプリの収集日は GitHub の履歴に残っているので、あとからでも分かります。</p>"
             + steps(*[f"<code>元データ/{h(m.src_dir.relative_to(M.SOURCES).as_posix())}/{y}年度/</code>（{sizes[y] / 1e6:,.0f}MB）をエクスプローラーで消す" for y in old],
                     "冊子（分別の冊子/）・地図（地図/）・オープンデータ（オープンデータ/）は消さない"))
    row["src"] = (lv, "令和" + "・".join(f"{y - 2018}" for y in years) + "年度" if years else "なし",
                  f"冊子 {len(books)}・地図 {'あり' if kml else 'なし'}" + (f"・{reiwa(next_y)}のファイルあり" if next_ok else ""))

    # ---- 道具 ----
    tools = [n for n in ("calendar.py", "geo.py", "README.md") if (m.tool_dir / n).exists()]
    can_dl = bool(mod and hasattr(mod, "download"))
    row["tools"] = (OK if len(tools) == 3 and can_dl else WARN, f"{len(tools)}/3", "自動ダウンロード" + ("あり" if can_dl else "なし"))
    if not can_dl:
        note(WARN, "calendar.py に download がありません（毎年、手でダウンロード）",
             f"<p>毎年4月に、<code>gomiappV3.1/tools/munis/{h(m.path)}/README.md</code> のダウンロード元から手で保存します。"
             "自動にしたいときは、calendar.py に download を書きます（ほかの自治体のものをまねる）。</p>")

    # ---- 商用利用（license.json）と、使っているオープンデータ ----
    od_used = list(dict.fromkeys(_opendata_used(m, web, note, today)))
    od_text = "オープンデータ：" + ("・".join(od_used) if od_used else "なし")
    lic_file = m.tool_dir / "license.json"
    if lic_file.exists():
        try:
            lic = json.loads(lic_file.read_text(encoding="utf-8"))
            checked = lic.get("確認した日", "")
            asked = lic.get("許可の記録", [])
            need, miss = lic_need(lic)
            if not miss:
                lv, judge = OK, "入れられる"
                detail = od_text + "／" + (f"許可 {len(need)}/{len(need)}" if need else "すべて公開データ") + (f"（確認 {checked}）" if checked else "")
            else:
                judge = "要許可" if any(d.get("商用利用") == "要許可" for d in miss) else "要確認"
                lv = BAD if judge == "要許可" and not asked else WARN
                detail = (od_text + f"／許可 {len(need) - len(miss)}/{len(need)}・まだ：{'・'.join(d['データ'] for d in miss)}"
                          + (f"（確認 {checked}）" if checked else ""))
            row["lic"] = (lv, judge, detail)
            if miss:
                note(WARN, f"商用利用：{'・'.join(d['データ'] for d in miss)}は{judge}（アプリにはまだ入れられない）", lic_how(m, lic), key=f"lic-{m.code}")
            elif need:
                note(INFO, "商用利用：許可のいる情報は、すべて許可をもらいました（アプリに入れられる）", lic_how(m, lic), key=f"lic-{m.code}")
            try:
                if checked and (today - dt.date.fromisoformat(checked)).days > 365:
                    pages = [lic.get("サイトの利用条件", {}), lic.get("オープンデータの方針", {})]
                    note(WARN, f"商用利用：利用条件を確かめてから1年以上たっています（{checked}）",
                         steps(*[f'<a href="{h(x["URL"])}" target="_blank" rel="noopener">{h(x["URL"])}</a> を開いて、書いてあることが変わっていないか見る' for x in pages if x.get("URL")],
                               f"変わっていなければ <code>gomiappV3.1/tools/munis/{h(m.path)}/license.json</code> の「確認した日」を今日の日付にする。変わっていたら中身も直す"))
            except ValueError:
                note(WARN, f"license.json の「確認した日」が日付になっていません（{checked}）")
        except Exception as e:
            row["lic"] = (BAD, "読めません", str(e))
            note(BAD, f"license.json が読めません：{e}")
    else:
        row["lic"] = (WARN, "未調査", od_text + "／license.json なし")
        note(WARN, "商用利用：license.json がありません（使っている資料の利用条件を調べて書く）",
             "<p>ほかの自治体の <code>license.json</code> をまねて、使っている資料ごとに、利用条件・判定・問い合わせ先を書きます（書き方は <code>gomiappV3.1/tools/README.md</code> の「商用利用」）。</p>")

    # ---- 公式の外国語版（license.json の「外国語版」）。外国語の画面（3.2）では、公式の訳を先に使い、足りないところをアプリの訳で補う ----
    try:
        fl = json.loads(lic_file.read_text(encoding="utf-8")).get("外国語版") if lic_file.exists() else None
    except Exception:
        fl = None
    if fl is None:
        row["fl"] = ("", "未調査", "license.json の「外国語版」なし")
    elif not fl.get("資料"):
        row["fl"] = ("", "なし", f"確認 {fl.get('確認した日', '')}")
    else:
        docs = fl["資料"]
        used = [d for d in docs if d.get("言語") and (V32 / "i18n" / d["言語"] / f"{m.code}.js").exists()]
        app = [d for d in docs if d.get("言語")]
        row["fl"] = (OK, f"{len(docs)}言語", ("アプリで使用：" + "・".join(d["名前"] for d in used) if used else "アプリではまだ使っていない")
                     + f"（アプリの言語 {len(app)}）")
        lis = []
        for d in docs:
            lang = f"（アプリの言語 {h(d['言語'])}{'・使っている' if d in used else ''}）" if d.get("言語") else "（アプリにない言語）"
            extra = "".join(f"　{h(d[k])}" for k in ("年", "形") if d.get(k))
            link = f' <a href="{h(d["URL"])}" target="_blank" rel="noopener">開く</a>' if d.get("URL") else ""
            lis.append(f"<li><b>{h(d['名前'])}</b>{lang}{extra}{link}</li>")
        items = "".join(lis)
        page = fl.get("ページ")
        note(INFO, f"外国語：市の公式の外国語版が {len(docs)} の言語であります（{'・'.join(d['名前'] for d in docs)}）",
             (f'<p>市のページ：<a href="{h(page)}" target="_blank" rel="noopener">{h(page)}</a>（確認 {h(fl.get("確認した日", ""))}）</p>' if page else "")
             + f"<ul>{items}</ul>"
             + (f"<p>{h(fl['メモ'])}</p>" if fl.get("メモ") else "")
             + "<p>外国語の画面（3.2）では、公式の訳を先に使い、足りないところをアプリの訳で補います。"
               f"訳のファイルは <code>gomiappV3.2/i18n/&lt;言語&gt;/{h(m.code)}.js</code>。</p>", key=f"fl-{m.code}")

    # ---- 次の年度（アプリに入っている年度の次）のカレンダーが市のサイトに出ているか ----
    if web and getattr(mod, "PERENNIAL", False):
        # 町ごとの曜日で決まる市（京都市など）は毎年のカレンダーがない。年末年始は「収集日」の列で見る
        row["next"] = (OK, "毎年同じ", "曜日で決まる（年末年始だけ毎年足す）")
    elif web and can_dl:
        import web as W
        plan = W.Plan()
        try:
            mod.download(next_y, m.year_dir(next_y), W, plan)
            found = not plan.problems
        except Exception as e:
            found, plan.problems = False, [str(e)]
        late = next_y <= now_fy   # もう始まっている年度なのに、まだ出ていない
        row["next"] = ((OK if found or not late else BAD), f"{reiwa(next_y)}：" + ("出ている" if found else "まだ"),
                       ("download_sources.py で保存できます" if not next_ok else "保存ずみ") if found else (plan.problems[0][:60] if plan.problems else ""))
        if found and not next_ok:
            note(WARN, f"{reiwa(next_y)}のカレンダーが市のサイトに出ています",
                 steps(f"<code>python gomiappV3.1/tools/download_sources.py {next_y}</code>",
                       f"<code>python gomiappV3.1/tools/update_year.py {next_y}</code>（4月より前に試すときは、アプリのアドレスに <code>?date={next_y}-04-01</code> を付けて見る）",
                       "GitHub Desktop で Commit → Push origin"))
        if not found and late:
            note(BAD, f"{reiwa(next_y)}が始まっているのに、市のサイトで新しいカレンダーが見つかりません",
                 steps(f"<code>gomiappV3.1/tools/munis/{h(m.path)}/README.md</code> のダウンロード元のページをブラウザで開く",
                       "ページの場所やファイルの名前が変わっていたら、calendar.py の download を直す（Claude に頼む）",
                       "見つからない理由：" + h(plan.problems[0] if plan.problems else "不明")))
    elif web:
        row["next"] = (WARN, "調べられません", "自動ダウンロードなし")
    return row, notes


h = html.escape   # HTML の文字にする（e は例外の名前に使っているので h）


# ---------------- 住所（郵便番号一覧の町名＝市の正式な町名との照合。元データ/全国/郵便番号/県別/、tools/build_zip.py で作る） ----------------
_CHOME = re.compile(r"[0-9一二三四五六七八九十]+丁目([~〜～][0-9一二三四五六七八九十]+丁目)?$")
TOWN_VAR = str.maketrans({"薮": "藪", "菴": "庵", "峯": "峰", "龍": "竜", "斉": "斎", "槇": "槙", "桧": "檜", "曽": "曾",
                          "渕": "淵", "圓": "円", "阪": "坂", "篭": "籠", "檀": "壇"})


def tkey(x):
    """町名をくらべる形：大字・（1）・（通りの側など）・全域を取り、カタカナをひらがなに、
    ヶ→け、之→の、異体字（薮→藪 など）、通り→通"""
    x = re.sub(r"全域$", "", re.sub(r"（[^）]*）$", "", re.sub(r"（\d+）$", "", re.sub(r"^大字", "", x))))
    out = ""
    for c in unicodedata.normalize("NFKC", x).lower():
        if "\u30a1" <= c <= "\u30f6":
            c = chr(ord(c) - 0x60)
        if re.match(r"[\s・･、,。]", c):
            continue
        out += c
    return out.replace("ゖ", "け").replace("ヶ", "け").replace("之", "の").translate(TOWN_VAR).replace("通り", "通")


def same_town(area, t):
    a, b = tkey(area), tkey(t)
    return a == b or _CHOME.sub("", a) == b


def geo_town(n, t):
    a, b = _CHOME.sub("", tkey(n)), tkey(t)
    return a == b or (len(b) >= 3 and a.endswith(b))


def names_html(xs, limit=80):
    more = f"<br>…ほか {len(xs) - limit}" if len(xs) > limit else ""
    return "<p>" + "、".join(h(x) for x in xs[:limit]) + more + "</p>"


def address_check(m, cal, g, zips, row, note):
    """住所の列：正式な町（郵便番号一覧）で収集日の地区が見つからない町、収集日の町名が正式な町名に無いもの、PDF の読み取りで気になったところ"""
    if not cal:
        return
    areas = cal["areas"]
    z = (zips or {}).get(m.pref)
    lv, parts, main = OK, [], "照合なし（郵便番号一覧がない）"
    if z:
        # この自治体の郵便番号の町（政令市は区ごと。区はアプリの「地域」）
        towns = {}
        for v in z["zips"].values():
            for e in v:
                c = e["c"]
                if e.get("t") and (c == m.code or (c[:3] + "00" == m.code and c != m.code)):
                    ward = z["cities"][c]["n"].replace(m.name, "") if c != m.code else ""
                    towns.setdefault((ward, e["t"]), None)
        regions = {a.get("r", "") for a in areas}
        miss = []
        for ward, t in towns:
            reg = ward if ward in regions else ""
            ok = any((not reg or a.get("r") == reg) and same_town(a["n"], t) for a in areas)
            if not ok and g and "towns" in g:
                ok = any(geo_town(gt["n"], t) and any(not reg or areas[i].get("r") == reg for i in gt.get("c", [])) for gt in g["towns"])
            if not ok:
                miss.append((ward + " " if ward else "") + t)
        found = len(towns) - len(miss)
        main = f"町 {found:,}/{len(towns):,}"
        parts.append(f"地区が見つからない町 {len(miss)}")
        if miss:
            # 市の資料に載っていない町はアプリに足さない決まり（tools/AGENT.md）なので、いつも「参考」
            note(INFO, f"住所：収集日の地区が見つからない町が {len(miss)}（正式な町 {len(towns)} のうち）",
                 "<p>郵便番号一覧にある町（市の正式な町名）のうち、アプリの収集日の地区の一覧にも、「今いる場所から探す」の町→地区の対応にも見つからない町です。"
                 "市の資料で別の名前や別の地区にまとめられているか、アプリに入っていない（市の資料から読み落とした）かもしれません。"
                 "この町に住んでいる人は、町名で探しても見つかりません。</p>"
                 + names_html(sorted(miss))
                 + steps("市の収集日の資料（カレンダー・地区の一覧）で、この町を探す",
                         "地区の名前が町名の市（京都市・周南市など）：資料にあれば、町名の書き方がちがうか、読み落としなので calendar.py を直す（Claude に頼む）",
                         f"地区が町より大きい市（下松市・光市など）：<code>gomiappV3.1/tools/munis/{h(m.path)}/geo.py</code> の町→地区の対応に、この町を足す",
                         "工場・港・山の中など、人の住んでいない所なら、そのままでよい"))
        # 収集日の町名が郵便番号の町名にあるか（地区の名前が町名の自治体だけ）
        pt = {}
        for ward, t in towns:
            pt.setdefault(ward, set()).add(_CHOME.sub("", tkey(t)))
        def in_post(a):
            k = _CHOME.sub("", tkey(a["n"]))
            return k in pt.get(a.get("r", ""), set()) or k in pt.get("", set())
        bases = {}
        for a in areas:
            if not a.get("d", "").startswith("右京区京北"):
                bases.setdefault((a.get("r", ""), re.sub(r"（[^）]*）$", "", re.sub(r"（\d）$", "", a["n"]))), a)
        hit = [k for k, a in bases.items() if in_post(a)]
        if bases and len(hit) >= len(bases) * 0.5:
            nm = sorted(f"{r} {n}".strip() for (r, n), a in bases.items() if not in_post(a))
            parts.append(f"正式な町名に無い {len(nm)}")
            if nm:
                note(INFO, f"住所：収集日の町名のうち、正式な町名（郵便番号一覧）に見つからないものが {len(nm)}",
                     "<p>山の中の字や、郵便番号のない地名が多いです。市の一覧表の書きまちがい・異体字のこともあります"
                     "（そのときは、正式な町名で検索しても見つかりません）。</p>" + names_html(nm)
                     + steps(f"書きまちがいなら <code>gomiappV3.1/tools/munis/{h(m.path)}/calendar.py</code> で直す（京都市は PAIRS に字の組を足す）",
                             f"<code>python gomiappV3.1/tools/update_year.py {cal['year']} {m.code}</code> で作り直す"))
        else:
            parts.append("地区名（町名と照合しない）")
    # PDF の読み取りで気になったところ（読み取りの注意.txt を書く自治体）
    rf = m.year_dir(cal["year"]) / "読み取りの注意.txt"
    if rf.exists():
        lines = [x for x in rf.read_text(encoding="utf-8").splitlines()[3:] if x.strip()]
        unread = [x for x in lines if "読めない行" in x]
        guess = [x for x in lines if "頭を" in x or "頭が決まらない" in x]
        dupn = [x for x in lines if "同じ名前" in x]
        fixed = [x for x in lines if "書き方に直した" in x]
        parts.append(f"読めない行 {len(unread)}・頭の推測 {len(guess)}・同名 {len(dupn)}・直した町名 {len(fixed)}")
        if unread:
            lv = BAD
            note(BAD, f"住所：市の PDF に読めない行が {len(unread)} あります（その町はアプリに入っていません）",
                 names_html(unread) + steps(f"<code>元データ/{h(m.src_dir.relative_to(M.SOURCES).as_posix())}/{cal['year']}年度/読み取りの注意.txt</code> と PDF を見くらべる",
                                            "calendar.py の読み取りを直す（Claude に頼む）"))
        if guess or dupn:
            lv = max(lv, WARN, key=[OK, WARN, BAD].index)
            note(WARN, f"住所：町名の頭を推測したもの {len(guess)}・同じ名前で収集日がちがう町 {len(dupn)}",
                 names_html(guess + dupn) + steps("市の PDF と見くらべて、合っているか確かめる",
                                                  "まちがっていたら calendar.py の PREFIX_FIX に手で書く"))
    row["addr"] = (lv, main, "・".join(parts))


def steps(*items):
    return "<ol>" + "".join(f"<li>{x}</li>" for x in items) + "</ol>"


# license.json の「元」には作業のメモ（ファイルの名前・見くらべた結果・色の話）も入っているので、人に見せるときははぶく
SRC_MEMO = re.compile(r"OCR|見くらべ|合って|読ん|読み取|読む|書き写|画像|図形|文字が|文字を|r2ka|保存|自動|色は|の色|マスの|札の|HTML|同じもの|使った|^色$")


def src_human(t):
    """license.json の「元」を、人に見せる形（資料の名前だけ）にする"""
    t = re.sub(r"\s*(?<![/:\w.])[A-Za-z0-9_\-]+\.(?:json|csv|xlsx?|pdf|html?)\b", "", t)   # ファイルの名前（URL の中はそのまま）
    ss = t.split("。")
    t = "。".join([ss[0]] + [s for s in ss[1:] if not re.search(r"見くらべ|照合|合って|色は|^\s*$", s)])

    def paren(mt):
        parts = [p.strip() for p in re.split(r"[、。,]", mt.group(1)) if p.strip()]
        parts = [p for p in parts if not SRC_MEMO.search(p)]
        return f"（{'、'.join(parts)}）" if parts else ""
    for _ in range(2):
        t = re.sub(r"[（(]([^（）()]*)[）)]", paren, t)
    t = re.sub(r"\s*を\s*OCR\s*で読み取ったもの", "", t)
    t = re.sub(r"・{2,}", "・", t)
    t = re.sub(r"\s+（", "（", t)
    t = re.sub(r"[・、\s]+(?=（|$|、|。)", "", t)
    return t.strip(" ・、。")


def info_human(t):
    """license.json の「使っている情報」から、作業のメモ（見くらべ用・読み取った・書き写した）をはぶく"""
    t = re.sub(r"を読み取った(?=\d)", "の", t)                  # 「早見表を読み取った1214件」→「早見表の1214件」
    t = re.sub(r"、[^、。（]*（見くらべ用?）", "", t)              # 見くらべるためだけに使った資料（アプリには出ない）
    t = re.sub(r"見くらべ用?・|・見くらべ用?", "", t)

    def paren(mt):
        ss = [s for s in mt.group(1).split("。") if s.strip() and not re.search(r"読み取った|書き写した|見くらべ", s)]
        return f"（{'。'.join(ss)}）" if ss else ""
    t = re.sub(r"（([^（）]*)）", paren, t)
    return t


FREE = ("可", "出典表示で可")   # 許可がいらない（オープンデータ・出典を書けば使える）
REC_RESULTS = ["問い合わせた（返事待ち）", "許可", "条件つきで許可", "許可されなかった", "その他"]   # 許可の記録の「結果」（admin.py と同じ）
MAIL_SUBJECT = "「ごみ出しカレンダー」アプリでの資料の利用について（お願い）"


def mail_of(c):
    """問い合わせ先の「メール」から、メールアドレスを取り出す（「市のサイトのメールフォーム」のように、アドレスでないこともある）"""
    mt = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", c.get("メール", ""))
    return mt.group(0) if mt else ""


def form_of(c):
    """問い合わせ先の「メール」に書いてある、問い合わせフォームの URL"""
    mt = re.search(r"https?://[^\s）)]+", c.get("メール", ""))
    return mt.group(0) if mt else ""


def contact_li(c):
    """問い合わせ先の1行（メールアドレスはリンク、フォームの URL はリンク、それ以外はそのまま）"""
    mail, form, raw = mail_of(c), form_of(c), c.get("メール", "")
    if mail:
        extra = f'　<a href="mailto:{h(mail)}">{h(mail)}</a>' + (f"（{h(raw.replace(mail, '').strip(' （）'))}）" if raw.strip() != mail else "")
    elif form:
        extra = f'　<a href="{h(form)}" target="_blank" rel="noopener">問い合わせフォーム</a>'
    else:
        extra = f"　{h(raw)}" if raw else ""
    tel = f"　電話 {h(c['電話'])}" if c.get("電話") else ""
    return f"<li>{h(c['課'])}{tel}{extra}</li>"


def rec_row(r, i):
    """許可の記録の1行（表の行）"""
    return (f'<tr data-i="{i}"><td>{h(r.get("日付", ""))}</td><td>{h(r.get("相手", ""))}</td><td><b>{h(r.get("結果", ""))}</b></td>'
            f'<td>{h("・".join(r.get("情報", [])))}</td><td>{h(r.get("条件", ""))}</td><td>{h(r.get("メモ", ""))}</td>'
            f'<td><button type="button" class="rec-del">消す</button></td></tr>')


def rec_html(m, lic, need):
    """許可の記録（これまでの記録と、記録を足す欄）"""
    recs = lic.get("許可の記録", [])
    names = list(dict.fromkeys(c["課"].split("（")[0] for c in lic.get("許可の問い合わせ先", [])))
    out = ['<h4>許可の記録</h4><div class="wrap2"><table class="lic rec"><thead><tr><th>日付</th><th>相手</th><th>結果</th><th>情報</th>'
           '<th>条件</th><th>メモ</th><th></th></tr></thead><tbody>'
           + "".join(rec_row(r, i) for i, r in enumerate(recs))
           + f'<tr class="rec-none"{" hidden" if recs else ""}><td colspan="7" class="muted">まだありません</td></tr></tbody></table></div>',
           f'<div class="rec-form"><label>日付 <input type="date" name="日付" value="{dt.date.today().isoformat()}"></label>'
           f'<label>相手 <input name="相手" list="rec-to-{h(m.code)}" placeholder="○○課 △△さん"></label>'
           f'<datalist id="rec-to-{h(m.code)}">' + "".join(f'<option value="{h(n)}">' for n in names) + "</datalist>"
           '<label>結果 <select name="結果">' + "".join(f"<option>{h(r)}</option>" for r in REC_RESULTS) + "</select></label>"
           '<span class="rec-data">情報 ' + "".join(f'<label><input type="checkbox" name="情報" value="{h(d["データ"])}" checked> {h(d["データ"])}</label>' for d in need) + "</span>"
           '<label>条件 <input name="条件" placeholder="出典を書く など"></label>'
           '<label>メモ <input name="メモ" placeholder="電話で聞いた など"></label>'
           '<button type="button" class="rec-add">記録する</button>'
           '<small class="muted">結果が「許可」「条件つきで許可」のときは、えらんだ情報の「許可をもらった」にも ✓ が付きます（日付は記録の日付）。</small></div>']
    return "".join(out)


def lic_need(lic):
    """(許可のいる情報, そのうち許可をまだもらっていない情報)。許可をもらった情報には「許可をもらった日」がある"""
    need = [d for d in lic.get("データごと", []) if d.get("商用利用") not in FREE]
    return need, [d for d in need if not d.get("許可をもらった日")]


def lic_how(m, lic):
    """商用利用：データごとの「公開データ」「許可をもらった」と、アプリに入れられるかの判定、問い合わせ先・例文"""
    rows = lic.get("データごと", [])
    need, miss = lic_need(lic)

    def link(x):
        # 見せるのは資料の名前だけ（もとの書き方は、マウスを乗せると出る）
        full = x.get("元", "")
        name = src_human(full)
        tip = f' title="{h(full)}"' if full != name else ""
        if x.get("元のURL"):
            return f'<a href="{h(x["元のURL"])}" target="_blank" rel="noopener"{tip}>{h(name)}</a>'
        return f"<span{tip}>{h(name)}</span>"

    out = [f'<div class="permit" data-code="{h(m.code)}">'
           f'<p class="judge"></p>'
           f"<p class=\"muted\">データごとに、<b>公開データ</b>（オープンデータや、出典を書けば使えるもの）か、<b>許可をもらった</b>かを見ます。"
           f"どちらかに ✓ がつけば、その情報はアプリに入れられます。すべてに ✓ がつけば、{h(m.name)}をアプリ（ストア版）に入れられます。"
           f"（利用条件は {h(lic.get('確認した日', ''))} に確認）</p>",
           '<div class="wrap2"><table class="lic"><thead><tr><th>情報</th><th>アプリで使っているもの</th><th>元にした資料</th><th>市のきまり</th>'
           '<th>公開データ</th><th>許可をもらった</th><th>アプリに</th></tr></thead><tbody>']
    for x in rows:
        free = x.get("商用利用") in FREE
        got = x.get("許可をもらった日", "")
        pub = f'<td class="c ok"><b>✓</b><br><small>{h(x["商用利用"])}</small></td>' if free else '<td class="c muted">－</td>'
        if free:
            per = '<td class="c muted"><small>いらない</small></td>'
        else:
            per = (f'<td class="c"><label class="permit-cb"><input type="checkbox" data-permit="{h(x["データ"])}"{" checked" if got else ""}> 許可をもらった</label>'
                   f'<br><small class="permit-day">{h(got)}</small><br><small class="muted">市のきまり：{h(x["商用利用"])}</small></td>')
        out.append(f'<tr data-free="{1 if free else 0}"><td><b>{h(x["データ"])}</b></td><td>{h(info_human(x.get("使っている情報", "")))}</td><td>{link(x)}</td>'
                   f'<td>{h(x.get("利用条件", ""))}</td>{pub}{per}<td class="c verdict"></td></tr>')
    out.append('</tbody></table></div><pre class="log permit-log" hidden></pre>')
    site = lic.get("サイトの利用条件", {})
    if site.get("URL"):
        out.append(f'<p>市のサイトの利用条件：<a href="{h(site["URL"])}" target="_blank" rel="noopener">{h(site["URL"])}</a>'
                   f'<br><span class="muted">{h(site.get("内容", ""))}</span></p>')
    contacts = lic.get("許可の問い合わせ先", [])
    if contacts:
        out.append("<h4>問い合わせ先</h4><ul>" + "".join(contact_li(c) for c in contacts) + "</ul>")
    # 例文のあて先は、ごみのデータを作っている課（なければ最初の課）
    main = next((c for c in contacts if "ごみのデータ" in c["課"]), contacts[0] if contacts else None)
    dept = main["課"].split("（")[0] if main else "ご担当課"
    letter = (f"{m.name} {dept} ご担当者さま\n\n"
              "個人で「ごみ出しカレンダー」という、ごみの収集日と分け方を調べるアプリ（ウェブ版と、Android・iPhone のアプリ）を作っています。\n"
              "今後、アプリストアで無料（広告つき）で公開することを考えています。\n\n"
              "アプリでは、貴市の資料をもとに、次の情報をアプリ用の形に直して表示しています。\n\n"
              + "".join(f"■ {x['データ']}\n　使っている情報：{info_human(x.get('使っている情報', ''))}\n"
                        f"　元にした資料：{src_human(x.get('元', ''))}\n\n" for x in miss)
              + "冊子のイラストや画像は使っていません。文章は、アプリ用に短くまとめ直しています。\n"
              "アプリには「市の公式アプリではないこと」「出典」「問い合わせ先として貴市の担当課」を表示しています。\n\n"
              "この使い方でアプリを公開してよいか、また、出典の書き方などの条件があれば教えていただけますでしょうか。\n"
              "（お名前・連絡先）")
    mails = [(c, mail_of(c)) for c in contacts if mail_of(c)]
    forms = [(c, form_of(c)) for c in contacts if form_of(c) and not mail_of(c)]
    how = "送ったら、下の「許可の記録」に「問い合わせた（返事待ち）」と記録しておきます。"
    if miss:
        out.append(f'<h4>問い合わせの例文</h4><p class="muted">まだ許可をもらっていない情報（{h("・".join(x["データ"] for x in miss))}）について聞く文です。</p><textarea class="letter" readonly rows="{min(40, letter.count(chr(10)) + 2)}">{h(letter)}</textarea>'
                   '<button class="copy" type="button" onclick="const t=this.previousElementSibling;t.select();'
                   'if(navigator.clipboard)navigator.clipboard.writeText(t.value);this.textContent=&quot;写しました&quot;">文を写す</button>')
        if mails:
            out.append('<p class="mail-row">' + "".join(
                f'<button type="button" class="mail" data-to="{h(a)}" data-subject="{h(MAIL_SUBJECT)}">メールの下書きを開く（{h(c["課"].split("（")[0])}）</button>'
                f'<a class="gmail" target="_blank" rel="noopener" href="https://mail.google.com/mail/?view=cm&amp;to={h(urllib.parse.quote(a))}&amp;su={h(urllib.parse.quote(MAIL_SUBJECT))}">Gmail で開く</a>'
                for c, a in mails) + '</p><p class="muted mail-hint">ボタンを押すと、例文を写してから、あて先と件名の入ったメールが開きます。'
                "本文の欄に貼り付けて（Ctrl+V）、最後の「（お名前・連絡先）」を書きかえてから、ご自分で送ってください。" + how + "</p>")
        if forms:
            out.append('<p class="mail-row">' + "".join(f'<a href="{h(u)}" target="_blank" rel="noopener">問い合わせフォームを開く（{h(c["課"].split("（")[0])}）</a>' for c, u in forms)
                       + '</p><p class="muted">問い合わせフォームは、「文を写す」で写してから、フォームの本文に貼り付けて、ご自分で送ってください。'
                       "「区政全体の窓口」「市政全体の窓口」は担当課のフォームではないので、本文の最初に「ごみの担当課へ」と書いておくと届きやすくなります。" + how + "</p>")
        if not mails and not forms:
            out.append('<p class="muted">この自治体はメールのあて先が分からないので、上の問い合わせ先に電話するか、市のサイトの問い合わせフォームに例文を貼り付けて送ります。</p>')
    out.append(rec_html(m, lic, need))
    out.append("<h4>許可をもらったら</h4>" + steps(
        "上の「許可の記録」に、日付・相手・結果（許可・条件つきで許可）・条件を書いて「記録する」を押す。えらんだ情報の「許可をもらった」に ✓ が付く"
        f"（管理アプリで開いているときだけ。<code>gomiappV3.1/tools/munis/{h(m.path)}/license.json</code> に入る）",
        "出典の書き方の指定があれば、アプリの下の出典（<code>city.js</code> の footer）を直す",
        "「状況一覧を作り直す」で、表の「商用利用」が緑（入れられる）になるか確かめる"))
    out.append('<p class="muted">許可が取れない情報は、オープンデータに切り替えるか、自分のことばで書き直すか、その自治体は後回しにします。'
               "法律の判断ではないので、迷ったら市に確かめます。</p></div>")
    return "".join(out)


OD_OLD_DAYS = 730   # オープンデータがこれより長く更新されていなければ「古くなっていないか」と出す（opendata.py の DATASETS の old_days で変えられる）


def _opendata_used(m, web, note, today):
    """この自治体が使っているオープンデータ（用途の名前）。古さも調べて note に出す"""
    import opendata as OD
    used = []
    sets = []
    mod = m.module("opendata")
    if mod:
        sets += [(ds["use"], ds["url"], m.src_dir / "オープンデータ" / ds["file"], ds) for ds in mod.DATASETS]
    cal_mod = m.module("calendar")
    if cal_mod and getattr(cal_mod, "DATASET", None):
        sets.append(("収集日", cal_mod.DATASET, None, {}))   # 収集日は毎年の更新（status の「次のカレンダー」）で見る
    for use, url, path, ds in sets:
        used.append(use.split("（")[0])
        local = OD.meta(path) if path else None
        modified = local["modified"] if local else ""
        if web:
            try:
                import web as W
                res = next((r for r in OD.info(url, W)["resources"] if ds.get("pick", lambda r: False)(r)), None)
                cat = res["modified"] if res else ""
                if path and cat and cat != modified:
                    note(WARN, f"オープンデータ「{use}」がカタログで新しくなっています（{cat}）",
                         steps(f"<code>python gomiappV3.1/tools/update_opendata.py {m.code}</code> で取ってきて作り直す",
                               "アプリで品目などを見て、おかしくないか確かめる", "GitHub Desktop で Commit → Push origin"))
                modified = modified or cat
            except Exception as e:
                note(WARN, f"オープンデータ「{use}」のカタログを調べられませんでした（{e}）")
        if path and not path.exists():
            note(WARN, f"オープンデータ「{use}」のファイルが元データにありません",
                 f"<p><code>python gomiappV3.1/tools/update_opendata.py {m.code}</code> で取ってきます。</p>")
        try:
            if modified and (today - dt.date.fromisoformat(modified)).days > ds.get("old_days", OD_OLD_DAYS):
                note(WARN, f"オープンデータ「{use}」は {modified} から更新されていません",
                     steps(f'<a href="{h(url)}" target="_blank" rel="noopener">カタログのページ</a>で、新しいものが出ていないか見る',
                           "市のサイトの分別の冊子やカレンダーが、これより新しく改定されていないか見る",
                           "古くなっていたら、市にオープンデータの更新をお願いするか、市の資料に戻す（Claude に相談）"))
        except ValueError:
            pass
    return used


CSS = """
:root{--bg:#f6f5f1;--surface:#fff;--line:#e1ded6;--text:#1f2421;--muted:#636a66;--accent:#2f8f5b;
  --ok:#2f8f5b;--ok-bg:#e6f4ec;--warn:#9a6a00;--warn-bg:#fdf3d8;--bad:#c0392b;--bad-bg:#fbe6e3}
@media (prefers-color-scheme: dark){:root{--bg:#141715;--surface:#1d211f;--line:#323834;--text:#e9ece9;--muted:#a1a9a4;
  --accent:#4fb87d;--ok:#4fb87d;--ok-bg:#1b3125;--warn:#e0b44a;--warn-bg:#3a3018;--bad:#f0705a;--bad-bg:#3d1f1b}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 system-ui,-apple-system,"Hiragino Sans","Yu Gothic UI",sans-serif}
main{max-width:1200px;margin:0 auto;padding:20px 16px 40px}
h1{font-size:22px;margin:0 0 4px} h2{font-size:17px;margin:28px 0 8px}
.sub{color:var(--muted);margin:0 0 16px;font-size:13px}
.sum{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:8px;margin:0 0 8px}
.sum div{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:8px 12px}
.sum b{display:block;font-size:20px} .sum span{color:var(--muted);font-size:12px}
.wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--line);border-radius:12px}
table{border-collapse:collapse;width:100%;min-width:900px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600;white-space:nowrap;background:var(--surface);position:sticky;top:0}
tr:last-child td{border-bottom:0}
td.pref{color:var(--muted);font-size:13px;white-space:nowrap}
td.name{white-space:nowrap} td.name small{color:var(--muted);font-size:12px} td.name small.pop{display:block;font-size:11.5px}
.c{white-space:nowrap}
.c b{display:inline-block;padding:1px 8px;border-radius:999px;font-size:13px;font-weight:600}
.c small{display:block;color:var(--muted);font-size:12px;white-space:normal}
.ok b{background:var(--ok-bg);color:var(--ok)} .warn b{background:var(--warn-bg);color:var(--warn)} .bad b{background:var(--bad-bg);color:var(--bad)}
ul.notes{margin:0;padding:0;list-style:none;background:var(--surface);border:1px solid var(--line);border-radius:12px}
ul.notes li{padding:8px 12px;border-bottom:1px solid var(--line)} ul.notes li:last-child{border-bottom:0}
.tag{display:inline-block;font-size:12px;font-weight:700;padding:0 6px;border-radius:4px;margin-right:6px}
.tag.warn{background:var(--warn-bg);color:var(--warn)} .tag.bad{background:var(--bad-bg);color:var(--bad)} .tag.info{background:var(--bg);color:var(--muted);border:1px solid var(--line)}
.howto{color:var(--muted);font-size:13px} code{font-size:12px;background:var(--bg);padding:1px 5px;border-radius:4px}
ul.notes details summary{cursor:pointer;list-style:none}
ul.notes details summary::-webkit-details-marker{display:none}
ul.notes details summary::after{content:"▸ くわしく";float:right;color:var(--accent);font-size:12.5px;font-weight:700;margin-left:8px}
ul.notes details[open] summary::after{content:"▾ とじる"}
.how{margin:8px 0 4px;padding:10px 12px;background:var(--bg);border-radius:10px;font-size:14px}
.how p{margin:4px 0 8px} .how ol,.how ul{margin:4px 0 8px;padding-left:1.4em} .how li{margin:3px 0}
.how h4{margin:12px 0 4px;font-size:13.5px}
.muted{color:var(--muted);font-size:13px}
.how a{color:var(--accent);word-break:break-all} .how code,.howto code,.sub code{word-break:break-all}
.wrap2{overflow-x:auto}
table.lic{min-width:640px;background:var(--surface);border:1px solid var(--line);border-radius:8px;font-size:13px}
table.lic th{position:static}
.permit p.judge{padding:8px 12px;border-radius:8px;margin:8px 0} .permit p.judge.ok{background:var(--ok-bg);color:var(--ok)} .permit p.judge.bad{background:var(--bad-bg);color:var(--bad)}
label.permit-cb{white-space:nowrap;cursor:pointer;font-weight:700}
.rec-form{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:6px 0;font-size:13px}
.rec-form input:not([type=checkbox]),.rec-form select{font:inherit;padding:2px 6px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--text)}
.rec-form .rec-data label{margin-right:8px;white-space:nowrap} .rec-form small{flex-basis:100%}
.rec-form button,button.rec-del,button.mail{border:1px solid var(--line);background:var(--surface);color:var(--text);border-radius:999px;padding:3px 12px;font-size:13px;cursor:pointer}
p.mail-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center} a.gmail{font-size:13px}
.letter{width:100%;font:13px/1.6 system-ui,-apple-system,"Hiragino Sans","Yu Gothic UI",sans-serif;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--text);resize:vertical}
.copy{margin-top:6px;border:1px solid var(--accent);background:var(--surface);color:var(--accent);font-weight:700;border-radius:999px;padding:4px 14px;cursor:pointer}
a.cell{color:inherit;text-decoration:none;display:block} a.cell b::after{content:" ›"}
td.name a{color:inherit} .tag.ok{background:var(--ok-bg);color:var(--ok)}
table.kv{min-width:0;font-size:13px} table.kv th{position:static;width:9em;white-space:nowrap}
ul.chk{margin:4px 0 10px;padding-left:1.2em} ul.chk li{margin:2px 0}
.bar{display:inline-flex;width:140px;height:9px;border-radius:5px;overflow:hidden;background:var(--line);vertical-align:middle;margin-left:8px}
.bar.big{display:flex;width:100%;height:14px;margin:6px 0}
.bar i,.legend i{display:block;height:100%} .legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 4px 0 12px}
i.done{background:var(--ok)} i.fix{background:var(--bad)} i.wip{background:var(--warn)} i.todo{background:var(--line)}
.legend{font-size:12.5px;color:var(--muted);margin:0 0 8px}
ul.prefs{list-style:none;margin:0;padding:0;background:var(--surface);border:1px solid var(--line);border-radius:12px}
ul.prefs>li{padding:6px 12px;border-bottom:1px solid var(--line)} ul.prefs>li:last-child{border-bottom:0}
ul.prefs summary{cursor:pointer} ul.prefs .cnt{color:var(--muted);font-size:13px;margin-left:8px}
ul.munis{display:flex;flex-wrap:wrap;gap:4px;list-style:none;margin:8px 0 4px;padding:0}
ul.munis li{font-size:12.5px;padding:1px 8px;border-radius:999px;border:1px solid var(--line);color:var(--muted)}
ul.munis li small{margin-left:3px;font-size:10.5px}
em.app{font-style:normal;font-size:10px;margin-left:4px;padding:0 5px;border-radius:999px;background:#e8e0f7;color:#5b3fa0}
ul.munis li.done{background:var(--ok-bg);color:var(--ok);border-color:transparent} ul.munis li.fix{background:var(--bad-bg);color:var(--bad);border-color:transparent}
ul.munis li.wip{background:var(--warn-bg);color:var(--warn);border-color:transparent} ul.munis a{color:inherit}
:target{scroll-margin-top:12px}
details.sec{margin:14px 0 0;border-top:1px solid var(--line);padding-top:4px}
details.sec>summary{cursor:pointer;list-style:none}
details.sec>summary::-webkit-details-marker{display:none}
details.sec>summary h2{display:inline-block;margin:10px 0 8px}
details.sec>summary h2::before{content:"▸";display:inline-block;width:1.1em;color:var(--accent)}
details.sec[open]>summary h2::before{content:"▾"}
details.sec>summary h2 .cnt{color:var(--muted);font-size:13px;font-weight:400;margin-left:10px}
details.pg{background:var(--surface);border:1px solid var(--line);border-radius:12px;margin:0 0 8px}
details.pg>summary{cursor:pointer;padding:8px 12px;list-style:none}
details.pg>summary::-webkit-details-marker{display:none}
details.pg>summary::before{content:"▸";display:inline-block;width:1.1em;color:var(--accent)}
details.pg[open]>summary::before{content:"▾"}
details.pg .cnt{color:var(--muted);font-size:13px;margin:0 10px}
details.pg .wrap{border:0;border-top:1px solid var(--line);border-radius:0 0 12px 12px}
table.pt{table-layout:fixed;min-width:0;width:100%} table.pt th,table.pt td{overflow-wrap:anywhere;padding:8px 6px}
table.pt .c,table.pt td.name{white-space:normal} table.pt .c b{white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}
table.pt th{white-space:normal}
details.pg .wrap{overflow-x:visible}
label.pub{display:flex;width:fit-content;align-items:center;gap:3px;margin-top:4px;font-size:12px;color:var(--muted);cursor:pointer}
td.name a{display:block}
label.pubpref{float:right;display:inline-flex;align-items:center;gap:4px;font-size:12.5px;color:var(--muted);cursor:pointer}
label.pubpref small{margin-left:2px}
tr.hid td{opacity:.55} tr.hid label.pub{opacity:1;color:var(--bad);font-weight:700}
p.tools{margin:12px 0 0;display:flex;gap:6px;flex-wrap:wrap;align-items:center} p.tools .sp{flex:1}
p.tools label{font-size:13px;color:var(--muted)} p.tools select{font-size:13px;margin-left:4px}
.ubs{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}
button.ub{border:1px solid var(--accent);background:var(--surface);color:var(--accent);font-weight:700;border-radius:999px;padding:3px 12px;font-size:13px;cursor:pointer}
button.ub:disabled{opacity:.45;cursor:not-allowed}
td.c button.ub{display:block;margin-top:6px;padding:2px 8px;font-size:12px;white-space:normal;max-width:100%;text-align:left;line-height:1.3}
tr.logrow td{background:var(--bg)} tr.logrow pre.log{margin:0}
pre.log{background:#111;color:#dfe;font-size:12px;line-height:1.5;padding:8px 10px;border-radius:8px;max-height:320px;overflow:auto;white-space:pre-wrap;word-break:break-all;margin:6px 0} p.tools button{border:1px solid var(--line);background:var(--surface);color:var(--text);border-radius:999px;padding:3px 12px;font-size:13px;cursor:pointer}
"""

JS = r"""
function openHash(){ const el = location.hash && document.getElementById(location.hash.slice(1)); if (el){
  for (let p = el.parentElement; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true;
  const d = el.querySelector("details"); if (d) d.open = true; el.scrollIntoView({block:"start"}); } }
function secAll(o){ document.querySelectorAll("details.sec, details.pg").forEach(d => d.open = o); }
document.addEventListener("click", e => { const a = e.target.closest('a[href^="#"]'); if (a && a.getAttribute("href") === location.hash) openHash(); });
window.addEventListener("hashchange", openHash); openHash();
// 更新ボタン：admin.py（http://127.0.0.1:8766/）で開いたときは道具を動かし、ファイルで開いたときはコマンドを出す
const SERVED = location.protocol.startsWith("http");
if (!SERVED) document.querySelector(".admin-off").hidden = false;
const NY = new Date().getMonth() >= 3 ? new Date().getFullYear() + 1 : new Date().getFullYear();   // 次の年度
// 県ごと公開：一部だけ公開している県は、チェックを「－」（どちらでもない）で出す
document.querySelectorAll("input[data-pubpref][data-mixed]").forEach(x => x.indeterminate = true);
// 県の行（折りたたみの見出し）のチェックをおしたときは、県の表を開いたり閉じたりしない
document.addEventListener("click", e => {
  if (!e.target.closest("label.pubpref")) return;
  e.preventDefault();
  const cb = e.target.closest("label.pubpref").querySelector("input");
  if (cb.disabled) return;
  cb.checked = cb.indeterminate ? true : !cb.checked; cb.indeterminate = false;
  pubPref(cb);
});
async function pubPref(cb){
  const det = cb.closest("details.pg"), pref = det.dataset.pref, on = cb.checked;
  const log = document.getElementById("log-top"); log.hidden = false;
  if (!SERVED){ log.textContent = "公開を変えるには、python gomiappV3.1/tools/admin.py で開いてください。"; location.reload(); return; }
  cb.disabled = true;
  try {
    const r = await fetch("/api/run", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({tool:"publish", pref, on})});
    log.textContent = await r.text();
    if (r.ok) det.querySelectorAll("tr[data-code]").forEach(tr => { tr.classList.toggle("hid", !on); tr.querySelector("input[data-pub]").checked = on; });
    const n = det.querySelectorAll("tr[data-code]").length;
    det.querySelector("label.pubpref small").textContent = `（公開 ${r.ok && on ? n : r.ok ? 0 : "?"}/${n}）`;
  } catch(err){ log.textContent = "変えられませんでした：" + err + "（admin.py が止まっていないか見てください）"; }
  cb.disabled = false;
}
// 1つの自治体を変えたら、県のチェックと数も直す
function syncPref(det){
  const all = [...det.querySelectorAll("input[data-pub]")], n = all.filter(x => x.checked).length, cb = det.querySelector("input[data-pubpref]");
  cb.checked = n === all.length; cb.indeterminate = n > 0 && n < all.length;
  det.querySelector("label.pubpref small").textContent = `（公開 ${n}/${all.length}）`;
}
// 公開する・しない（data/municipalities.js の "hidden"）。admin.py で開いたときだけ変えられる
document.addEventListener("change", async e => {
  const cb = e.target.closest("input[data-pub]"); if (!cb) return;
  const tr = cb.closest("tr[data-code]"), log = tr.nextElementSibling.querySelector("pre.log");
  tr.nextElementSibling.hidden = false;
  if (!SERVED){ cb.checked = !cb.checked; log.textContent = "公開を変えるには、python gomiappV3.1/tools/admin.py で開いてください。"; return; }
  cb.disabled = true;
  try {
    const r = await fetch("/api/run", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({tool:"publish", code:tr.dataset.code, on:cb.checked})});
    log.textContent = await r.text();
    if (r.ok) tr.classList.toggle("hid", !cb.checked); else cb.checked = !cb.checked;
    syncPref(tr.closest("details.pg"));
  } catch(err){ cb.checked = !cb.checked; log.textContent = "変えられませんでした：" + err + "（admin.py が止まっていないか見てください）"; }
  cb.disabled = false;
});
// 外国語（3.2）：出す言語のチェック（gomiappV3.2/i18n/langs.js の GOMI_LANG_ON）。admin.py で開いたときだけ変えられる
document.addEventListener("change", async e => {
  const cb = e.target.closest("input[data-lang]"); if (!cb) return;
  const log = document.getElementById("log-lang"); log.hidden = false;
  if (!SERVED){ cb.checked = !cb.checked; log.textContent = "言語を変えるには、python gomiappV3.1/tools/admin.py で開いてください。"; return; }
  const all = [...document.querySelectorAll("input[data-lang]")];
  all.forEach(x => x.disabled = true);
  try {
    const on = all.filter(x => x.checked).map(x => x.dataset.lang);
    const r = await fetch("/api/run", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({tool:"langs", on})});
    log.textContent = await r.text();
    if (!r.ok) cb.checked = !cb.checked;
  } catch(err){ cb.checked = !cb.checked; log.textContent = "変えられませんでした：" + err + "（admin.py が止まっていないか見てください）"; }
  location.hash = "s-lang";
  setTimeout(() => location.reload(), 1200);
});
// 商用利用：データごとに「公開データ」か「許可をもらった」なら入れられる。全部そうなら、その自治体をアプリに入れられる
function permitJudge(box){
  const rows = [...box.querySelectorAll("table.lic:not(.rec) tbody tr")], miss = [];
  rows.forEach(tr => {
    const cb = tr.querySelector("input[data-permit]"), ok = tr.dataset.free === "1" || (cb && cb.checked);
    const v = tr.querySelector("td.verdict"); v.className = "c verdict " + (ok ? "ok" : "bad");
    v.innerHTML = ok ? "<b>✓ 入れられる</b>" : "<b>まだ</b>";
    if (!ok) miss.push(tr.querySelector("td b").textContent);
  });
  const j = box.querySelector("p.judge");
  j.className = "judge " + (miss.length ? "bad" : "ok");
  j.innerHTML = miss.length ? `<b>× まだアプリ（ストア版）に入れられません</b>（許可がまだ：${miss.join("・")}）`
                            : "<b>✓ アプリ（ストア版）に入れられます</b>（すべての情報が、公開データか許可あり）";
}
document.querySelectorAll("div.permit").forEach(permitJudge);
// 「許可をもらった」のチェック（license.json の「許可をもらった日」）。admin.py で開いたときだけ変えられる
document.addEventListener("change", async e => {
  const cb = e.target.closest("input[data-permit]"); if (!cb) return;
  const box = cb.closest("div.permit"), code = box.dataset.code, data = cb.dataset.permit, on = cb.checked;
  const log = box.querySelector("pre.permit-log"); log.hidden = false;
  if (!SERVED){ cb.checked = !on; log.textContent = "チェックを変えるには、管理アプリ（python gomiappV3.1/tools/admin.py）で開いてください。"; return; }
  cb.disabled = true;
  try {
    const r = await fetch("/api/run", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({tool:"permit", code, data, on})});
    const t = await r.text(); log.textContent = t;
    if (r.ok){
      const day = (t.match(/\d{4}-\d{2}-\d{2}/) || [""])[0];
      // 同じ自治体の表がほかにも出ていれば、そちらも合わせる
      document.querySelectorAll(`div.permit[data-code="${code}"]`).forEach(b => {
        b.querySelectorAll("input[data-permit]").forEach(x => { if (x.dataset.permit === data){ x.checked = on; x.closest("td").querySelector(".permit-day").textContent = on ? day : ""; } });
        permitJudge(b);
      });
    } else cb.checked = !on;
  } catch(err){ cb.checked = !on; log.textContent = "変えられませんでした：" + err + "（admin.py が止まっていないか見てください）"; }
  cb.disabled = false;
});
// 許可の記録（license.json の「許可の記録」に足す・消す）。admin.py で開いたときだけ
const escH = t => String(t).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
async function recPost(box, body){
  const log = box.querySelector("pre.permit-log"); log.hidden = false;
  if (!SERVED){ log.textContent = "記録するには、管理アプリ（python gomiappV3.1/tools/admin.py）で開いてください。"; return null; }
  try {
    const r = await fetch("/api/run", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(Object.assign({code:box.dataset.code}, body))});
    log.textContent = await r.text(); return r.ok;
  } catch(err){ log.textContent = "記録できませんでした：" + err + "（admin.py が止まっていないか見てください）"; return null; }
}
document.addEventListener("click", async e => {
  const add = e.target.closest("button.rec-add"), del = e.target.closest("button.rec-del"), mail = e.target.closest("button.mail");
  if (add){
    const box = add.closest("div.permit"), f = add.closest(".rec-form"), v = n => f.querySelector(`[name="${n}"]`).value.trim();
    const rec = {"日付": v("日付"), "相手": v("相手"), "結果": v("結果"), "情報": [...f.querySelectorAll('input[name="情報"]:checked')].map(x => x.value), "条件": v("条件"), "メモ": v("メモ")};
    if (!rec["相手"]){ alert("相手（課の名前など）を書いてください"); return; }
    add.disabled = true;
    if (await recPost(box, {tool:"record", rec})){
      const tb = box.querySelector("table.rec tbody"), i = tb.querySelectorAll("tr[data-i]").length;
      tb.querySelector("tr.rec-none").hidden = true;
      tb.querySelector("tr.rec-none").insertAdjacentHTML("beforebegin", `<tr data-i="${i}"><td>${escH(rec["日付"])}</td><td>${escH(rec["相手"])}</td><td><b>${escH(rec["結果"])}</b></td><td>${escH(rec["情報"].join("・"))}</td><td>${escH(rec["条件"])}</td><td>${escH(rec["メモ"])}</td><td><button type="button" class="rec-del">消す</button></td></tr>`);
      if (/^(許可|条件つきで許可)$/.test(rec["結果"])) box.querySelectorAll("input[data-permit]").forEach(x => {
        if (rec["情報"].includes(x.dataset.permit)){ x.checked = true; x.closest("td").querySelector(".permit-day").textContent = rec["日付"]; }
      });
      permitJudge(box);
      f.querySelectorAll('[name="条件"],[name="メモ"]').forEach(x => x.value = "");
    }
    add.disabled = false;
  }
  if (del){
    const box = del.closest("div.permit"), tr = del.closest("tr"), c = tr.querySelectorAll("td");
    if (!confirm(`${c[0].textContent} ${c[1].textContent} の記録を消しますか？（「許可をもらった」の ✓ はそのままです）`)) return;
    if (await recPost(box, {tool:"record_del", i:+tr.dataset.i, "日付":c[0].textContent, "相手":c[1].textContent})){
      const tb = tr.parentElement; tr.remove();
      tb.querySelectorAll("tr[data-i]").forEach((x, k) => x.dataset.i = k);
      tb.querySelector("tr.rec-none").hidden = tb.querySelectorAll("tr[data-i]").length > 0;
    }
  }
  if (mail){
    // 例文を写してから、あて先と件名だけ入れたメールを開く（本文は長いので、貼り付けてもらう）
    const ta = mail.closest("div.permit").querySelector("textarea.letter");
    try { await navigator.clipboard.writeText(ta.value); } catch(err){ ta.select(); document.execCommand("copy"); }
    location.href = `mailto:${mail.dataset.to}?subject=${encodeURIComponent(mail.dataset.subject)}`;
    mail.textContent = "例文を写しました。開いたメールの本文に貼り付けてください";
  }
});
const CMD = {status: () => ["status.py"], latest: c => [`download_sources.py ${NY} ${c} --list`],
  trynext: c => [`download_sources.py ${NY} ${c}`, `update_year.py ${NY} ${c} --preview`],
  switch: () => [`download_sources.py ${NY}`, `update_year.py ${NY}`, "check_muni.py", "status.py"]};
document.addEventListener("click", async e => {
  const b = e.target.closest("button.ub"); if (!b || b.disabled) return;
  const tr = b.closest("tr[data-code]"), code = tr ? tr.dataset.code : null, tool = b.dataset.tool;
  const logrow = tr ? tr.nextElementSibling : null;
  const log = logrow ? logrow.querySelector("pre.log") : document.getElementById("log-top");
  if (logrow) logrow.hidden = false; else log.hidden = false;
  if (!SERVED){ log.textContent = "この画面はファイルで開いているので、ボタンでは動かせません。gomi フォルダで次を順に実行してください：\n" + CMD[tool](code).map(c => "python gomiappV3.1/tools/" + c).join("\n"); return; }
  const all = document.querySelectorAll("button.ub"), was = [...all].map(x => x.disabled);
  all.forEach(x => x.disabled = true);
  log.textContent = "";
  try {
    const r = await fetch("/api/run", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({tool, code})});
    const rd = r.body.getReader(), dec = new TextDecoder();
    for (;;){ const {done, value} = await rd.read(); if (done) break; log.textContent += dec.decode(value, {stream:true}); log.scrollTop = log.scrollHeight; }
    if ((tool === "status" || tool === "switch") && r.ok && /うまくいきました/.test(log.textContent)) location.reload();
  } catch(err){ log.textContent += "\n動かせませんでした：" + err + "（admin.py が止まっていないか見てください）"; }
  all.forEach((x, i) => x.disabled = was[i]);
});
"""

COLS = [("cal", "収集日"), ("items", "品目"), ("city", "設定"), ("geo", "今いる場所"), ("addr", "住所"), ("src", "元データ"), ("tools", "道具"), ("lic", "商用利用"), ("fl", "外国語（公式）"), ("next", "次のカレンダー（市のサイト）")]


# ---------------- 全国の進み具合 ----------------
STATES = [("done", "できた"), ("fix", "直すことあり"), ("wip", "作業中"), ("todo", "未着手")]
KIND = {"city": "市", "designated": "政令指定都市", "special": "特別区", "town": "町", "village": "村"}


def todo_items(m):
    """README.md の「人がやること」のうち、まだチェックしていないもの"""
    f = m.tool_dir / "README.md"
    if not f.exists():
        return []
    t = f.read_text(encoding="utf-8")
    sec = re.search(r"^#+\s*人がやること\s*$(.*?)(?=^#+\s|\Z)", t, re.M | re.S)
    return re.findall(r"^\s*[-*]\s*\[ \]\s*(.+)$", sec.group(1), re.M) if sec else []


def progress(rows, checks):
    """全国の自治体（コード表）ごとの状態。登録してあれば自動チェックの結果で、できた・直すことあり。
    登録していなくて tools/munis/ にフォルダがあれば作業中"""
    lg = CM.load_lgcode()
    if not lg:
        return None, {}
    reg = {m.code: m for m, *_ in rows}
    wip = {d.name.split("_")[0] for d in (M.TOOLS / "munis").glob("*/*") if d.is_dir()}
    out = {}
    for code, g in lg.items():
        if g["kind"] == "ward":
            continue
        if code in reg:
            st = "fix" if any(lv == CM.BAD for lv, _ in checks.get(code, [])) else "done"
        elif code in wip:
            st = "wip"
        else:
            st = "todo"
        out[code] = (g, st)
    prefs = json.loads(CM.LGCODE.read_text(encoding="utf-8"))["prefs"]
    return prefs, out


def progress_html(prefs, prog):
    tot = {k: sum(1 for _, st in prog.values() if st == k) for k, _ in STATES}
    n = len(prog)
    html_ = [f"""<h2 id="progress">全国の進み具合</h2>
<p class="howto">総務省の全国地方公共団体コード（{n:,} 市区町村。政令指定都市の区は市にふくめる）のうち、
できた {tot['done']}・直すことあり {tot['fix']}・作業中 {tot['wip']}・未着手 {tot['todo']:,}。県をクリックすると自治体の一覧が出ます。
人口は令和2年国勢調査（<code>tools/build_population.py</code> で作る）。自治体は、できた・作業中・未着手ごとに人口の多い順です。</p>
<div class="bar big">{''.join(f'<i class="{k}" style="width:{tot[k] / n * 100:.3f}%"></i>' for k, _ in STATES if tot[k])}</div>
<p class="legend">{''.join(f'<span><i class="{k}"></i>{lb}</span>' for k, lb in STATES)}</p>
<ul class="prefs">"""]
    for p in prefs:
        ms = [(g, st) for g, st in prog.values() if g["pref"] == p["code"]]
        if not ms:
            continue
        c = {k: sum(1 for _, st in ms if st == k) for k, _ in STATES}
        started = len(ms) - c["todo"]
        items = "".join(
            f'<li class="{st}">' + (f'<a href="#m-{g["code"]}">' if st in ("done", "fix") else "")
            + f'{h(g["name"])}' + ("</a>" if st in ("done", "fix") else "") + app_badge(g["code"]) + f'<small>{h(KIND.get(g["kind"], ""))}{"・" + pop_txt(POP.get(g["code"])) if POP.get(g["code"]) else ""}</small></li>'
            for g, st in sorted(ms, key=lambda x: (["done", "fix", "wip", "todo"].index(x[1]), -(POP.get(x[0]["code"]) or 0), x[0]["code"])))
        html_.append(f'<li id="pref-{p["code"]}"><details{" open" if started else ""}><summary><b>{h(p["name"])}</b>'
                     f'<span class="cnt">{pop_txt(pop_of(p["code"])) + "・" if pop_of(p["code"]) else ""}{c["done"] + c["fix"]}/{len(ms)}{f"（作業中 {c[chr(119) + chr(105) + chr(112)]}）" if c["wip"] else ""}</span>'
                     f'<span class="bar">{"".join(f"<i class={chr(34)}{k}{chr(34)} style={chr(34)}width:{c[k] / len(ms) * 100:.2f}%{chr(34)}></i>" for k, _ in STATES if c[k])}</span></summary>'
                     f'<ul class="munis">{items}</ul></details></li>')
    html_.append("</ul>")
    return "".join(html_)


def detail_html(m, row, notes, checks, cols):
    """自治体ごとのくわしく：列の中身・自動チェック・人がやること・直すこと気をつけること"""
    res = checks.get(m.code, [])
    bad = sum(1 for lv, _ in res if lv == CM.BAD)
    todo = todo_items(m)
    lv = "bad" if bad or any(n[0] == BAD for n in notes) else "warn" if todo or any(n[0] == WARN for n in notes) else "ok"
    label = "直すことあり" if lv == "bad" else "人がやること・注意あり" if lv == "warn" else "問題なし"
    cells = "".join(f'<tr><th>{h(t)}</th><td class="c {row[k][0]}"><b>{h(row[k][1])}</b><small>{h(row[k][2])}</small></td></tr>'
                    for k, t in cols if k in row)
    chk = "".join(f'<li><span class="tag {"bad" if l == CM.BAD else "warn" if l == CM.WARN else "info"}">{h(l)}</span>{h(t)}</li>' for l, t in res) \
        or "<li>問題なし</li>"
    td = "".join(f"<li>☐ {h(t)}</li>" for t in todo) or "<li>なし（README.md の「## 人がやること」にチェック欄で書く）</li>"
    ns = "".join(f'<li><a href="#{k}">{h(t)}</a></li>' if k else f"<li>{h(t)}</li>" for l, t, _, k in notes if l != INFO) or "<li>なし</li>"
    return (f'<li id="m-{m.code}"><details><summary><span class="tag {lv}">{label}</span><b>{h(m.pref_name)} {h(m.name)}</b>'
            f'<small class="muted">　{h(m.code)}</small></summary><div class="how">'
            f'<div class="wrap2"><table class="kv">{cells}</table></div>'
            f'<h4>自動チェック（check_muni.py）：直す {bad}</h4><ul class="chk">{chk}</ul>'
            f'<h4>人がやること（README.md）</h4><ul class="chk">{td}</ul>'
            f'<h4>直すこと・気をつけること</h4><ul class="chk">{ns}</ul>'
            f'{app_html(m.code)}'
            f'<p class="muted">道具：<code>gomiappV3.1/tools/munis/{h(m.path)}/</code>　データ：<code>gomiappV3.1/data/{h(m.path)}/</code>　'
            f'元データ：<code>元データ/{h(m.src_dir.relative_to(M.SOURCES).as_posix())}/</code></p>'
            '</div></details></li>')


def act_btn(tool, label, tip):
    """表の中の更新ボタン（admin.py で開いたときに動く）"""
    return f'<button type="button" class="ub" data-tool="{tool}" title="{h(tip)}">{h(label)}</button>'


def main():
    web = "--web" in sys.argv
    today = dt.date.today()
    for a in sys.argv[1:]:
        if a.startswith("--date="):
            today = dt.date.fromisoformat(a[7:])
    now_fy = fiscal_year(today)
    hol = json.loads((M.DATA / "holidays.js").read_text(encoding="utf-8").split("window.GOMI_HOLIDAYS = ", 1)[1].rstrip().rstrip(";"))
    geo_cities = {}
    for f in M.GEO.glob("*.json"):
        if f.name != "index.json":
            geo_cities.update(json.loads(f.read_text(encoding="utf-8")).get("cities", {}))
    # 郵便番号一覧（tools/build_zip.py で作る）。県ごと
    zips = {}
    zdir = M.SOURCES / "全国" / "郵便番号" / "県別"
    for f in zdir.glob("*.json"):
        if f.name != "index.json":
            zips[f.name[:2]] = json.loads(f.read_text(encoding="utf-8"))
    rows, all_notes = [], []
    for m in sorted(M.munis(), key=lambda m: m.code):   # 自治体コードの番号順
        print("調べています:", m)
        row, notes = check_muni(m, now_fy, hol["year"], geo_cities, web, today, zips)
        rows.append((m, row, notes))
        all_notes += [(lv, m, t, how, key) for lv, t, how, key in notes]
    cols = [c for c in COLS if web or c[0] != "next"]
    lg = CM.load_lgcode()
    checks = {m.code: CM.check(m, lg, geo_cities) for m, *_ in rows}
    lg_prefs, prog = progress(rows, checks)
    e = html.escape
    n_bad = sum(1 for lv, *_ in all_notes if lv == BAD)
    n_warn = sum(1 for lv, *_ in all_notes if lv == WARN)
    prefs = {m.pref for m, *_ in rows}
    cov = sum(pop_of(m.code) or 0 for m, *_ in rows)   # アプリに入っている自治体の人口の合計（令和2年国勢調査）
    body = [f"""<main>
<h1>ごみ出しカレンダー 状況一覧</h1>
<p class="sub">{today:%Y年%m月%d日} に作成（今は{reiwa(now_fy)}）。作り直すには <code>python gomiappV3.1/tools/status.py</code>{'' if web else '（市のサイトに次の年度が出ているかも調べるときは <code>--web</code> を付ける）'}</p>
<div class="sum">
  <div><b>{len(prefs)}</b><span>都道府県</span></div>
  <div><b>{len(rows)}</b><span>自治体</span></div>
  {f'<div><b>{pop_txt(cov, "")}</b><span>入っている人口（全国の {cov / POP["00000"] * 100:.1f}%）</span></div>' if POP else ''}
  <div><b>{sum(1 for m, r, _ in rows if r['cal'][0] == OK)}</b><span>収集日が今の年度</span></div>
  <div><b>{n_bad}</b><span>直すこと</span></div>
  <div><b>{n_warn}</b><span>気をつけること</span></div>
  <div><b>{reiwa(hol['year'])}</b><span>祝日のデータ</span></div>
  {f'<div><b>{sum(1 for _, st in prog.values() if st in ("done", "fix"))}/{len(prog):,}</b><span><a href="#progress">全国の進み具合</a></span></div>' if prog else ''}
</div>
<p class="tools"><button type="button" onclick="secAll(true)">すべて開く</button><button type="button" onclick="secAll(false)">すべて閉じる</button>
<span class="sp"></span>{act_btn("status", "状況一覧を作り直す", "status.py")}
{act_btn("switch", f"{reiwa(now_fy + 1)}に切り替える（全部）", "全部の自治体の収集日を次の年度にする")
 .replace("<button ", "<button disabled " if today < dt.date(now_fy + 1, 3, 1) else "<button ")}</p>
<p class="muted">表の「元データ」の<b>最新をチェック</b>で、市のサイトに{reiwa(now_fy + 1)}のカレンダーが出ているかを見て、「道具」の<b>{reiwa(now_fy + 1)}を試す</b>で、取ってきて読み取れるかを試します（アプリのデータは変えません）。
アプリには1年度分しか入らないので、全部の切り替えは {now_fy + 1}年3月1日から押せます。</p>
<p class="admin-off muted" hidden>ボタンを使うときは、<code>python gomiappV3.1/tools/admin.py</code> で開いてください（このパソコンの中だけで動きます）。今はボタンを押すと、動かすコマンドが出ます。</p>
<pre class="log" id="log-top" hidden></pre>
<details class="sec" id="s-table" open><summary><h2>自治体ごと</h2></summary>
<p class="howto">都道府県をクリックすると、その県の自治体の表が出ます。</p>"""]
    # 県ごとに表が分かれても列がそろうように、列の幅を決めておく（割合。画面の幅に合わせて、横にはみ出さない）
    width = {"name": 12, "cal": 10, "items": 9, "city": 8, "geo": 10, "addr": 14, "src": 11, "tools": 10, "lic": 16, "fl": 10, "next": 12}
    ws = [width["name"]] + [width.get(k, 10) for k, _ in cols]
    head = (f'<colgroup>{"".join(f"<col style={chr(34)}width:{w / sum(ws) * 100:.2f}%{chr(34)}>" for w in ws)}</colgroup>'
            f"<thead><tr><th>自治体</th>{''.join(f'<th>{h(t)}</th>' for _, t in cols)}</tr></thead>")
    tbl = '<table class="pt">'
    hidden = {x["code"] for x in M.registry()["munis"] if x.get("hidden")}   # 管理アプリで「公開しない」にした自治体
    groups = {}
    for r in rows:
        groups.setdefault(r[0].pref, []).append(r)
    for pcode, grp in sorted(groups.items()):
        nb = sum(1 for _, row, _ in grp for k, _ in cols if k in row and row[k][0] == BAD)
        nw = sum(1 for _, row, _ in grp for k, _ in cols if k in row and row[k][0] == WARN)
        tags = (f'<span class="tag bad">赤 {nb}</span>' if nb else "") + (f'<span class="tag warn">黄 {nw}</span>' if nw else "")             or '<span class="tag ok">問題なし</span>'
        npub = sum(1 for m, _, _ in grp if m.code not in hidden)
        pstate = "checked" if npub == len(grp) else "" if npub == 0 else "data-mixed"
        body.append(f'<details class="pg" id="t-{h(pcode)}" data-pref="{h(pcode)}"><summary><b>{h(pcode)} {h(grp[0][0].pref_name)}</b>'
                    f'<span class="cnt">{len(grp)} 自治体{f"・人口 {pop_txt(sum(pop_of(m.code) or 0 for m, *_ in grp))}（県の {sum(pop_of(m.code) or 0 for m, *_ in grp) / pop_of(pcode) * 100:.0f}%）" if pop_of(pcode) else ""}</span>{tags}'
                    f'<label class="pubpref" title="この県の自治体をまとめて公開する・しない"><input type="checkbox" data-pubpref {pstate}> 県ごと公開'
                    f'<small>（公開 {npub}/{len(grp)}）</small></label></summary><div class="wrap">{tbl}{head}<tbody>')
        for m, row, notes in grp:
            keys = {n[3] for n in notes}   # くわしくへ飛べる列（商用利用・住所）
            act = {"src": act_btn("latest", "最新をチェック", f"市のサイトに{reiwa(now_fy + 1)}のカレンダーが出ているか見る（保存しない）"),
                   "tools": act_btn("trynext", f"{reiwa(now_fy + 1)}を試す", "取ってきて、読み取れるか試す（アプリのデータは変えない）")}
            cells = "".join(
                (f'<td class="c {row[k][0]}"><a class="cell" href="#{k}-{m.code}"><b>{h(row[k][1])}</b><small>{h(row[k][2])}</small></a>{act.get(k, "")}</td>'
                 if f"{k}-{m.code}" in keys else
                 f'<td class="c {row[k][0]}"><b>{h(row[k][1])}</b><small>{h(row[k][2])}</small>{act.get(k, "")}</td>') if k in row else "<td></td>"
                for k, _ in cols)
            pub = m.code not in hidden
            body.append(f'<tr data-code="{h(m.code)}"{"" if pub else " class=" + chr(34) + "hid" + chr(34)}><td class="name"><a href="#m-{h(m.code)}"><small>{h(m.code)}</small> <b>{h(m.name)}</b>{f' <small class="pop">{pop_txt(pop_of(m.code))}</small>' if pop_of(m.code) else ""}</a>'
                        f'<label class="pub" title="アプリに出すかどうか（data/municipalities.js）"><input type="checkbox" data-pub{" checked" if pub else ""}> 公開</label></td>{cells}</tr>'
                        f'<tr class="logrow" hidden><td colspan="{len(cols) + 1}"><pre class="log"></pre></td></tr>')
        body.append("</tbody></table></div></details>")
    body.append("</details>")
    body.append(lang_html())
    body.append('<details class="sec" id="s-detail"><summary><h2>自治体ごとのくわしく</h2></summary><p class="howto">自治体の名前をクリックすると、表の中身・自動チェックの結果・人がやること（README.md）が出ます。</p><ul class="notes">'
                + "".join(detail_html(m, row, notes, checks, cols) for m, row, notes in rows) + "</ul></details>")
    if prog:
        body.append('<details class="sec" id="s-progress">' + progress_html(lg_prefs, prog).replace(
            '<h2 id="progress">全国の進み具合</h2>', '<summary id="progress"><h2>全国の進み具合</h2></summary>', 1) + "</details>")
    body.append('<details class="sec" id="s-notes"><summary><h2>直すこと・気をつけること'
                + f'<span class="cnt">直す {n_bad}・注意 {n_warn}</span></h2></summary>')
    if all_notes:
        order = {BAD: 0, WARN: 1, INFO: 2}
        body.append('<p class="howto">それぞれをクリックすると、どうすればよいかが出ます。</p><ul class="notes">' + "".join(
            (f'<li id="{key}">' if key else "<li>")
            + f'<details><summary><span class="tag {lv}">{"直す" if lv == BAD else "注意" if lv == WARN else "参考"}</span><b>{h(m.name)}</b>　{h(t)}</summary>'
            + f'<div class="how">{how}</div></details></li>'
            for lv, m, t, how, key in sorted(all_notes, key=lambda x: (order[x[0]], x[1].code))) + "</ul>")
    else:
        body.append('<p class="howto">ありません。</p>')
    body.append("</details>")
    body.append(f"""<details class="sec" id="s-howto"><summary><h2>見かた</h2></summary>
<p class="howto">緑＝問題なし、黄＝気をつけること、赤＝直すこと。
収集日は毎年4月に <code>download_sources.py</code> → <code>update_year.py</code> で更新します（くわしくは <code>gomiappV3.1/tools/README.md</code>）。
自治体ごとの注意は <code>gomiappV3.1/tools/munis/&lt;県&gt;/&lt;自治体&gt;/README.md</code> にあります。<br>
商用利用は <code>license.json</code> から出しています（可・出典表示で可＝緑、要確認・許可を問い合わせ中＝黄、要許可＝赤）。「オープンデータ：」は、そのデータをオープンデータから作っているもの（<code>opendata.py</code>・<code>calendar.py</code> から）。市のサイトの利用条件のまとめで、法律の判断ではありません。<br>
住所は、郵便番号一覧の町名（市の正式な町名。<code>元データ/全国/郵便番号/県別/</code>、<code>tools/build_zip.py</code> で作る）とくらべたもの。
「町 a/b」は、その市の正式な町 b のうち、アプリで収集日の地区が見つかる町が a（町名が同じか、「今いる場所から探す」の町→地区の対応にある）。
「参考」は数えていない知っておくこと（山の中の字など、直さなくてよいことが多い）。</p></details>
</main>""")
    page = f'<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>状況一覧</title><style>{CSS}</style></head><body>{"".join(body)}<script>{JS}</script></body></html>'
    out = M.SOURCES / "状況一覧.html"
    out.write_text(page, encoding="utf-8")
    print(f"\n自治体 {len(rows)}・直すこと {n_bad}・気をつけること {n_warn}")
    for lv, m, t, *_ in all_notes:
        print(f"  [{'直す' if lv == BAD else '注意' if lv == WARN else '参考'}] {m.name}：{t}")
    print("wrote", out)


if __name__ == "__main__":
    main()
