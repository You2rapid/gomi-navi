"""山口県 下関市（35201）：町丁 → 収集日の地区の候補。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁（towns：名前 name・代表点 x, y・形 rings）ごとに、アプリの地区との対応を返す
                           （c：地区の候補の番号の一覧、r：地域）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
地図（KML）は 元データ/35_山口県/35201_下関市/地図/r2ka35201.kml

対応のさせ方（どれも市の資料の町名・地区名で決める。近くの町から「たぶん」で決めない）:
  1. 旧市内（本庁・彦島・川中・勝山・長府）：地区の町名（calendar.js の地区の説明 d ＝「粗大ごみ等の戸別収集日一覧表」の町名）と、
     e-Stat の町名が同じもの。「丸山町1～5丁目」は 丸山町一丁目〜五丁目、「大和町1・2丁目」は 大和町一丁目・二丁目 にする。
     彦島・長府の一覧は頭の「彦島」「長府」を書いていない（海士郷町 → 彦島海士郷町、高場町 → 長府高場町）ので、e-Stat に頭のついた名前があればそれとくらべる
     （本庁の「中之町」と長府の「中之町」（長府中之町）を取りちがえないため）。
     一覧の「六連島」は e-Stat の「大字六連島」。「ヶ」と「ケ」、「冨」と「富」はそろえてくらべる（有冨・有富）。
     e-Stat の「大字楠乃一の宮東町」のような「大字＋字」は、一覧の「大字楠乃」で始まるので、その地区にする（宇部市と同じ）。
     「長崎町1丁目」のように、e-Stat に丁目のない町（長崎町）は、丁目を取った名前でもくらべる（ほかの地区の町と同じにならないときだけ）。
  2. 支所（安岡・吉見・内日・清末・王司・小月・王喜・吉田）：地区は「○○支所管内全域」。e-Stat の町名（「大字」を取ったもの）に
     支所の名前が入っているもの（安岡町・吉見本町・大字内日上…・清末本町・王司本町・小月本町・王喜本町・大字吉田…）だけをその地区にする。
     梶栗町・富任町・横野町・永田本町・木屋川・松屋本町など、名前から支所がわからない町は、決めない（市の資料に町の一覧がない）。
  3. 菊川町・豊田町：町全域が1つの地区。
  4. 豊浦町・豊北町：ガイドのページの表の地区名（室津上・下、宇賀、厚母郷・豊洋台・黒井・吉永・涌田後地、川棚、小串、阿川・粟野、滝部、田耕…、
     神田上、神田、矢玉、角島）と、e-Stat の大字の名前で決める。神田上・神田は、市の地区が（直子）（堀越）で2つに分かれているので、両方を候補にする。
     豊北町大字北宇賀は、ごみステーションの収集日カレンダーの地区にないので決めない。
"""
import re

KANJI = "〇一二三四五六七八九十"
SHISHO = ["安岡", "吉見", "内日", "清末", "王司", "小月", "王喜", "吉田"]
TOYO = {   # 豊浦町・豊北町の大字 → 地区名（ガイドのページの表の書き方）
    "豊浦町": {"室津": ["室津地区"], "宇賀": ["宇賀地区"], "厚母郷": ["黒井地区"], "豊洋台": ["黒井地区"], "黒井": ["黒井地区"],
            "吉永": ["黒井地区"], "涌田後地": ["黒井地区"], "川棚": ["川棚地区"], "小串": ["小串地区"]},
    "豊北町": {"阿川": ["阿川・粟野地区"], "粟野": ["阿川・粟野地区"], "滝部": ["滝部地区"], "田耕": ["田耕・上畑・下畑・寺畑地区"],
            "神田上": ["神田上（直子）地区", "神田上（直子を除く）地区"], "神田": ["神田（堀越）地区", "神田（堀越を除く）地区"],
            "矢玉": ["矢玉地区"], "角島": ["角島地区"]},
}


def kan(n):
    return KANJI[n] if n <= 10 else "十" + KANJI[n - 10]


def norm(s):
    return s.replace("ヶ", "ケ").replace("ヵ", "ケ").replace("冨", "富").strip()


def expand(t):
    """「丸山町1～5丁目」→ [丸山町一丁目, …, 丸山町五丁目]、「大和町1・2丁目」→ [大和町一丁目, 大和町二丁目]、ほかはそのまま"""
    m = re.fullmatch(r"(.+?)(\d+)～(\d+)丁目", t)
    if m:
        return [m.group(1) + kan(i) + "丁目" for i in range(int(m.group(2)), int(m.group(3)) + 1)], m.group(1)
    m = re.fullmatch(r"(.+?)([\d・]+)丁目", t)
    if m:
        return [m.group(1) + kan(int(i)) + "丁目" for i in m.group(2).split("・")], m.group(1)
    return [t], None


def with_head(n, region, estat):
    """彦島・長府の一覧の町名に頭をつける（e-Stat にその名前があるときだけ。前田一丁目・千鳥ケ丘町などは頭がない）"""
    n = norm(n)
    if region in ("彦島", "長府") and norm(region + n) in estat:
        return norm(region + n)
    return n


def town_info(towns, cal):
    areas = cal["areas"]
    estat = {norm(t["name"]) for t in towns}
    idx = {a["n"]: i for i, a in enumerate(areas)}
    exact, base, oaza = {}, {}, {}
    for i, a in enumerate(areas):
        if a["r"] in SHISHO or a["r"] in ("菊川", "豊田", "豊浦", "豊北"):
            continue
        for t in (a.get("d") or "").split("、"):
            names, b = expand(t.strip())
            for n in names + ([b] if b else []):
                k = with_head(n, a["r"], estat)
                for kk in (k, "大字" + k):
                    (exact if n != b else base).setdefault(kk, set()).add(i)
            if t.startswith("大字"):
                oaza.setdefault(norm(t), set()).add(i)
    out = []
    for t in towns:
        name = norm(t["name"])
        c = set()
        for pre, table in TOYO.items():
            if name.startswith(pre):
                rest = name[len(pre):].replace("大字", "", 1)
                key = max((k for k in table if rest.startswith(k)), key=len, default=None)
                c = {idx[n] for n in table[key]} if key else set()
                break
        else:
            if name.startswith("菊川町"):
                c = {idx["菊川町"]}
            elif name.startswith("豊田町"):
                c = {idx["豊田町"]}
            elif name in exact:
                c = exact[name]
            elif name in base and len(base[name]) == 1:
                c = base[name]
            else:
                hit = [k for k in oaza if name.startswith(k)]
                if hit:
                    c = oaza[max(hit, key=len)]
                else:
                    plain = name.replace("大字", "", 1)
                    sh = [s for s in SHISHO if s in plain]
                    if len(sh) == 1:
                        c = {idx[sh[0]]}
        c = sorted(c)
        out.append({"r": areas[c[0]]["r"] if c else "", "c": c})
    return out


def extra(cal):
    return {}
