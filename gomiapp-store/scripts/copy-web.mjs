// アプリの中身（../gomiappV3.1）を www/ に写す。ストアのアプリには www/ の中身が入る。
// 写さないもの：tools/（データを作る道具）、sw.js（オフライン用のしくみ。ストアのアプリでは使わない）、ADS.md・SERVER.md（手順書）
// 使い方：npm run copy（npm run sync・android・ios でも先に動く）
// --ads-test を付けると、広告のためしの版にする（Google のテスト広告がどの自治体でも出る。npm run android:adtest）。
//   ストアに出すときは、付けずに作り直す（npm run android か npm run sync）。
import { cpSync, rmSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(dirname(fileURLToPath(import.meta.url)));
const SRC = join(here, "..", "gomiappV3.1");
const DEST = join(here, "www");
const SKIP = ["tools", "sw.js", "ADS.md", "SERVER.md"];

if (!existsSync(join(SRC, "index.html"))) {
  console.error("アプリの中身が見つかりません：" + SRC);
  process.exit(1);
}
rmSync(DEST, { recursive: true, force: true });
cpSync(SRC, DEST, {
  recursive: true,
  filter: (p) => {
    const top = relative(SRC, p).split(sep)[0];
    return !SKIP.includes(top);
  },
});
console.log(`写しました：${SRC} → ${DEST}`);
if (process.argv.includes("--ads-test")) {
  const html = join(DEST, "index.html");
  const tag = '<script src="data/ads.js"></script>';
  const text = readFileSync(html, "utf8");
  if (!text.includes(tag)) {
    console.error("index.html に広告の設定の読み込みが見つかりません");
    process.exit(1);
  }
  writeFileSync(html, text.replace(tag, tag + "\n<script>window.GOMI_ADS_TEST = true;</script>"));
  console.log("広告のためしの版にしました（Google のテスト広告が出ます。ストアに出すときは npm run android で作り直す）");
}
