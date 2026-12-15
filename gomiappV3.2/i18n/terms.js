// 区分の名前の訳（どの市にも出てくることばを、1回だけ訳しておく「共通の訳の辞書」）
// ・画面では、区分の名前は市の資料の日本語のまま大きく出し、その下にこの訳を小さく付ける
//   （ごみ袋・ごみステーションの看板・市のカレンダーに書いてある日本語と見くらべられるように）
// ・区分の名前を、下のことばに切り分けて訳す。1か所でも辞書にないことばがあれば、訳は出さない（推しはからない）
// ・訳はこのアプリが作ったもの。市の公式の訳があれば、あとで市ごとに上書きする
// ・ことばを足すときは、長いことばも短いことばも入れてよい（長いものから先に当てはめる）
// ・言語を足すときは、en と同じ形で zh・ko などを足す
window.GOMI_TERMS = {
  // ことばのあいだの記号
  sep: {en: {"・": ", ", "、": ", ", "，": ", ", "／": " / ", "/": " / ", "及び": " and ", " ": " ", "　": " "}},
  // 「市で収集しないもの」のような名前（言い方が市ごとにちがうので、形で見分ける）
  ng: {en: [
    [/^(?:大阪)?市(?:では|で|が|に)?.*(?:ない|ません|禁止)(?:もの|ごみ)?$/, "Not accepted by the city"],
    [/^区(?:では|で|が)?.*(?:ない|ません)(?:もの|ごみ)?$/, "Not accepted by the ward"],
    [/^町(?:では|で|が)?.*(?:ない|ません)(?:もの|ごみ)?$/, "Not accepted by the town"],
    [/^(?:収集|集積所|ごみ収集所|ごみ収集場所|ステーション).*(?:ない|ません)(?:もの|ごみ)$/, "Not collected"]
  ]},
  en: {
    // 燃やすごみ
    "燃やせるごみ": "Burnable waste", "燃えるごみ": "Burnable waste", "燃やすごみ": "Burnable waste", "可燃ごみ": "Burnable waste",
    "もえるごみ": "Burnable waste", "もやすごみ": "Burnable waste", "燃せるごみ": "Burnable waste", "燃やす袋ごみ": "Burnable waste",
    "家庭ごみ": "Household waste", "普通ごみ": "Regular waste", "焼却ごみ": "Burnable waste", "可燃": "burnable",
    "燃やす": "Burnable", "燃やせる": "Burnable",
    // 燃やさないごみ
    "燃やせないごみ": "Non-burnable waste", "燃えないごみ": "Non-burnable waste", "燃やさないごみ": "Non-burnable waste",
    "不燃ごみ": "Non-burnable waste", "もえないごみ": "Non-burnable waste", "燃せないごみ": "Non-burnable waste",
    "不燃": "non-burnable", "燃やせない": "Non-burnable", "埋立ごみ": "Landfill waste", "生ごみ": "Food waste",
    // 粗大ごみ
    "粗大ごみ": "Oversized waste", "大型ごみ": "Oversized waste", "特別大型ごみ": "Extra-large waste",
    "可燃粗大ごみ": "Burnable oversized waste", "可燃性粗大ごみ": "Burnable oversized waste", "不燃性粗大ごみ": "Non-burnable oversized waste",
    "大型可燃ごみ": "Burnable oversized waste", "大型不燃ごみ": "Non-burnable oversized waste",
    // 有害・危険
    "有害ごみ": "Hazardous waste", "危険ごみ": "Dangerous waste", "危険・有害ごみ": "Dangerous and hazardous waste",
    "危険有害ごみ": "Dangerous and hazardous waste", "有害危険ごみ": "Dangerous and hazardous waste", "危険・有害物": "Dangerous and hazardous items",
    "水銀を含む製品": "Products containing mercury",
    // 資源
    "資源物": "Recyclables", "資源ごみ": "Recyclables", "資源": "Recyclables", "資源品": "Recyclables", "資源物各種": "Recyclables",
    "有価物": "Recyclables",
    // プラスチック
    "プラスチック": "Plastics", "プラスチック類": "Plastics", "プラスチック資源": "Recyclable plastics", "資源プラスチック": "Recyclable plastics",
    "プラスチック製容器包装": "Plastic containers and packaging", "プラスチック製容器包装類": "Plastic containers and packaging",
    "容器包装プラスチック": "Plastic containers and packaging", "容器包装プラスチック類": "Plastic containers and packaging",
    "プラ製容器包装": "Plastic containers and packaging", "プラマーク容器包装": "Plastic containers and packaging",
    "容器・包装用プラスチック類": "Plastic containers and packaging",
    "製品プラスチック": "Plastic products", "商品プラスチック": "Plastic products", "その他プラスチック": "Other plastics",
    "その他プラスチック類": "Other plastics", "硬質プラスチック類": "Hard plastics", "リサイクルするプラスチック": "Recyclable plastics",
    // びん・缶・ペットボトル
    "ペットボトル": "PET bottles", "びん": "Glass bottles", "ビン": "Glass bottles", "びん類": "Glass bottles", "ビン類": "Glass bottles",
    "あきびん": "Empty glass bottles", "空きびん": "Empty glass bottles", "空きビン": "Empty glass bottles", "ガラスびん": "glass bottles",
    "缶": "Cans", "かん": "Cans", "カン": "Cans", "缶類": "Cans", "かん類": "Cans", "空き缶": "Empty cans", "空きカン": "Empty cans",
    "びん缶": "Glass bottles, Cans", "びん・缶類": "Glass bottles, Cans", "びん・かん類": "Glass bottles, Cans",
    "飲食用びん": "Food and drink glass bottles", "飲食用カン": "Food and drink cans",
    "スプレー缶": "Spray cans", "スプレーかん": "Spray cans", "カセットボンベ": "Gas cartridges", "ガスボンベ": "Gas canisters",
    "白色トレイ": "White food trays", "発泡トレイ": "Foam trays", "食品トレイ": "Food trays",
    // 金属・ガラス・陶器
    "金属": "Metal", "金属類": "Metals", "金物類": "Metal items", "小物金属": "Small metal items", "小さな金属類": "Small metal items",
    "小型金属": "Small metal items", "小型金属類": "Small metal items", "なべ類": "Pots and pans",
    "ガラス": "Glass", "ガラス類": "Glass", "陶器": "Ceramics", "陶磁器": "Ceramics", "ゴム類": "Rubber",
    // 紙・布
    "古紙": "Waste paper", "古紙類": "Waste paper", "紙類": "Paper", "紙": "Paper", "雑がみ": "Mixed paper", "雑紙": "Mixed paper",
    "ミックスペーパー": "Mixed paper", "新聞": "Newspapers", "新聞紙": "Newspapers", "雑誌": "Magazines", "雑誌類": "Magazines",
    "段ボール": "Cardboard", "ダンボール": "Cardboard", "紙パック": "Paper cartons", "飲料用紙パック": "Drink cartons", "本": "Books",
    "チラシ": "Flyers", "折込広告": "Flyers", "紙製容器包装": "Paper containers and packaging", "紙製容器包装類": "Paper containers and packaging",
    "古着": "Used clothes", "古布": "Used cloth", "古布類": "Used cloth", "衣類": "Clothes", "布類": "Cloth", "布": "Cloth", "服": "Clothes",
    "衣服類": "Clothes", "古着古布": "Used clothes and cloth", "衣類布類": "Clothes and cloth", "古着類": "Used clothes",
    // 家電・電池
    "家電リサイクル": "Home appliance recycling", "家電リサイクル品": "Home appliance recycling items", "家電リサイクル対象品": "Home appliance recycling items",
    "処理困難物": "Hard-to-process items", "処理困難ごみ": "Hard-to-process items",
    "家電4品目": "4 major home appliances", "家電リサイクル法対象品": "Items under the Home Appliance Recycling Law",
    "家電リサイクル法": "Home Appliance Recycling Law", "パソコン": "Computers", "パソコンリサイクル": "PC recycling",
    "小型家電": "Small electronics", "使用済小型家電": "Used small electronics", "使用済み小型家電": "Used small electronics",
    "小型家電製品": "Small electronics", "小型家電品": "Small electronics", "小型電気製品": "Small electronics",
    "電池類": "Batteries", "乾電池": "Dry batteries", "使用済み乾電池": "Used dry batteries", "小型充電式電池類": "Small rechargeable batteries",
    "小型充電式電池": "Small rechargeable batteries", "蛍光灯": "Fluorescent lamps", "蛍光管": "Fluorescent lamps", "蛍光灯など": "Fluorescent lamps, etc.",
    "水銀体温計": "Mercury thermometers", "ライター": "Lighters",
    // 草木・油
    "剪定枝": "Pruned branches", "せん定枝": "Pruned branches", "植木剪定材": "Pruned branches", "草木類": "Grass and branches",
    "枝木草葉類": "Grass, leaves and branches", "草・木類": "Grass and branches", "落ち葉": "Fallen leaves", "雑草": "Weeds",
    "刈り草": "Cut grass", "木の枝": "Branches", "葉": "Leaves", "草": "Grass",
    "廃食用油": "Used cooking oil", "使用済み食用油": "Used cooking oil", "使用済食用油": "Used cooking oil", "廃食油": "Used cooking oil",
    // 出し方・場所（かっこの中によく出ることば）
    "拠点回収": "Drop-off collection", "店頭回収": "In-store collection", "回収ボックス": "Collection box", "小型家電回収ボックス": "Small electronics collection box",
    "集団回収": "Community collection", "資源集団回収": "Community collection", "集団資源回収": "Community collection",
    "有料": "Fee required", "無料": "Free", "申込制": "Application required", "申し込み制": "Application required", "申し込み": "Application required",
    "申込": "Application required", "予約": "Reservation required", "予約制": "Reservation required", "戸別収集": "Door-to-door collection",
    "戸別有料収集": "Paid door-to-door collection", "持ち込み": "Bring it yourself", "自己搬入": "Bring it yourself",
    "資源の日": "Recycling day", "一部の地域": "Some areas", "資源ステーション": "Recycling station", "リサイクルステーション": "Recycling station",
    "A類": "Type A", "B類": "Type B", "AB共通": "Types A and B", "一般ごみ": "General waste",
    "燃やせる（可燃）ごみ": "Burnable waste", "燃やせない（不燃）ごみ": "Non-burnable waste",
    "金属・陶器・ガラスごみ": "Metal, ceramic and glass waste", "陶器・ガラス・金属ごみ": "Ceramic, glass and metal waste",
    "可燃物": "Burnable items", "不燃物": "Non-burnable items", "有害物": "Hazardous items", "排出禁止物": "Prohibited items",
    "電池": "Batteries", "充電式小型家電": "Rechargeable small electronics", "毛布": "Blankets", "落葉": "Fallen leaves",
    "植木ごみ": "Garden waste", "蛍光管類": "Fluorescent lamps", "その他の紙": "Other paper", "プラスチックごみ": "Plastic waste",
    "プラスチック容器": "Plastic containers", "トレー類": "Trays", "トレー": "Trays", "テープ類": "Tapes", "空き缶類": "Empty cans",
    "空カン": "Empty cans", "空ビン": "Empty glass bottles", "筒型乾電池": "Cylindrical dry batteries", "イベント回収": "Event collection",
    "など": "etc.", "等": "etc.", "その他": "Other", "モデル地区": "Model district"
  }
};
