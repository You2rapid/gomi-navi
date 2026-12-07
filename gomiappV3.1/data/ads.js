// 広告の設定（ブラウザ版は AdSense、ストアのアプリは AdMob）。くわしくは gomiappV3.1/ADS.md
// ・広告を出すと商用利用になる。市の許可がそろった自治体（管理アプリの商用利用が「入れられる」）だけを munis に入れる。
// ・on が false のあいだは、どの自治体にも出さない（いまは準備だけ）。
// ・ためしに見るとき：ブラウザ版は URL の最後に ?ads=test を付けて開く（ためしの枠が出る。?ads=off で消える）。
//   ストアのアプリは gomiapp-store で npm run android:adtest（Google のテスト広告が出る）。
window.GOMI_ADS = {
  "on": false,
  "munis": [],
  "adsense": {"client": "", "slot": ""},
  "admob": {"android": "", "ios": ""}
};
