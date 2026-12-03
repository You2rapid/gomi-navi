"""山口県 萩市（35204）：地域ごとの「ごみ収集カレンダー」（令和8年度、PDF 8件）と「年末年始のごみ収集」のページ、見島地区の「ごみ収集早見表」から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「ごみ早見表・収集カレンダー（令和８年度）」 https://www.city.hagi.lg.jp/soshiki/32/h69429.html
  に、地域ごとのカレンダー PDF（萩・川上・旭・むつみ・福栄・田万川・須佐・大島）と、地域ごとの早見表 PDF（見島地区をふくむ）がある。
  年末年始の変更は「年末年始のごみ収集（令和８年度）」 https://www.city.hagi.lg.jp/soshiki/32/h73858.html （12月に出る）。

PDF の形は地域ごとにちがう（どれも文字が取り出せない）:
  萩地域     … 2ページの「表」の画像（地区ごとに、燃やせるごみの曜日・資源ごみ①②・プラ・燃やせないごみの「第○曜日」と、大型ごみの4つの日）。
               画像なので、表を書き写して下の HAGI・HAGI_SPECIAL に持たせる（毎年、新しい表と見くらべて直す）。
               「祝日も収集します」。年末年始は「年末年始のごみ収集」のページ（下の YEAR_END_HAGI）。
  川上・旭・むつみ・福栄 … 12か月のカレンダー（図形）。日付のマスに色の札がある。札の四角の色と位置から日付を読む（COLOR）。
               月の並びは、川上・旭は横（4・5・6・7月が1段目）、むつみ・福栄は縦（4・5・6月が1列目）。
               大型ごみは、川上・旭は右上の表の日付（BIG）、むつみ・福栄はカレンダーの札（むつみは高俣・吉部で日がちがう：MUTSUMI_BIG）。
  田万川・須佐 … 地区（A〜D）ごとに、月ごとの日付の表（図形）。書き写して TAMAGAWA・SUSA に持たせる。燃やせるごみは曜日（年末年始の休みは表の文）。
  大島        … 月ごとの日付の表（図形）。書き写して OSHIMA に持たせる。燃やせるごみは曜日（祝日・休日、8月15日、12月31日〜1月3日は休み）。
  見島        … 早見表（文字あり）の「第○曜日」から作る（MISHIMA。燃やせるごみは祝日は休み、ほかは祝日も収集）。
書き写した表は、そのたびに「第○曜日」（市の表に書いてあるもの）から作った日とくらべ、ちがえば止める。

フォルダ（元データ/35_山口県/35204_萩市/<年度>年度/）に置くもの:
  カレンダーのページ.html・カレンダー_<地域>.pdf（8件）・年末年始.html
  見島は 元データ/35_山口県/35204_萩市/分別の冊子/早見表_見島.pdf
"""
import calendar as _cal
import collections
import datetime as dt
import html
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SITE = "https://www.city.hagi.lg.jp"
PAGE = SITE + "/soshiki/32/h69429.html"
NENMATSU = SITE + "/soshiki/32/h73858.html"
REGIONS = ["萩", "川上", "旭", "むつみ", "福栄", "田万川", "須佐", "大島"]
NEED = ["カレンダーのページ.html", "年末年始.html"] + [f"カレンダー_{r}.pdf" for r in REGIONS]
WD = "月火水木金土日"          # Python の weekday() の順
ORDER = ["可燃", "資源", "資源1", "資源2", "缶びん", "缶びん陶", "缶びんペット", "ペット紙", "古紙", "古紙有害",
         "資源有害", "プラ", "不燃", "不燃有害", "不燃有害陶", "不燃陶", "大型"]
NAME = {"可燃": "燃やせるごみ", "資源": "資源ごみ", "資源1": "資源ごみ①", "資源2": "資源ごみ②",
        "缶びん": "缶・びん", "缶びん陶": "缶・びん・陶器・ガラス", "缶びんペット": "缶・びん・ペットボトル・白色トレイ",
        "ペット紙": "ペットボトル・白色トレイ・紙製容器包装", "古紙": "古紙・古布・ダンボール",
        "古紙有害": "古紙・古布・ダンボール・紙製容器包装・有害ごみ", "資源有害": "資源ごみ・有害ごみ",
        "プラ": "プラスチック製容器包装", "不燃": "燃やせないごみ", "不燃有害": "燃やせないごみ・有害ごみ",
        "不燃有害陶": "燃やせないごみ・有害ごみ・陶器・ガラス", "不燃陶": "燃やせないごみ・陶器・ガラス類", "大型": "大型ごみ"}

# ---------------- 萩地域（表の画像を書き写したもの。令和8年度） ----------------
# (地区名, 地区（表の左のくくり）, 燃やせるごみ, 資源ごみ①②, プラスチック製容器包装, 燃やせないごみ, 大型ごみの日)
# 「3火」＝第3火曜日、「2・4火」＝第2・4火曜日。大型ごみは「月/日」
B = lambda s: s.split()  # noqa: E731
HAGI = [
    ("川島", "川内", "月・木", "3火", "2・4火", "1火", B("4/13 7/13 10/12 1/11")),
    ("土原1区（月・木）", "川内", "月・木", "4火", "1・3火", "2火", B("4/14 7/14 10/13 1/12")),
    ("土原1区（火・金）", "川内", "火・金", "4火", "1・3火", "2火", B("4/14 7/14 10/13 1/12")),
    ("土原3区", "川内", "火・金", "4火", "1・3火", "2火", B("4/14 7/14 10/13 1/12")),
    ("橋本町", "川内", "月・木", "3火", "2・4火", "1火", B("4/8 7/8 10/14 1/13")),
    ("御許町", "川内", "月・木", "3火", "2・4火", "1火", B("4/8 7/8 10/14 1/13")),
    ("唐樋町", "川内", "月・木", "3火", "2・4火", "1火", B("4/8 7/8 10/14 1/13")),
    ("江向", "川内", "月・木", "3水", "2・4水", "1水", B("4/9 7/9 10/8 1/14")),
    ("平安古", "川内", "月・木", "2木", "1・3木", "4木", B("4/20 7/20 10/19 1/18")),
    ("堀内", "川内", "火・金", "3木", "2・4木", "1木", B("4/21 7/21 10/20 1/19")),
    ("城東", "川内", "火・金", "2月", "1・3月", "4月", B("4/15 7/15 10/21 1/20")),
    ("樽屋町", "川内", "火・金", "2月", "1・3月", "4月", B("4/16 7/16 10/15 1/21")),
    ("今魚店町", "川内", "火・金", "2月", "1・3月", "4月", B("4/16 7/16 10/15 1/21")),
    ("北古萩", "川内", "火・金", "1木", "2・4木", "3木", B("4/17 7/17 10/16 1/15")),
    ("細工町", "川内", "火・金", "2月", "1・3月", "4月", B("4/27 7/27 10/26 1/25")),
    ("塩屋町", "川内", "火・金", "2月", "1・3月", "4月", B("4/27 7/27 10/26 1/25")),
    ("恵美須町", "川内", "火・金", "1木", "2・4木", "3木", B("4/27 7/27 10/26 1/25")),
    ("瓦町", "川内", "火・金", "1木", "2・4木", "3木", B("4/27 7/27 10/26 1/25")),
    ("米屋町", "川内", "火・金", "1木", "2・4木", "3木", B("4/27 7/27 10/26 1/25")),
    ("東田町", "川内", "火・金", "1月", "2・4月", "3月", B("4/28 7/28 10/27 1/26")),
    ("西田町", "川内", "火・金", "1月", "2・4月", "3月", B("4/28 7/28 10/27 1/26")),
    ("津守町", "川内", "火・金", "1金", "2・4金", "3金", B("4/28 7/28 10/27 1/26")),
    ("上五間町", "川内", "火・金", "1金", "2・4金", "3金", B("4/22 7/22 10/28 1/27")),
    ("下五間町", "川内", "火・金", "1月", "2・4月", "3月", B("4/22 7/22 10/28 1/27")),
    ("吉田町", "川内", "火・金", "1月", "2・4月", "3月", B("4/22 7/22 10/28 1/27")),
    ("古萩町", "川内", "火・金", "1月", "2・4月", "3月", B("4/23 7/23 10/22 1/28")),
    ("今古萩町", "川内", "火・金", "1金", "2・4金", "3金", B("4/23 7/23 10/22 1/28")),
    ("熊谷町", "川内", "火・金", "1金", "2・4金", "3金", B("4/23 7/23 10/22 1/28")),
    ("浜崎新町", "川内", "火・金", "2金", "1・3金", "4金", B("4/24 7/24 10/23 1/22")),
    ("浜崎", "川内", "火・金", "2金", "1・3金", "4金", B("5/11 8/10 11/9 2/8")),
    ("東浜崎", "川内", "火・金", "2金", "1・3金", "4金", B("5/12 8/11 11/10 2/9")),
    ("目代", "椿東", "火・金", "2火", "1・3火", "4火", B("5/18 8/17 11/16 2/15")),
    ("中津江", "椿東", "火・金", "2火", "1・3火", "4火", B("5/19 8/18 11/17 2/16")),
    ("上野", "椿東", "火・金", "2火", "1・3火", "4火", B("5/20 8/19 11/18 2/17")),
    ("椎原", "椿東", "月・木", "4水", "1・3水", "2水", B("5/20 8/19 11/18 2/17")),
    ("中ノ倉", "椿東", "月・木", "4水", "1・3水", "2水", B("5/21 8/20 11/19 2/18")),
    ("松本市", "椿東", "月・木", "4水", "1・3水", "2水", B("5/25 8/24 11/23 2/22")),
    ("長山", "椿東", "火・金", "4木", "1・3木", "2木", B("5/15 8/21 11/20 2/19")),
    ("船津", "椿東", "火・金", "4水", "1・3水", "2水", B("5/26 8/25 11/24 2/23")),
    ("無田ヶ原", "椿東", "火・金", "1火", "2・4火", "3火", B("5/27 8/26 11/25 2/24")),
    ("無田ヶ原口", "椿東", "火・金", "1火", "2・4火", "3火", B("5/28 8/27 11/26 2/25")),
    ("新川", "椿東", "火・金", "4木", "1・3木", "2木", B("5/22 8/28 11/27 2/26")),
    ("香川津", "椿東", "火・金", "4木", "1・3木", "2木", B("6/1 9/7 12/7 3/1")),
    ("鶴江", "椿東", "火・金", "4木", "1・3木", "2木", B("6/1 9/7 12/7 3/1")),
    ("前小畑", "椿東", "火・金", "3月", "2・4月", "1月", B("6/2 9/1 12/1 3/2")),
    ("中小畑", "椿東", "火・金", "3月", "2・4月", "1月", B("6/3 9/2 12/2 3/3")),
    ("後小畑", "椿東", "火・金", "3月", "2・4月", "1月", B("6/8 9/14 12/14 3/8")),
    ("越ヶ浜", "椿東", "火・金", "4月", "1・3月", "2月", B("6/4 9/3 12/3 3/4")),
    ("霧口", "椿", "月・木", "1水", "2・4水", "3水", B("6/9 9/8 12/8 3/9")),
    ("沖原", "椿", "月・木", "1水", "2・4水", "3水", B("6/9 9/8 12/8 3/9")),
    ("大屋", "椿", "月・木", "1水", "2・4水", "3水", B("6/10 9/9 12/9 3/10")),
    ("笠屋", "椿", "月・木", "1水", "2・4水", "3水", B("6/10 9/9 12/9 3/10")),
    ("河内", "椿", "月・木", "1水", "2・4水", "3水", B("6/10 9/9 12/9 3/10")),
    ("椿", "椿", "月・木", "1水", "2・4水", "3水", B("6/11 9/10 12/10 3/11")),
    ("濁淵", "椿", "月・木", "1水", "2・4水", "3水", B("6/11 9/10 12/10 3/11")),
    ("金谷", "椿", "月・木", "1金", "2・4金", "3金", B("6/12 9/11 12/11 3/12")),
    ("雑式町", "椿", "月・木", "1水", "2・4水", "3水", B("6/15 9/21 12/21 3/15")),
    ("青海", "椿", "月・木", "1水", "2・4水", "3水", B("6/16 9/15 12/15 3/16")),
    ("木間", "山田", "月・木", "3木", "2・4木", "1木", B("6/17 9/16 12/16 3/17")),
    ("山田", "山田", "月・木", "3金", "2・4金", "1金", B("6/18 9/17 12/17 3/18")),
    ("玉江", "山田", "月・木", "1木", "2・4木", "3木", B("6/19 9/18 12/18 3/19")),
    ("玉江浦", "山田", "月・木", "4金", "1・3金", "2金", B("6/22 9/28 12/28 3/22")),
    ("倉江", "山田", "月・木", "4金", "1・3金", "2金", B("6/22 9/28 12/28 3/22")),
    ("小原", "山田", "月・木", "4金", "1・3金", "2金", B("6/23 9/22 12/22 3/23")),
    ("三見", "三見", "月・木", "2水", "1・3水", "4水", B("6/24 9/23 12/23 3/24")),
    ("明石・飯井", "三見", "月・木", "2水", "1・3水", "4水", B("6/25 9/24 12/24 3/25")),
    ("大井", "大井", "月・木", "3金", "2・4金", "1金", B("5/13 8/12 11/11 2/10")),
]
# 2ページ目の下「資源ごみ収集日が異なる地区」：資源ごみ①の日と、燃やせないごみ・資源ごみ②の日が別
# (地区名, 燃やせるごみ, 資源ごみ①, プラスチック製容器包装, 燃やせないごみ・資源ごみ②, 大型ごみの日)
HAGI_SPECIAL = [
    ("土原2区", "火・金", "4火", "1・3火", "2火", B("4/14 7/14 10/13 1/12")),
    ("河添", "月・木", "1月", "2・4月", "3月", B("4/10 7/10 10/9 1/8")),
    ("椿町", "月・木", "1金", "2・4金", "3金", B("6/12 9/11 12/11 3/12")),
]
# 土原1区：表に「場所によって収集日が異なる（2区は裏面）」とあり、燃やせるごみが「月・木」「火・金」の2つ。
# どの場所がどちらかは書いていないので、曜日で2つに分ける（2026-12-03 持ち主の決定）
TSUCHIHARA_NOTE = "土原1区は、場所によって燃やせるごみの曜日がちがいます（月・木か火・金）。どちらか分からないときは、近所のごみステーションの表示か、市の環境衛生課（0838-25-3146）へ"

# 年末年始（「年末年始のごみ収集」のページ）：燃やせるごみの休み、1月1日の収集を12月29日に
YEAR_END_HAGI = {
    2026: {"kanen_off": ("2026-12-30", "2027-01-03"), "move": {"2027-01-01": "2026-12-29"},
           # ページの表の「対象地区」（読めたかを確かめる）
           "moved_areas": {"資源": ["津守町", "上五間町", "今古萩町", "熊谷町", "金谷", "椿町"],
                           "プラ": ["浜崎新町", "浜崎", "東浜崎", "玉江浦", "倉江", "小原"],
                           "不燃": ["山田", "大井"]}},
}

# ---------------- 川上・旭・むつみ・福栄（図形のカレンダー） ----------------
LAYOUT = {"川上": "row", "旭": "row", "むつみ": "col", "福栄": "col"}
# 札の四角の色（RGB を小数2けた）→ (地区, 区分)。凡例の表と見くらべて決めた
COLOR = {
    "川上": {(0.67, 0.88, 0.98): ("AB", ["可燃"]), (0.14, 0.12, 0.13): ("AB", ["プラ"]),
             (1.0, 0.95, 0.0): ("A", ["資源1"]), (0.99, 0.72, 0.07): ("B", ["資源1"]),
             (0.98, 0.66, 0.5): ("A", ["資源2", "不燃"]), (0.95, 0.53, 0.72): ("B", ["資源2", "不燃"])},
    "旭": {(0.0, 0.68, 0.94): ("明木", ["可燃"]), (0.67, 0.88, 0.98): ("佐々並", ["可燃"]),
           (1.0, 0.95, 0.0): ("明木", ["資源"]), (1.0, 0.97, 0.68): ("佐々並", ["資源"]),
           (0.14, 0.12, 0.13): ("明木", ["プラ"]), (0.74, 0.74, 0.75): ("佐々並", ["プラ"]),
           (0.93, 0.11, 0.14): ("明木", ["不燃"]), (0.95, 0.53, 0.72): ("佐々並", ["不燃"])},
    "むつみ": {(0.0, 0.68, 0.94): ("*", ["可燃"]), (0.14, 0.12, 0.13): ("*", ["プラ"]),
             (0.0, 0.65, 0.32): ("*", ["ペット紙"]), (1.0, 0.95, 0.0): ("*", ["缶びん陶"]),
             (0.99, 0.72, 0.07): ("*", ["古紙"]), (0.93, 0.11, 0.15): ("*", ["不燃有害"]),
             (0.59, 0.18, 0.2): ("*", ["大型"])},
    "福栄": {(0.0, 0.68, 0.94): ("*", ["可燃"]), (0.14, 0.12, 0.13): ("*", ["プラ"]),
           (1.0, 0.95, 0.0): ("*", ["缶びん"]), (0.0, 0.65, 0.32): ("*", ["ペット紙"]),
           (0.99, 0.72, 0.07): ("*", ["古紙"]), (0.93, 0.11, 0.15): ("*", ["不燃有害陶"]),
           (0.59, 0.18, 0.2): ("*", ["大型"])},
}
# 凡例の「第○曜日」（読んだ札とくらべる）。可燃は曜日
LEGEND = {
    ("川上", "A"): {"可燃": "火・金", "資源1": "1木", "プラ": "1・3水", "資源2": "3木", "不燃": "3木"},
    ("川上", "B"): {"可燃": "火・金", "資源1": "2木", "プラ": "1・3水", "資源2": "4木", "不燃": "4木"},
    ("旭", "明木"): {"可燃": "月・木", "資源": "2金", "プラ": "1・3水", "不燃": "4金"},
    ("旭", "佐々並"): {"可燃": "火・金", "資源": "1木", "プラ": "2・4水", "不燃": "3木"},
    ("むつみ", "*"): {"可燃": "火・金", "ペット紙": "2月", "缶びん陶": "3月", "古紙": "4月", "プラ": "1・3水", "不燃有害": "4水"},
    ("福栄", "*"): {"可燃": "火・金", "缶びん": "2月", "ペット紙": "3月", "古紙": "4月", "プラ": "1・3水", "不燃有害陶": "4水"},
}
# 大型ごみ：川上・旭は右上の表の日付
BIG = {("川上", "A"): B("5/5 8/4 11/3 1/5"), ("川上", "B"): B("5/5 8/4 11/3 1/5"),
       ("旭", "明木"): B("5/7 8/6 11/5 1/7"), ("旭", "佐々並"): B("5/6 8/5 11/4 1/6")}
# むつみの大型ごみの札（「大型ごみ（高俣）」「大型ごみ（吉部）」）。札の文字は図形なので、画像を見て書き写した日付で分ける
MUTSUMI_BIG = {"高俣": B("4/8 7/8 10/14 1/13"), "吉部": B("5/13 8/12 11/11 2/10")}

# ---------------- 田万川・須佐（地区ごとの月の表。書き写したもの） ----------------
# 月の並び：4〜3月。プラは「1・15」のように2つ、ほかは1つ（空は ""）
MONTHS = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]
T = lambda s: s.split()  # noqa: E731
TAMAGAWA = {
    "A": {"可燃": "月・木", "プラ": T("1・15 6・20 3・17 1・15 5・19 2・16 7・21 4・18 2・16 6・20 3・17 3・17"),
          "不燃陶": T("8 13 10 8 12 9 14 11 9 13 10 10"), "古紙有害": T("7 5 2 7 4 1 6 3 1 5 2 2"),
          "缶びんペット": T("28 26 23 28 25 29 27 24 22 26 23 23"), "大型": T("- 8 - - 21 - - 13 - - 12 -")},
    "B": {"可燃": "火・金", "プラ": T("8・22 13・27 10・24 8・22 12・26 9・23 14・28 11・25 9・23 13・27 10・24 10・24"),
          "不燃陶": T("1 6 3 1 5 2 7 4 2 6 3 3"), "古紙有害": T("9 14 11 9 13 10 8 12 10 14 11 11"),
          "缶びんペット": T("16 21 18 16 20 17 15 19 17 21 18 18"), "大型": T("- - 12 - - 11 - - 11 - - 12")},
    "C": {"可燃": "月・木", "プラ": T("1・15 6・20 3・17 1・15 5・19 2・16 7・21 4・18 2・16 6・20 3・17 3・17"),
          "不燃陶": T("22 27 24 22 26 23 28 25 23 27 24 24"), "古紙有害": T("14 12 9 14 11 8 13 10 8 12 9 9"),
          "缶びんペット": T("21 19 16 21 18 15 20 17 15 19 16 16"), "大型": T("10 - - 10 - - 9 - - 15 - -")},
    "D": {"可燃": "月・木", "プラ": T("8・22 13・27 10・24 8・22 12・26 9・23 14・28 11・25 9・23 13・27 10・24 10・24"),
          "不燃陶": T("15 20 17 15 19 16 21 18 16 20 17 17"), "古紙有害": T("2 7 4 2 6 3 1 5 3 7 4 4"),
          "缶びんペット": T("23 28 25 23 27 24 22 26 24 28 25 25"), "大型": T("10 - - 10 - - 9 - - 15 - -")},
}
TAMAGAWA_AREAS = {"A": "瀬尻、稗田、市味、湊、須佐地、江崎平原、上本郷、下本郷、下郷、わらび台、要一",
                  "B": "大沢、要二、上本町、本町、土居、弁天、上中町、下中町、戎一、戎二、江津、尾浦",
                  "C": "上組、丸山、中組、大久保、八幡、松崎、小川5区、8区、9区、10区、11区、12区、13区、14区、15区、25区",
                  "D": "小川1区、2区、3区、4区、6区、7区、16区、17区、18区、20区、21区、22区、23区、24区"}
TAMAGAWA_OFF = ("12-30", "01-03")    # 燃やせるごみ「但し、12月30日〜1月3日までの間は、休みます」
SUSA = {
    "A": {"可燃": "火・金", "プラ": T("1・15 6・20 3・17 1・15 5・19 2・16 7・21 4・18 2・16 6・20 3・17 3・17"),
          "不燃陶": T("6 4 1 6 3 7 5 2 7 4 1 1"), "缶びんペット": T("2 7 4 2 6 3 1 5 3 7 4 4"),
          "古紙有害": T("16 21 18 16 20 17 15 19 17 21 18 18"), "大型": T("3 - - 3 - - 2 - - 8 - -")},
    "B": {"可燃": "火・金", "プラ": T("1・15 6・20 3・17 1・15 5・19 2・16 7・21 4・18 2・16 6・20 3・17 3・17"),
          "不燃陶": T("6 4 1 6 3 7 5 2 7 4 1 1"), "缶びんペット": T("9 14 11 9 13 10 8 12 10 14 11 11"),
          "古紙有害": T("23 28 25 23 27 24 22 26 24 28 25 25"), "大型": T("- - 5 - - 4 - - 4 - - 5")},
    "C": {"可燃": "月・木", "プラ": T("8・22 13・27 10・24 8・22 12・26 9・23 14・28 11・25 9・23 13・27 10・24 10・24"),
          "不燃陶": T("24 22 26 24 28 25 23 27 25 22 26 26"), "缶びんペット": T("7 5 2 7 4 1 6 3 1 5 2 2"),
          "古紙有害": T("21 19 16 21 18 15 20 17 15 19 16 16"), "大型": T("- 1 - - 7 - - 6 - - 5 -")},
    "D": {"可燃": "月・木", "プラ": T("8・22 13・27 10・24 8・22 12・26 9・23 14・28 11・25 9・23 13・27 10・24 10・24"),
          "不燃陶": T("24 22 26 24 28 25 23 27 25 22 26 26"), "缶びんペット": T("14 12 9 14 11 8 13 10 8 12 9 9"),
          "古紙有害": T("28 26 23 28 25 22 27 24 22 26 23 23"), "大型": T("- - 5 - - 4 - - 4 - - 5")},
}
# 須佐の表の「曜日」の列（書き写した日がこのとおりかを確かめる。大型ごみ「第1金曜」は1月だけ1月1日を休んで8日）
SUSA_RULE = {"A": {"プラ": "1・3水", "不燃陶": "1月", "缶びんペット": "1木", "古紙有害": "3木"},
             "B": {"プラ": "1・3水", "不燃陶": "1月", "缶びんペット": "2木", "古紙有害": "4木"},
             "C": {"プラ": "2・4水", "不燃陶": "4金", "缶びんペット": "1火", "古紙有害": "3火"},
             "D": {"プラ": "2・4水", "不燃陶": "4金", "缶びんペット": "2火", "古紙有害": "4火"}}
SUSA_AREAS = {"A": "松原、本町上、本町中、本町下、河原丁、山根丁東、山根丁西、横屋丁、中津、青葉台",
              "B": "二軒屋、まてかた、金井、押谷、中畑、上三原、堀田、帆柱、下三原上、下三原下、北谷、野頭、前地、高山、沖浦",
              "C": "浦西（二軒屋を除く）、浦中、浦東、入江、水海",
              "D": "弥富1区、2区、3区、4区、5区、6区、7区、8区、9区、10区、11区、12区、13区"}
# 燃やせるごみの休み：A・B「1月1日は、収集をお休みします」、C・D「12月31日は、収集をお休みします」
SUSA_OFF = {"A": ["01-01"], "B": ["01-01"], "C": ["12-31"], "D": ["12-31"]}

# ---------------- 大島（月ごとの表。書き写したもの） ----------------
# 燃やせないごみ・資源ごみは第2・4水曜日、プラは第1・3水曜日（「—」は休みの日）
OSHIMA = {"不燃": T("8・22 13・27 10・24 8・22 12・26 9 14・28 11・25 9・23 13・27 10・24 10・24"),
          "プラ": T("1・15 20 3・17 1・15 5・19 2・16 7・21 4・18 2・16 6・20 3・17 3・17")}
OSHIMA_RULE = {"不燃": "2・4水", "プラ": "1・3水"}
OSHIMA_AREAS = {"赤穂瀬先・前": "月・木", "本村側": "火・金"}
OSHIMA_OFF = ["08-15"]             # 「ごみ収集が休みの日」：土日・祝日・休日、8月15日、12月31日〜1月3日、第5水曜日
OSHIMA_YEAR_END = ("12-31", "01-03")

# ---------------- 見島（早見表の文字） ----------------
MISHIMA = {"可燃": "月・木", "プラ": "1水", "資源有害": "2・4水", "不燃": "3水"}
MISHIMA_BIG_MONTHS = [4, 6, 8, 9, 10, 11, 12, 2, 3]   # 大型ごみ・リサイクル家電：この月の第1木曜日（予約）


def nf(t):
    return unicodedata.normalize("NFKC", t)


def ymd(year, md):
    m, d = map(int, md.split("/"))
    return dt.date(year if m >= 4 else year + 1, m, d)


def fiscal_days(year):
    d = dt.date(year, 4, 1)
    while d <= dt.date(year + 1, 3, 31):
        yield d
        d += dt.timedelta(days=1)


def hit(spec, d):
    """spec「火・金」（毎週）か「2・4水」（第2・4水曜日）に、日 d が当たるか"""
    m = re.fullmatch(r"([\d・]+)(.)", spec)
    if m:
        return WD[d.weekday()] == m[2] and (d.day - 1) // 7 + 1 in map(int, m[1].split("・"))
    return WD[d.weekday()] in spec.split("・")


def say(spec):
    return f"毎月第{spec[:-1]}{spec[-1]}曜日" if spec[0].isdigit() else f"毎週{spec}曜日"


def holidays(year):
    csv = M.holiday_csv(year)
    if not csv.exists():
        raise SystemExit(f"祝日の CSV がありません：{csv}")
    out = set()
    for line in csv.read_text(encoding="cp932", errors="replace").splitlines()[1:]:
        try:
            d = dt.datetime.strptime(line.split(",")[0], "%Y/%m/%d").date()
        except ValueError:
            continue
        if dt.date(year, 4, 1) <= d <= dt.date(year + 1, 3, 31):
            out.add(d)
    return out


def md_of(year, s):
    m, d = map(int, s.split("-"))
    return dt.date(year if m >= 4 else year + 1, m, d)


class Sched:
    def __init__(self):
        self.days = collections.defaultdict(set)
        self.rules = {}
        self.moved = collections.defaultdict(set)

    def add(self, d, c):
        self.days[d].add(c)

    def out(self, cut=None):
        o = {"rules": {c: self.rules[c] for c in ORDER if c in self.rules},
             "days": {d.isoformat(): sorted(cs, key=ORDER.index) for d, cs in sorted(self.days.items()) if cs},
             "moved": {d.isoformat(): sorted(cs, key=ORDER.index) for d, cs in sorted(self.moved.items())}}
        if cut:
            o["cut"] = cut
        missing = {c for cs in o["days"].values() for c in cs} - set(o["rules"])
        if missing:
            raise SystemExit(f"きまり（rules）のない区分があります：{missing}")
        return o


# ---------------- 萩地域 ----------------
def year_end(year):
    if year not in YEAR_END_HAGI:
        raise SystemExit(f"{year}年度の年末年始（萩地域）が YEAR_END_HAGI にありません。市の「年末年始のごみ収集」のページを見て足す")
    return YEAR_END_HAGI[year]


def check_nenmatsu_page(folder, ye):
    """年末年始.html に、燃やせるごみの休みと1月1日→12月29日の変更が書いてあるか"""
    p = folder / "年末年始.html"
    if not p.exists():
        raise SystemExit(f"年末年始のページがありません：{p}（{NENMATSU}）")
    t = nf(re.sub(r"<[^>]+>", "", html.unescape(p.read_text(encoding="utf-8"))))
    t = re.sub(r"\s+", "", t)
    for s in ("12月28日(月)まで収集", "1月4日(月)から収集", "12月29日(火)まで収集", "1月5日(火)から収集", "1月1日(第1金曜日)→12月29日(火)"):
        if s not in t:
            raise SystemExit(f"年末年始.html に「{s}」が見つかりません（ページが変わった？ YEAR_END_HAGI を直す）")


def hagi_sched(year, burn, cats, big, ye):
    """cats: [(区分の一覧, 第○曜日)]"""
    s = Sched()
    off0, off1 = ye["kanen_off"]
    for d in fiscal_days(year):
        if hit(burn, d) and not (off0 <= d.isoformat() <= off1):
            s.add(d, "可燃")
        for cs, spec in cats:
            if hit(spec, d):
                to = ye["move"].get(d.isoformat())
                for c in cs:
                    if to:
                        t = dt.date.fromisoformat(to)
                        s.add(t, c)
                        s.moved[t].add(c)
                    else:
                        s.add(d, c)
    for b in big:
        d = ymd(year, b)
        if d.weekday() > 4:
            raise SystemExit(f"大型ごみの日 {d} が土日です（書き写しのまちがい？）")
        s.add(d, "大型")
    s.rules["可燃"] = f"毎週{burn}曜日（祝日も収集）"
    for cs, spec in cats:
        for c in cs:
            s.rules[c] = say(spec)
    s.rules["大型"] = "年4回（" + "・".join(f"{int(b.split('/')[0])}月{int(b.split('/')[1])}日" for b in big) + "。前日までに予約）"
    return s


def make_hagi(year, folder, add):
    ye = year_end(year)
    check_nenmatsu_page(folder, ye)
    names = [r[0] for r in HAGI] + [r[0] for r in HAGI_SPECIAL]
    if len(set(names)) != len(names):
        raise SystemExit("萩地域の表に同じ名前の地区があります")
    moved_by = collections.defaultdict(list)
    rows = [(n, sub, burn, [(["資源"], res), (["プラ"], pla), (["不燃"], fun)], big) for n, sub, burn, res, pla, fun, big in HAGI]
    rows += [(n, "", burn, [(["資源1"], r1), (["プラ"], pla), (["不燃", "資源2"], r2)], big) for n, burn, r1, pla, r2, big in HAGI_SPECIAL]
    for n, sub, burn, cats, big in rows:
        s = hagi_sched(year, burn, cats, big, ye)
        for d, cs in s.moved.items():
            for c in cs:
                moved_by["資源" if c.startswith("資源") else c].append(n)
        d = (f"{sub}地区。" if sub else "資源ごみ①と、燃やせないごみ・資源ごみ②の日が別の地区。") + (TSUCHIHARA_NOTE if n.startswith("土原1区") else "")
        add("萩地域", n, s.out(), d.rstrip("。") if not n.startswith("土原1区") else d)
    want = {c: sorted(v) for c, v in ye["moved_areas"].items()}
    got = {c: sorted(set(v)) for c, v in moved_by.items()}
    if want != got:
        raise SystemExit(f"1月1日→12月29日に変わる地区が、年末年始のページとちがいます：ページ {want} / 表から {got}")
    print(f"  萩地域：{len(rows)}地区。1月1日→12月29日：{got}")


# ---------------- 図形のカレンダー（川上・旭・むつみ・福栄） ----------------
def read_drawn(path, region, year):
    """→ {地区: {日付: set(区分)}}"""
    page = pymupdf.open(path)[0]
    dr = page.get_drawings()
    heads = [x["rect"] for x in dr if x.get("fill") and x["rect"].width > 200 and 10 < x["rect"].height < 20
             and all(abs(a - b) < 0.03 for a, b in zip(x["fill"], (0.47, 0.80, 0.82)))]
    if len(heads) != 12:
        raise SystemExit(f"{path.name}：月の見出し（曜日の帯）が12個ありません（{len(heads)}）")
    heads.sort(key=lambda r: (round(r.y0 / 50), r.x0))
    order = [(i % 4) * 3 + i // 4 for i in range(12)] if LAYOUT[region] == "col" else list(range(12))
    blocks = {MONTHS[order[i]]: h for i, h in enumerate(heads)}
    labels = []        # (日付, 四角, 色) を描く順に
    for x in dr:
        r, fl = x["rect"], x.get("fill")
        if not fl or not (40 < r.width < 56 and 7 < r.height < 20):
            continue
        k = tuple(round(v, 2) for v in fl)
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        hit_ = [(m, h) for m, h in blocks.items() if h.x0 < cx < h.x1 and h.y1 < cy < h.y1 + 6 * 31.5]
        if not hit_:
            continue
        if k not in COLOR[region]:
            raise SystemExit(f"{path.name}：知らない色の札があります {k}（COLOR に足す）")
        m, h = hit_[0]
        cw = (h.width - 28) / 5             # 日曜・土曜の列はせまい（約14pt）
        col = int((cx - h.x0 - 14) // cw) + 1
        row = int((cy - h.y1) // 31.2)
        y = year if m >= 4 else year + 1
        off = (dt.date(y, m, 1).weekday() + 1) % 7
        day = row * 7 + col - off + 1
        if not (1 <= day <= _cal.monthrange(y, m)[1]) or not (1 <= col <= 5):
            raise SystemExit(f"{path.name}：{m}月の札の位置が日付になりません（行{row}・列{col}）")
        labels.append((dt.date(y, m, day), r, k))
    # 同じマスで札が重なっているときは、あとから描いたもの（上に見えるもの）だけ
    keep = []
    for i, (d, r, k) in enumerate(labels):
        later = [r2 for d2, r2, _ in labels[i + 1:] if d2 == d and (r & r2).get_area() > 0.5 * r.get_area()]
        if not later:
            keep.append((d, k))
    out = collections.defaultdict(lambda: collections.defaultdict(set))
    for d, k in keep:
        who, cs = COLOR[region][k]
        for w in ([who] if who in ("*", "明木", "佐々並") else list(who)):
            out[w][d].update(cs)
    return out


def check_legend(region, area, days, year, skip=()):
    """読んだ札が凡例の「第○曜日」と合うか（祝日も収集。12/31〜1/3 などの休みは skip）"""
    rule = LEGEND[(region, area)]
    for c, spec in rule.items():
        want = {d for d in fiscal_days(year) if hit(spec, d)} - set(skip)
        got = {d for d, cs in days.items() if c in cs}
        if want != got:
            raise SystemExit(f"{region}{area}：{NAME[c]}の札が凡例（{spec}）と合いません。多い {sorted(got - want)}・ない {sorted(want - got)}")


def make_drawn(year, folder, add):
    off = [d for d in fiscal_days(year) if f"{d.month:02d}-{d.day:02d}" in ("12-31", "01-01", "01-02", "01-03")]
    for region in ("川上", "旭", "むつみ", "福栄"):
        got = read_drawn(folder / f"カレンダー_{region}.pdf", region, year)
        for area, days in sorted(got.items()):
            big = [d for d, cs in days.items() if "大型" in cs]
            check_legend(region, area, days, year, skip=off)
            if region in ("川上", "旭"):
                if big:
                    raise SystemExit(f"{region}：カレンダーに大型ごみの札があります（表の日付と見くらべる）")
                for b in BIG[(region, area)]:
                    days[ymd(year, b)].add("大型")
            s = Sched()
            for d, cs in days.items():
                for c in cs:
                    s.add(d, c)
            for c, spec in LEGEND[(region, area)].items():
                s.rules[c] = say(spec) + ("（祝日も収集）" if c == "可燃" else "")
            if region == "むつみ":
                if sorted(big) != sorted(ymd(year, b) for v in MUTSUMI_BIG.values() for b in v):
                    raise SystemExit(f"むつみ：大型ごみの札の日 {sorted(big)} が MUTSUMI_BIG とちがいます")
                for sub, bs in MUTSUMI_BIG.items():
                    s2 = Sched()
                    for d, cs in days.items():
                        for c in cs - {"大型"}:
                            s2.add(d, c)
                    for b in bs:
                        s2.add(ymd(year, b), "大型")
                    s2.rules = dict(s.rules, 大型="年4回（" + "・".join(b.replace("/", "月") + "日" for b in bs) + "。予約）")
                    add("むつみ地域", sub, s2.out(), f"大型ごみの「（{sub}）」の日")
                continue
            if region == "福栄":
                if len(big) != 4:
                    raise SystemExit(f"福栄：大型ごみの札が4つではありません（{len(big)}）")
                s.rules["大型"] = "年4回（" + "・".join(f"{d.month}月{d.day}日" for d in sorted(big)) + "。予約）"
                add("福栄地域", "福栄", s.out(), "")
                continue
            bs = BIG[(region, area)]
            s.rules["大型"] = "年4回（" + "・".join(b.replace("/", "月") + "日" for b in bs) + "。予約）"
            if region == "川上":
                d = {"A": "長谷、三徳、共栄、遠谷、笹尾、杣木谷、江舟、野戸呂（江舟・野戸呂は朝8時00分まで）",
                     "B": "佐古、川上山田、立野、白上、椿瀬、川上横坂、堂河内"}[area]
                add("川上地域", f"{area}地区", s.out(), d)
            else:
                add("旭地域", area + ("（釿切を含む）" if area == "佐々並" else ""), s.out(), "")
        print(f"  {region}：{ {a: len(v) for a, v in got.items()} }日")


# ---------------- 田万川・須佐・大島・見島（表・文字） ----------------
def table_days(year, tbl, c):
    out = []
    for m, v in zip(MONTHS, tbl[c]):
        if v in ("-", "—"):
            continue
        y = year if m >= 4 else year + 1
        out += [dt.date(y, m, int(x)) for x in v.split("・")]
    return out


def make_tables(year, add):
    hol = holidays(year)
    for region, data, areas in (("田万川", TAMAGAWA, TAMAGAWA_AREAS), ("須佐", SUSA, SUSA_AREAS)):
        for area, tbl in data.items():
            s = Sched()
            if region == "田万川":
                o0, o1 = md_of(year, TAMAGAWA_OFF[0]), md_of(year, TAMAGAWA_OFF[1])
                offs = {d for d in fiscal_days(year) if o0 <= d <= o1}
                note = "（祝日も収集。12月30日〜1月3日は休み）"
            else:
                offs = {md_of(year, x) for x in SUSA_OFF[area]}
                note = "（祝日も収集。" + "・".join(f"{d.month}月{d.day}日" for d in sorted(offs)) + "は休み）"
            for d in fiscal_days(year):
                if hit(tbl["可燃"], d) and d not in offs:
                    s.add(d, "可燃")
            s.rules["可燃"] = say(tbl["可燃"]) + note
            for c in ("プラ", "不燃陶", "古紙有害", "缶びんペット", "大型"):
                ds = table_days(year, tbl, c)
                n_month = {m: sum(1 for d in ds if d.month == m) for m in MONTHS}
                for d in ds:
                    if d.weekday() > 4:
                        raise SystemExit(f"{region}{area}：{NAME[c]}の {d} が土日です（書き写しのまちがい？）")
                    s.add(d, c)
                if region == "須佐" and c in SUSA_RULE[area]:
                    want = [d for d in fiscal_days(year) if hit(SUSA_RULE[area][c], d)]
                    if sorted(want) != sorted(ds):
                        raise SystemExit(f"須佐{area}：{NAME[c]}の日が「第{SUSA_RULE[area][c]}曜」とちがいます {sorted(set(ds) ^ set(want))}")
                if c == "大型":
                    s.rules[c] = "年4回（" + "・".join(f"{d.month}月{d.day}日" for d in sorted(ds, key=lambda d: (d.year, d.month))) + "。予約）"
                elif region == "須佐":
                    s.rules[c] = say(SUSA_RULE[area][c])
                else:
                    s.rules[c] = f"月{max(n_month.values())}回（日はカレンダーで確認）"
            add(f"{region}地域", f"{area}地区", s.out(), areas[area])
        print(f"  {region}：{len(data)}地区")

    # 大島：表の日が「第○水曜日」から祝日・休日を除いたものと同じか
    for c, spec in OSHIMA_RULE.items():
        want = [d for d in fiscal_days(year) if hit(spec, d) and d not in hol]
        got = table_days(year, OSHIMA, c)
        if sorted(want) != sorted(got):
            raise SystemExit(f"大島：{NAME[c]}の表の日が「第{spec}曜日（祝日・休日を除く）」とちがいます {sorted(set(want) ^ set(got))}")
    y0, y1 = md_of(year, OSHIMA_YEAR_END[0]), md_of(year, OSHIMA_YEAR_END[1])
    off = set(hol) | {md_of(year, x) for x in OSHIMA_OFF} | {d for d in fiscal_days(year) if y0 <= d <= y1}
    for area, burn in OSHIMA_AREAS.items():
        s = Sched()
        for d in fiscal_days(year):
            if hit(burn, d) and d not in off:
                s.add(d, "可燃")
        for c in OSHIMA:
            for d in table_days(year, OSHIMA, c):
                for cc in (["不燃", "缶びんペット"] if c == "不燃" else [c]):
                    s.add(d, cc)
        s.rules = {"可燃": f"毎週{burn}曜日（祝日・休日、8月15日、12月31日〜1月3日は休み）",
                   "不燃": "毎月第2・4水曜日（祝日・休日は休み）", "缶びんペット": "毎月第2・4水曜日（祝日・休日は休み）",
                   "プラ": "毎月第1・3水曜日（祝日・休日は休み）"}
        add("大島地区", area, s.out(cut=[7, 0]), "燃やせるごみの曜日で分けています（市のカレンダーの「赤穂瀬先・前」「本村側」）")
    print("  大島：2地区")

    # 見島：早見表の文字が、MISHIMA のとおりか
    p = M.SOURCES / "35_山口県" / "35204_萩市" / "分別の冊子" / "早見表_見島.pdf"
    t = re.sub(r"\s+", "", nf("".join(pg.get_text() for pg in pymupdf.open(p))))
    if f"令和{year - 2018}年度" not in t:
        raise SystemExit(f"見島の早見表が令和{year - 2018}年度のものではありません：{p}")
    for s_ in ("週2回収集(月・木曜日)(祝日は休み)", "月1回収集(第1水曜日)", "月2回収集(第2・4水曜日)", "月1回収集(第3水曜日)",
               "4月・6月・8月・9月・10月・11月・12月・2月・3月の第1木曜日"):
        if s_ not in t.replace("１", "1"):
            raise SystemExit(f"見島の早見表に「{s_}」が見つかりません（MISHIMA を直す）")
    s = Sched()
    for d in fiscal_days(year):
        for c, spec in MISHIMA.items():
            if hit(spec, d) and not (c == "可燃" and d in hol):
                s.add(d, c)
        if d.month in MISHIMA_BIG_MONTHS and hit("1木", d):
            s.add(d, "大型")
    s.rules = {"可燃": "毎週月・木曜日（祝日は休み）", "プラ": "毎月第1水曜日（祝日も収集）", "資源有害": "毎月第2・4水曜日（祝日も収集）",
               "不燃": "毎月第3水曜日（祝日も収集。焼却灰も）", "大型": "4・6・8・9・10・11・12・2・3月の第1木曜日（見島支所へ予約）"}
    # 年末年始は島内放送で知らせるだけで、ネットに出ないので「未定」にする（2026-12-03 持ち主の決定）。
    # アプリは、この地区だけ 12月29日〜1月3日 を「未定」と出す（収集日を言い切らない）
    o = s.out()
    off = (f"{year}-12-29", f"{year + 1}-01-03")
    o["days"] = {k: v for k, v in o["days"].items() if not (off[0] <= k <= off[1])}
    o["yearEnd"] = {"off": list(off), "tentative": True, "note": "島内放送・集積所の案内で知らせることになっています"}
    add("見島地区", "見島", o,
        "見島の早見表の「第○曜日」から作った日です。連休や年末年始の変更は、島内放送・集積所の案内で確かめてください")
    print("  見島：1地区")


# ---------------- ダウンロード ----------------
def download(year, dest, web, plan):
    dest = Path(dest)
    raw = web.get(PAGE)
    page = web.text(raw)
    if f"令和{'０１２３４５６７８９'[(year - 2018) % 10] if year - 2018 < 10 else year - 2018}年度" not in page and f"令和{year - 2018}年度" not in nf(page):
        plan.problem(f"{PAGE} が令和{year - 2018}年度のページではありません（新しい年度のページを探す）")
        return
    plan.add(PAGE, dest / "カレンダーのページ.html", raw)
    links = web.links(page, PAGE)
    for r in REGIONS:
        found = [u for u, label in links if u.endswith(".pdf") and nf(label).replace(" ", "").startswith(f"{r}地域")]
        if found:
            plan.add(found[-1], dest / f"カレンダー_{r}.pdf")
        else:
            plan.problem(f"{PAGE} に「{r}地域」のカレンダー PDF が見つかりません")
    try:
        plan.add(NENMATSU, dest / "年末年始.html")
    except Exception as e:  # noqa: BLE001
        plan.problem(f"年末年始のページ（{NENMATSU}）：{e}")


# ---------------- まとめ ----------------
# よみ（kana.yomi で読めないもの・読みがちがうもの）
YOMI = {"川島": "かわしま", "土原3区": "ひじわら3く", "土原2区": "ひじわら2く", "御許町": "おもとまち", "唐樋町": "からひまち",
        "江向": "えむかい", "平安古": "ひやこ", "堀内": "ほりうち", "城東": "じょうとう", "樽屋町": "たるやまち",
        "今魚店町": "いまうおのたなまち", "北古萩": "きたふるはぎ", "細工町": "さいくまち", "塩屋町": "しおやまち",
        "恵美須町": "えびすまち", "瓦町": "かわらまち", "米屋町": "こめやまち", "東田町": "ひがしたまち", "西田町": "にしたまち",
        "津守町": "つもりまち", "上五間町": "かみごけんまち", "下五間町": "しもごけんまち", "吉田町": "よしだまち",
        "古萩町": "ふるはぎまち", "今古萩町": "いまふるはぎまち", "熊谷町": "くまやまち", "浜崎新町": "はまさきしんまち",
        "浜崎": "はまさき", "東浜崎": "ひがしはまさき", "目代": "もくだい", "中津江": "なかつえ", "上野": "うえの",
        "椎原": "しいばら", "中ノ倉": "なかのくら", "松本市": "まつもといち", "長山": "ながやま", "船津": "ふなつ",
        "無田ヶ原": "むたがはら", "無田ヶ原口": "むたがはらぐち", "新川": "しんかわ", "香川津": "かがわづ", "鶴江": "つるえ",
        "前小畑": "まえおばた", "中小畑": "なかおばた", "後小畑": "うしろおばた", "越ヶ浜": "こしがはま", "霧口": "きりぐち",
        "沖原": "おきばら", "大屋": "おおや", "笠屋": "かさや", "河内": "こうち", "椿": "つばき", "濁淵": "にごりぶち",
        "金谷": "かなや", "雑式町": "ぞうしきまち", "青海": "おうみ", "木間": "こま", "山田": "やまだ", "玉江": "たまえ",
        "玉江浦": "たまえうら", "倉江": "くらえ", "小原": "おばら", "三見": "さんみ", "明石・飯井": "あかし・いい",
        "大井": "おおい", "河添": "こうぞえ", "椿町": "つばきまち", "橋本町": "はしもとまち",
        "高俣": "たかまた", "吉部": "きべ", "福栄": "ふくえ", "明木": "あきらぎ", "佐々並（釿切を含む）": "ささなみ",
        "赤穂瀬先・前": "あこせさき・まえ", "本村側": "ほんむらがわ", "見島": "みしま",
        "土原1区（月・木）": "ひじわら1く", "土原1区（火・金）": "ひじわら1く",
        "A地区": "えーちく", "B地区": "びーちく", "C地区": "しーちく", "D地区": "でぃーちく"}
def make_calendar(folder, year):
    folder = Path(folder)
    schedules, areas = {}, []

    def add(region, n, sched, d):
        key = f"{region}：{n}"
        schedules[key] = sched
        a = {"r": region, "n": n, "s": key, "y": YOMI.get(n) or kana.yomi(re.sub(r"（.*?）", "", n))}
        if d:
            a["d"] = d
        areas.append(a)

    make_hagi(year, folder, add)
    make_drawn(year, folder, add)
    make_tables(year, add)
    print(f"萩市：地区 {len(areas)}・日程 {len(schedules)}")
    return {"year": year, "schedules": schedules, "areas": areas}
