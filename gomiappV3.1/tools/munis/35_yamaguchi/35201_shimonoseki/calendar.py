"""山口県 下関市（35201）：「ごみの分け方・出し方ガイド」の PDF から収集日データを作る。

このファイルのきまり（どの自治体も同じ形。tools/update_year.py・download_sources.py から使う）:
  NEED                       … 元データ/<県>/<自治体>/<年度>年度/ に置くファイルの名前
  download(year, dest, web, plan) … 市のサイトから NEED のファイルを探して plan に入れる（web は tools/lib/web.py）
  make_calendar(src, year)   … src（上のフォルダ）のファイルから収集日データ（dict）を作る。読めなければ例外で止める

市のサイトのつくり（令和8年度）:
  「家庭ごみ」の一覧（/site/gomi/list75-261.html）→「令和8年（2026年）度ごみの分け方・出し方ガイド」（/site/gomi/143543.html）。
  ページの表「令和8年度 収集日カレンダー・戸別収集日一覧表」に、区域ごとに2つの PDF がある（7行）:
    ごみステーションの収集日カレンダー … 燃やせるごみ・プラ・びん缶・古紙・ペットボトルの日（1年分を1枚に）
    粗大ごみ等の戸別収集日一覧表       … 戸別収集（燃やせないごみ・有害ごみ・粗大ごみ。申し込みが必要）の収集日と受付締切日
  行は 旧市内 月木エリア（菊川町も同じカレンダー）・旧市内 火金エリア・豊田町・豊浦Ａ・豊浦Ｂ・豊北Ａ・豊北Ｂ の順。
  ページの下に「本庁地区一覧」「勝山地区一覧」（町名 → 月木・火金エリア）がある。

PDF の文字は、どれも「図形」になっていて文字として取り出せない（get_text が空）。そこで:
  ・収集日カレンダーは、マスの色（柄）を画像にして読む（`STATION_COLORS`）。マスの位置は `GRID`（どの区域の PDF も同じ）。
    「24/31」のように2つの日が1マスのところは、同じ色が両方の日にかかる（同じ曜日）。
  ・戸別収集日一覧表は、数字の図形の形（大きさ・はじまりの位置・線と曲線の並び）を `GLYPH` で文字にして読む。
    知らない形があると、その字は読めず、日付がそろわないので止まる（新しい年度で字の形が変わったら、GLYPH に足す）。
  ・戸別収集日一覧表の列（どの地区の日か）と、地区の町名は、PDF の見出しの文字も図形なので、画像を見て `KOBETSU_COLS`・`AREAS` に書き写した。
    毎年、PDF の列の並びと町名が変わっていないか、画像で確かめる（README.md）。

フォルダ（元データ/35_山口県/35201_下関市/<年度>年度/）に置くもの:
  ガイドのページ.html            … 上のページ
  カレンダー/<番号>.pdf          … 収集日カレンダー（7件）
  戸別収集日一覧表/<番号>.pdf    … 粗大ごみ等の戸別収集日一覧表（7件。豊北Ａ・豊北Ｂは同じ中身）
"""
import collections
import datetime as dt
import html
import re
import unicodedata
from pathlib import Path

import pymupdf

SITE = "https://www.city.shimonoseki.lg.jp"
LIST = SITE + "/site/gomi/list75-261.html"     # 家庭ごみ
NEED = ["ガイドのページ.html"]
WD = "日月火水木金土"

# ページの表の行（上から）→ 収集日カレンダーの名前（区域）
STATIONS = ["月木", "火金", "豊田", "豊浦A", "豊浦B", "豊北A", "豊北B"]
ROW_MARK = {"月木": "月木エリア", "火金": "火金エリア", "豊田": "豊田町", "豊浦A": "豊浦A", "豊浦B": "豊浦B", "豊北A": "豊北A", "豊北B": "豊北B"}
STATION_LABEL = {"月木": "旧市内・燃やせるごみ月木エリア", "火金": "旧市内・燃やせるごみ火金エリア", "豊田": "豊田町",
                 "豊浦A": "豊浦A", "豊浦B": "豊浦B", "豊北A": "豊北A", "豊北B": "豊北B"}

# 収集日カレンダーのマスの色（柄のいちばん濃い色。PDF を画像にして取った）→ 区分
STATION_COLORS = {
    (0xF9, 0xAF, 0x9C): "可燃",      # 燃やせるごみ（塗り）
    (0x5C, 0xCC, 0xF5): "プラ",      # プラマーク容器包装（青のたてじま）
    (0xFF, 0xCB, 0x03): "びん缶",    # びん・缶（黄色のよこじま）
    (0xA8, 0xA9, 0xAD): "古紙",      # 新聞紙・雑誌類・ダンボール（灰色のこうし）
    (0xF6, 0xAD, 0xCC): "ペット",    # ペットボトル（桃色のななめじま）
}
# 月のカレンダーの位置（ポイント）：横に3つ（x）・たてに4段（y は1週目の行の上）。1マスの幅・高さ。どの区域の PDF も同じ
GRID = {"x": [30.6, 214.0, 397.8], "y": [249.6, 382.9, 516.4, 649.3], "w": 172.2 / 7, "h": 18.8}
ZOOM = 4

# 戸別収集日一覧表：数字などの図形の形 → 文字（glyph_sig の形）。令和8年度の PDF 7件で、日付の欄に出てくる形をすべて画像で見て決めた
GLYPH = {
    "5x16@4,4|cclccl": "(", "7x23@4,4|cclccl": "(",
    "5x16@1,4|cclccl": ")", "7x23@2,4|cclccl": ")",
    "7x14@3,0|llll": "/", "7x15@3,0|llll": "/", "8x14@3,0|llll": "/", "8x15@3,0|llll": "/",
    "10x12@2,4|cccccccccccccccccc": "0", "10x13@2,4|cccccccccccccccccc": "0", "12x18@2,4|ccccccccc": "0", "12x19@2,4|ccccccccc": "0", "17x25@2,4|ccccccccc": "0",
    "4x12@4,4|clcclclcllcl": "1", "5x12@4,4|clcclclcllcl": "1", "6x16@0,1|lllllll": "1", "6x18@0,1|lllllll": "1", "7x18@0,1|lllllll": "1", "9x24@0,1|lllllll": "1",
    "12x18@2,3|ccclcccclll": "2", "13x19@2,3|ccclcccclll": "2", "18x24@2,3|ccclcccclll": "2", "9x12@3,4|clclccccccclccccccccl": "2", "9x13@3,4|clclccccccclccccccccl": "2",
    "10x12@0,3|ccccccccccclccccclccccccl": "3", "10x13@0,3|ccccccccccclccccclccccccl": "3", "12x18@0,4|cccccclccclllcccl": "3", "12x19@0,4|cccccclccclllcccl": "3", "13x19@0,4|cccccclccclllcccl": "3", "17x25@0,4|cccccclccclllcccl": "3", "9x12@0,3|ccccccccccclccccclccccccl": "3", "9x13@0,3|ccccccccccclccccclccccccl": "3",
    "10x12@4,2|cllclclclcllclcllclllccl": "4", "10x12@4,3|cllclclclcllclcllclllccl": "4", "12x18@3,4|llllllllllllll": "4", "13x18@3,4|llllllllllllll": "4", "18x24@3,4|llllllllllllll": "4",
    "12x18@4,0|lllcccclcccclll": "5", "17x24@4,0|lllcccclcccclll": "5", "9x12@0,3|cccccccllclclcclclccccccl": "5", "9x13@0,3|cccccccllclclcclclccccccl": "5",
    "12x18@3,0|cccccccclcccc": "6", "12x19@3,0|cccccccclcccc": "6", "13x19@3,0|cccccccclcccc": "6", "17x25@3,0|cccccccclcccc": "6", "9x12@4,1|ccccccccccccclccccc": "6", "9x13@4,1|ccccccccccccclccccc": "6",
    "11x16@0,0|lllllll": "7", "12x17@0,0|lllllll": "7", "12x18@0,0|lllllll": "7", "13x18@0,0|lllllll": "7", "17x24@0,0|lllllll": "7", "18x24@0,0|lllllll": "7", "9x12@4,0|clclclcclccl": "7",
    "10x12@1,2|ccccccccccccccccccccc": "8", "10x12@1,2|ccccccccccccclcccccccc": "8", "10x13@1,2|ccccccccccccccccccccc": "8", "10x13@1,2|ccccccccccccclcccccccc": "8", "12x18@3,2|cccccccccccccccc": "8", "12x19@3,2|cccccccccccccccc": "8", "17x25@3,2|cccccccccccccccc": "8", "9x12@1,2|ccccccccccccccccccccc": "8", "9x13@1,2|ccccccccccccccccccccc": "8",
    "11x16@1,4|cccccccclcccc": "9", "12x18@1,4|cccccccclcccc": "9", "12x19@1,4|cccccccclcccc": "9", "13x19@1,4|cccccccclcccc": "9", "17x25@1,4|cccccccclcccc": "9", "8x11@0,4|cccccccclcccc": "9", "8x12@0,4|cccccccclcccc": "9", "8x12@1,4|cccccccclcccc": "9", "9x12@0,3|ccccccccccccccclcccc": "9", "9x13@0,3|ccccccccccccccclcccc": "9", "9x13@1,4|cccccccclcccc": "9",
    "11x14@0,3|clllllclcclcclrere": "日", "13x15@0,0|llllrellll": "日", "19x21@0,0|llllrellll": "日",
    "13x15@4,0|llclcllclllclllllllll": "月", "13x16@4,0|llclcllclllclllllllll": "月", "20x22@4,0|llclcllclllclllllllll": "月",
    "16x16@0,4|clllclclllllllllcl": "木", "24x23@0,3|clllclclllllllllcl": "木", "24x23@0,4|clllclclllllllllcl": "木",
    "15x16@2,0|llclllclclcclcccllclclll": "水", "15x16@2,0|llclllclclcclcclllclclll": "水", "23x23@2,0|llclllclclcclcclllclclll": "水",
    "15x16@1,2|clclclclclcclcclll": "火", "23x23@1,2|clclclclclcclcclll": "火",
    "15x15@1,2|lllllllclclllllclcllllllllclclclclccl": "金", "23x22@1,2|lllllllclclllllclcllllllllclclclclccl": "金",
}

# 戸別収集日一覧表の列（左から）→ その列の日に出す地区のまとまり（PDF の見出しを画像で見て書いた。毎年確かめる）
#   旧市内の表は1行に8つの地区の「収集日・締切日」が並ぶ。1つの列の中に、下の段の地区（例：勝山Ａの下に長府Ｂ）が同じ日で入っている。
#   豊田町・豊浦は1つの表を、左半分（4〜9月）と右半分（10〜3月）に分けて並べている。
#   豊北は「阿川・粟野・滝部・田耕・北宇賀」と「角島・神田・神田上・矢玉」の2つ（それぞれ左が4〜9月・右が10〜3月）。豊北Ａ・豊北Ｂの PDF は同じ中身。
KOBETSU_COLS = {
    "月木": ["本庁D", "勝山A・長府B", "勝山B・長府A", "勝山C・安岡・吉見・内日", "勝山E", "清末・王司", "小月・王喜・吉田", "菊川町"],
    "火金": ["本庁A・勝山D", "本庁B・彦島A", "本庁C・勝山E・川中E", "本庁E", "川中A", "川中B", "川中C", "彦島B・川中D"],
    "豊田": ["豊田町"],
    "豊浦A": ["豊浦A"],
    "豊浦B": ["豊浦B"],
    "豊北A": ["阿川・粟野・滝部・田耕・北宇賀", "角島・神田・神田上・矢玉"],
    "豊北B": ["阿川・粟野・滝部・田耕・北宇賀", "角島・神田・神田上・矢玉"],
}
KOBETSU_FORM = {"月木": "slash", "火金": "slash"}     # ほかは「4月 9日(木)」の形
ROWS = 24      # 1年の戸別収集日（月2回）

# 地区（地域, 地区名, 収集日カレンダー, 戸別収集のまとまり, 町名など＝市の資料の書き方）
#   旧市内は、戸別収集日一覧表の地区（本庁Ａ…）。町名は一覧表のとおり（本庁・勝山は、ガイドのページの「本庁地区一覧」「勝山地区一覧」とも同じ）。
#   勝山Ｅは、燃やせるごみが月木の町（一の宮住吉2・3丁目、楠乃1丁目）と火金の町（一の宮町など）に分かれるので2つにした（勝山地区一覧のとおり）。
#   菊川・豊田・豊浦・豊北は、ガイドのページの表の区域（地区）のとおり。
#   豊北の「二見・掛地地区」は、戸別収集日一覧表のどちらのまとまりにも名前がないので、戸別収集日を入れない（README の「人がやること」）。
AREAS = [
    ("本庁", "本庁A", "火金", "本庁A・勝山D", "丸山町1～5丁目、細江町1～3丁目、細江新町、南部町、名池町、観音崎町、岬之町、入江町、西入江町、あるかぽーと、上田中町1～8丁目、田中町、向洋町1～3丁目、栄町、東向山町、向山町、元町、後田町4～5丁目、羽山町、大和町1・2丁目、東大和町1・2丁目"),
    ("本庁", "本庁B", "火金", "本庁B・彦島A", "大坪本町、武久町1・2丁目、武久西原台、山の田東町、山の田南町、山の田本町、山の田西町、山の田北町、山の田中央町、大学町1～5丁目"),
    ("本庁", "本庁C", "火金", "本庁C・勝山E・川中E", "東神田町、西神田町、春日町、山手町、中央町、長崎新町、長崎本町、長崎中央町、長崎町1丁目、豊前田町1～3丁目、竹崎町1～4丁目、上条町、関西町、関西本町、笹山町、長門町、大平町、藤附町、西大坪町、南大坪町、神田町1・2丁目、桜山町、伊崎町1・2丁目、今浦町、新地町、新地西町、上新地町1～5丁目、筋ヶ浜町、筋川町、汐入町、金比羅町"),
    ("本庁", "本庁D", "月木", "本庁D", "みもすそ川町、壇之浦町、本町1～4丁目、阿弥陀寺町、中之町、唐戸町、赤間町、宮田町1・2丁目、幸町、貴船町1～4丁目、椋野町1～3丁目、新椋野1～3丁目、大字椋野、山の口町、後田町1～3丁目、石神町、幡生町1丁目、生野町1・2丁目、宝町、三河町、卸新町、椋野上町、藤ケ谷町"),
    ("本庁", "本庁E", "火金", "本庁E", "幡生宮の下町、幡生本町、幡生町2丁目、幡生新町"),
    ("彦島", "彦島A", "火金", "本庁B・彦島A", "海士郷町、老町1～3丁目、本村町1～7丁目、迫町1～7丁目、西山町1～5丁目、竹ノ子島町"),
    ("彦島", "彦島B", "火金", "彦島B・川中D", "杉田町1・2丁目、弟子待町1～3丁目、弟子待東町、山中町1・2丁目、桜ヶ丘町、向井町1・2丁目、田の首町1・2丁目、塩浜町1～4丁目、角倉町1～4丁目、江の浦町1～9丁目、緑町、福浦町1～3丁目、六連島"),
    ("川中", "川中A", "火金", "川中A", "綾羅木本町1～9丁目、綾羅木南町1～3丁目、綾羅木新町1～4丁目、大字綾羅木"),
    ("川中", "川中B", "火金", "川中B", "伊倉町1～3丁目、稗田町、稗田中町、稗田南町、稗田西町、稗田北町、川中本町、川中本町1・2丁目、川中豊町1～7丁目、伊倉新町1～5丁目、古屋町1・2丁目"),
    ("川中", "川中C", "火金", "川中C", "大字延行、大字有富、大字石原、熊野西町、熊野町1～3丁目"),
    ("川中", "川中D", "火金", "彦島B・川中D", "垢田町1～5丁目、大字垢田、新垢田東町1・2丁目、新垢田南町1～3丁目、新垢田西町1～4丁目、新垢田北町"),
    ("川中", "川中E", "火金", "本庁C・勝山E・川中E", "伊倉本町、伊倉東町、大字伊倉、グランドパレス新下関Ⅱ"),
    ("勝山", "勝山A", "月木", "勝山A・長府B", "秋根東町、秋根南町1・2丁目、田倉御殿町1・2丁目、形山みどり町、秋根上町1～3丁目、形山町、大字秋根、大字田倉、大字形山"),
    ("勝山", "勝山B", "月木", "勝山B・長府A", "勝谷新町1～4丁目、一の宮本町1・2丁目、一の宮住吉1丁目、前勝谷町、一の宮東町1～3丁目、楠乃2～5丁目、東勝谷、大字勝谷、大字楠乃"),
    ("勝山", "勝山C", "月木", "勝山C・安岡・吉見・内日", "大字井田、大字小野"),
    ("勝山", "勝山D", "火金", "本庁A・勝山D", "秋根本町1・2丁目、秋根西町1・2丁目、秋根新町、秋根北町"),
    ("勝山", "勝山E（一の宮住吉・楠乃）", "月木", "勝山E", "一の宮住吉2・3丁目、楠乃1丁目"),
    ("勝山", "勝山E（一の宮町など）", "火金", "本庁C・勝山E・川中E", "一の宮町1～5丁目、一の宮学園町、一の宮卸本町"),
    ("長府", "長府A", "月木", "勝山B・長府A", "印内町、前八幡町、八幡町、古城町、中六波町、豊城町、日の出町、満珠町、満珠新町、四王司町、新四王司町、港町、江下町、松小田本町、松小田中町、松小田東町、松小田西町、松小田南町、松小田北町、大字松小田、扇町、才川1・2丁目、千鳥ケ丘町、ゆめタウン"),
    ("長府", "長府B", "月木", "勝山A・長府B", "大字前田、大字高畑、前田1・2丁目、高場町、向田町、浜浦町、浜浦南町、浜浦西町、大字豊浦村、野久留米町、外浦町、黒門町、黒門東町、黒門南町、羽衣町、羽衣南町、松原町、新松原町、宮崎町、東侍町、侍町1・2丁目、川端1・2丁目、南之町、惣社町、古江小路町、土居の内町、中浜町、中之町、金屋町、金屋浜町、宮の内町、逢坂町、亀の甲1・2丁目、紺屋町、三島町、安養寺1～4丁目、珠の浦町、豊浦町、中尾町、中土居本町、中土居北町"),
    ("安岡", "安岡", "月木", "勝山C・安岡・吉見・内日", "安岡支所管内全域"),
    ("吉見", "吉見", "月木", "勝山C・安岡・吉見・内日", "吉見支所管内全域"),
    ("内日", "内日", "月木", "勝山C・安岡・吉見・内日", "内日支所管内全域"),
    ("清末", "清末", "月木", "清末・王司", "清末支所管内全域"),
    ("王司", "王司", "月木", "清末・王司", "王司支所管内全域"),
    ("小月", "小月", "月木", "小月・王喜・吉田", "小月支所管内全域"),
    ("王喜", "王喜", "月木", "小月・王喜・吉田", "王喜支所管内全域"),
    ("吉田", "吉田", "月木", "小月・王喜・吉田", "吉田支所管内全域"),
    ("菊川", "菊川町", "月木", "菊川町", "菊川町全域"),
    ("豊田", "豊田町", "豊田", "豊田町", "豊田町全域"),
    ("豊浦", "室津地区", "豊浦A", "豊浦A", "室津上・下"),
    ("豊浦", "宇賀地区", "豊浦A", "豊浦A", "宇賀"),
    ("豊浦", "黒井地区", "豊浦A", "豊浦A", "厚母郷・豊洋台・黒井・吉永・涌田後地"),
    ("豊浦", "川棚地区", "豊浦B", "豊浦B", ""),
    ("豊浦", "小串地区", "豊浦B", "豊浦B", ""),
    ("豊北", "阿川・粟野地区", "豊北A", "阿川・粟野・滝部・田耕・北宇賀", ""),
    ("豊北", "滝部地区", "豊北A", "阿川・粟野・滝部・田耕・北宇賀", ""),
    ("豊北", "田耕・上畑・下畑・寺畑地区", "豊北A", "阿川・粟野・滝部・田耕・北宇賀", ""),
    ("豊北", "神田上（直子）地区", "豊北A", "角島・神田・神田上・矢玉", ""),
    ("豊北", "神田（堀越）地区", "豊北A", "角島・神田・神田上・矢玉", ""),
    ("豊北", "神田上（直子を除く）地区", "豊北B", "角島・神田・神田上・矢玉", ""),
    ("豊北", "神田（堀越を除く）地区", "豊北B", "角島・神田・神田上・矢玉", ""),
    ("豊北", "矢玉地区", "豊北B", "角島・神田・神田上・矢玉", ""),
    ("豊北", "二見・掛地地区", "豊北B", "", "戸別収集日は豊北総合支所 市民生活課へ"),
    ("豊北", "角島地区", "豊北B", "角島・神田・神田上・矢玉", ""),
]
REGIONS = ["本庁", "彦島", "川中", "勝山", "長府", "安岡", "吉見", "内日", "清末", "王司", "小月", "王喜", "吉田", "菊川", "豊田", "豊浦", "豊北"]
ORDER = ["可燃", "プラ", "びん缶", "ペット", "古紙", "戸別", "戸別締切"]
# ごみを出す時刻（ガイド3ページ：ふつうは朝8時30分まで。豊浦町は朝8時（7〜9月は朝7時）まで、豊北町は朝6時まで）。
# アプリは1つの時刻しか持てないので、豊浦町は1年中「朝7時」にした（遅い時刻を出して出しそびれないように）
CUT = {"豊浦A": [7, 0], "豊浦B": [7, 0], "豊北A": [6, 0], "豊北B": [6, 0]}


def clean(t):
    return re.sub(r"[\s　​]+", "", unicodedata.normalize("NFKC", html.unescape(t)))


# ---------- ダウンロード ----------
def page_title(year):
    return f"令和{year - 2018}年({year}年)度ごみの分け方・出し方ガイド"


def download(year, dest, web, plan):
    top = web.text(web.get(LIST))
    url = next((u for u, label in web.links(top, LIST) if clean(label) == page_title(year)), None)
    if not url:
        plan.problem(f"「家庭ごみ」の一覧に「{page_title(year)}」がありません（{LIST}）")
        return
    raw = web.get(url)
    page = web.text(raw)
    plan.add(url, Path(dest) / "ガイドのページ.html", raw)
    try:
        rows = table_rows(page, year)
    except SystemExit as e:
        plan.problem(str(e))
        return
    for r in rows:
        plan.add(r["cal_url"], Path(dest) / "カレンダー" / r["cal"])
        plan.add(r["kob_url"], Path(dest) / "戸別収集日一覧表" / r["kob"])


def table_rows(page, year):
    """ガイドのページの表 → [{"key": 区域, "cal": 収集日カレンダーの PDF, "kob": 戸別収集日一覧表の PDF, …}]（STATIONS の順）"""
    t = clean(re.sub(r"<[^>]+>", "", page))
    if page_title(year) not in t:
        raise SystemExit(f"ガイドのページが {page_title(year)} ではありません")
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        cal = re.search(r'href="([^"]*?/uploaded/attachment/(\d+)\.pdf)"[^>]*>\s*収集日カレンダー', tr)
        kob = re.search(r'href="([^"]*?/uploaded/attachment/(\d+)\.pdf)"[^>]*>\s*戸別収集日一覧表', tr)
        if not cal or not kob:
            continue
        out.append({"text": clean(re.sub(r"<[^>]+>", "", tr)), "cal": cal.group(2) + ".pdf", "kob": kob.group(2) + ".pdf",
                    "cal_url": SITE + cal.group(1) if cal.group(1).startswith("/") else cal.group(1),
                    "kob_url": SITE + kob.group(1) if kob.group(1).startswith("/") else kob.group(1)})
    if len(out) != len(STATIONS):
        raise SystemExit(f"ガイドのページの表に、PDF の行が {len(out)}（{len(STATIONS)} のはず）")
    for r, k in zip(out, STATIONS):
        if ROW_MARK[k] not in r["text"]:
            raise SystemExit(f"ガイドのページの表の行の順番がちがいます（{k} の行に「{ROW_MARK[k]}」がない：{r['text'][:40]}）")
        r["key"] = k
    return out


# ---------- 収集日カレンダー（マスの色） ----------
def read_station(path, year):
    page = pymupdf.open(path)[0]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM))
    s, w, n = pix.samples, pix.width, pix.n
    days = {}
    for k in range(12):
        m = (k + 3) % 12 + 1
        y = year if m >= 4 else year + 1
        bx, by = GRID["x"][k % 3], GRID["y"][k // 3]
        d = dt.date(y, m, 1)
        w0 = (d.weekday() + 1) % 7
        while d.month == m:
            i = w0 + d.day - 1
            r, c = min(i // 7, 4), i % 7          # 6週目は5行目のマスに入っている（「24/31」）
            x0, y0 = bx + c * GRID["w"], by + r * GRID["h"]
            cnt, tot = collections.Counter(), 0
            for yy in range(int((y0 + 1.5) * ZOOM), int((y0 + GRID["h"] - 1.5) * ZOOM)):
                for xx in range(int((x0 + 1.5) * ZOOM), int((x0 + GRID["w"] - 1.5) * ZOOM)):
                    j = (yy * w + xx) * n
                    px = (s[j], s[j + 1], s[j + 2])
                    tot += 1
                    for col, cat in STATION_COLORS.items():
                        if sum(abs(a - b) for a, b in zip(px, col)) <= 24:
                            cnt[cat] += 1
            hits = [c_ for c_, v in cnt.items() if v >= tot * 0.08]      # 「24/31」のマスは数字が多く、色が1割ほど
            if len(hits) > 1:
                raise SystemExit(f"{path.name}：{d} のマスに色が2つ（{hits}）")
            if hits:
                days[d] = [hits[0]]
            elif cnt and max(cnt.values()) >= tot * 0.02:
                raise SystemExit(f"{path.name}：{d} のマスの色がはっきりしません（{dict(cnt)}／{tot}）")
            d += dt.timedelta(1)
    return days


# ---------- 戸別収集日一覧表（数字の図形） ----------
def glyph_sig(d):
    r = d["rect"]
    if r.width <= 0 or r.height <= 0 or not d["items"]:
        return ""
    p = d["items"][0][1]
    p = p.tl if isinstance(p, pymupdf.Rect) else p
    return (f"{round(r.width * 2)}x{round(r.height * 2)}@{round((p.x - r.x0) / r.width * 4)},{round((p.y - r.y0) / r.height * 4)}|"
            + "".join(it[0] for it in d["items"]))


def text_rows(path):
    """PDF の図形の字を、行ごとの文字列にする（日付の大きさの字だけ。字のあいだが5ポイントより広ければ空白を入れる）"""
    page = pymupdf.open(path)[0]
    gl = []
    for d in page.get_drawings():
        r = d["rect"]
        if not d.get("fill") or r.width > 12 or r.height > 16:
            continue
        ch = GLYPH.get(glyph_sig(d))
        if ch:
            gl.append((r, ch))
    if not gl:
        raise SystemExit(f"{path.name}：字が1つも読めません（GLYPH を見直す）")
    hmax = max(r.height for r, c in gl if c.isdigit())
    gl = [(r, c) for r, c in gl if r.height >= hmax * 0.7]      # 「令和9年」の小さい字は外す
    gl.sort(key=lambda t: (t[0].y0 + t[0].y1) / 2)
    rows, last = [], None
    for r, c in gl:
        y = (r.y0 + r.y1) / 2
        if last is None or y - last > 3:
            rows.append([])
        rows[-1].append((r, c))
        last = y
    out = []
    for g in rows:
        g.sort(key=lambda t: t[0].x0)
        s, px = "", None
        for r, c in g:
            if px is not None and r.x0 - px > 5:
                s += " "
            s += c
            px = r.x1
        out.append(s)
    return out


def fy_date(year, m, d):
    return dt.date(year if m >= 4 else year + 1, m, d)


def read_kobetsu(path, key, year):
    """→ {まとまりの名前: [(収集日, 締切日), …]}"""
    cols = KOBETSU_COLS[key]
    rows = text_rows(path)
    pairs = []      # 行ごとの (月, 日, 曜日)
    for s in rows:
        if KOBETSU_FORM.get(key) == "slash":
            ds = [(int(a), int(b), "") for a, b in re.findall(r"(\d{1,2})/(\d{1,2})", s)]
        else:
            ds = [(int(a), int(b), w) for a, b, w in re.findall(r"(\d{1,2})月(\d{1,2})日\((.)\)", s.replace(" ", ""))]
        if ds:
            pairs.append(ds)
    out = {c: [] for c in cols}
    if KOBETSU_FORM.get(key) == "slash":
        if len(pairs) != ROWS or any(len(p) != 2 * len(cols) for p in pairs):
            raise SystemExit(f"{path.name}：日付の行が {len(pairs)}（{ROWS} のはず）か、1行の日付の数が {2 * len(cols)} でない：{[len(p) for p in pairs]}")
        for p in pairs:
            for i, c in enumerate(cols):
                out[c].append((p[2 * i], p[2 * i + 1]))
    else:
        half = ROWS // 2
        if len(pairs) != half or any(len(p) != 4 * len(cols) for p in pairs):
            raise SystemExit(f"{path.name}：日付の行が {len(pairs)}（{half} のはず）か、1行の日付の数が {4 * len(cols)} でない：{[len(p) for p in pairs]}")
        for i, c in enumerate(cols):
            first = [(p[4 * i], p[4 * i + 1]) for p in pairs]         # 左半分（4〜9月）
            second = [(p[4 * i + 2], p[4 * i + 3]) for p in pairs]    # 右半分（10〜3月）
            out[c] = first + second
    res = {}
    for c, lst in out.items():
        got = []
        for (m1, d1, w1), (m2, d2, w2) in lst:
            a, b = fy_date(year, m1, d1), fy_date(year, m2, d2)
            if m2 == 3 and m1 == 4:       # 4月の収集日の締切が3月（前の年度の3月）
                b = dt.date(year, 3, d2)
            for dd, ww in ((a, w1), (b, w2)):
                if ww and WD[(dd.weekday() + 1) % 7] != ww:
                    raise SystemExit(f"{path.name}：{c} の {dd} の曜日が（{ww}）になっています（読みまちがい？）")
            if not (0 < (a - b).days <= 14):
                raise SystemExit(f"{path.name}：{c} の収集日 {a} と締切日 {b} の間がおかしい")
            got.append((a, b))
        cs = [a for a, b in got]
        if cs != sorted(cs) or len(set(cs)) != len(cs) or cs[0] < dt.date(year, 4, 1) or cs[-1] > dt.date(year + 1, 3, 31):
            raise SystemExit(f"{path.name}：{c} の収集日の並びがおかしい：{cs}")
        res[c] = got
    return res


# ---------- まとめ ----------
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
        if c == "戸別":
            rules[c] = "月2回（申し込みが必要）"
            continue
        if c == "戸別締切":
            rules[c] = "戸別収集日の数日前"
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


def yomi_of(n):
    import kana   # tools/lib（update_year.py から呼ばれるときは読み込める）
    return kana.yomi(re.sub(r"[（(].*?[）)]", "", n).replace("ヶ", "が")).strip()


def make_calendar(folder, year):
    folder = Path(folder)
    page = (folder / "ガイドのページ.html").read_text(encoding="utf-8")
    rows = {r["key"]: r for r in table_rows(page, year)}
    station = {}
    kob = {}
    for k in STATIONS:
        r = rows[k]
        for sub, f in (("カレンダー", r["cal"]), ("戸別収集日一覧表", r["kob"])):
            if not (folder / sub / f).exists():
                raise SystemExit(f"PDF がありません：{folder / sub / f}（download_sources.py で保存する）")
        station[k] = read_station(folder / "カレンダー" / r["cal"], year)
        for c, lst in read_kobetsu(folder / "戸別収集日一覧表" / r["kob"], k, year).items():
            if c in kob and kob[c] != lst:
                raise SystemExit(f"戸別収集のまとまり「{c}」の日が、PDF によってちがいます")
            kob[c] = lst
        print(k, r["cal"], r["kob"], "ステーション", len(station[k]), "日")
    # 勝山Ｅは月木の表（勝山Ｅ）と火金の表（本庁Ｃ・勝山Ｅ・川中Ｅ）の両方に出てくる。同じ日のはず
    if kob["勝山E"] != kob["本庁C・勝山E・川中E"]:
        raise SystemExit("勝山Ｅの戸別収集日が、月木の表と火金の表でちがいます")
    res = {"year": year, "schedules": {}, "areas": []}
    for reg, name, st, kb, towns in AREAS:
        if reg not in REGIONS:
            raise SystemExit(f"地域 {reg} が REGIONS にない")
        sname = f"{STATION_LABEL[st]}／戸別：{kb or 'なし'}"
        if sname not in res["schedules"]:
            days = {d: list(c) for d, c in station[st].items()}
            if kb:
                for a, b in kob[kb]:
                    days.setdefault(a, []).append("戸別")
                    if b >= dt.date(year, 4, 1):
                        days.setdefault(b, []).append("戸別締切")
            days = {d: sorted(c, key=ORDER.index) for d, c in days.items()}
            rules, moved = rules_of(days)
            res["schedules"][sname] = {"rules": rules, "days": {d.isoformat(): c for d, c in sorted(days.items())}, "moved": moved}
            if st in CUT:
                res["schedules"][sname]["cut"] = CUT[st]
            print(" ", sname, len(days), "日", rules)
        a = {"r": reg, "n": name, "s": sname, "y": yomi_of(name)}
        if towns:
            a["d"] = towns
        res["areas"].append(a)
    print("地区", len(res["areas"]), "日程", len(res["schedules"]))
    return res

