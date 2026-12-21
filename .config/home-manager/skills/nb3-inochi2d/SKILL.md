---
name: nb3-inochi2d
description: >
  Nano Banana 3（NanoGPT経由、モデルID nano-banana-3）でキャラクターイラストをパーツ分解し、inochi-cliでInochi2Dモデル（.inx/.inp）を作る。
  基準画像の作成、パーツ分解と隠れた部分の補完、レイヤーの検証、PSD化、自動メッシュ、パラメータ・キーフォーム・物理の設定、
  レンダリングでの確認、.inp書き出しまでをCLIだけで行う。
  「Live2Dモデルを作って」「VTuberモデル」「Inochi2D」「立ち絵を動かしたい」「パーツ分け」「Nano Bananaでレイヤー分解」
  「.inx」「.inp」「inochi」などの依頼で使う。Live2D Cubism（.moc3）は作れないので、その場合はInochi2Dで作ることを提案する。
---

# NB3 → Inochi2D

1枚のキャラクターイラストから、Inochi Sessionで動かせる `.inp` を作る。人間のGUI作業は最終確認だけにする。

```
基準画像 ─▶ パーツ抽出(NB3) ─▶ 検証・修正 ─▶ PSD ─▶ inochi import ─▶ リグ(batch) ─▶ render確認 ─▶ export inp
 nb3         nb3 extract/edit   i2d-layers     i2d-layers  inochi          i2d-rig+inochi  inochi render  inochi
```

## 使うコマンド

Home Managerで導入済み（`packages/inochi-cli.nix`、`packages/nb3-inochi2d.nix`）。

| コマンド | 役割 |
|---|---|
| `nb3` | NanoGPT経由のNB3クライアント。`generate` / `extract` / `edit` / `decompose` / `recover` / `models`。`--dry-run`でリクエストだけ表示 |
| `i2d-layers` | `init` / `fit` / `fix-alpha` / `clean` / `crop` / `uncrop` / `diff` / `compose` / `bbox` / `psd` |
| `i2d-rig` | `layers.json`からinochi-cliのbatch JSON（基本リグ）を生成 |
| `inochi` | inochi-cli（Inochi Creator 0.8.6相当の操作をCLIで行う） |
| `inochi-creator` / `inochi-session` | GUI。最終確認と配信用 |

各コマンドの詳細は `--help`。inochi-cliは `inochi capabilities --json` でコマンド一覧とbatchスキーマが出る。
コマンドが見つからない場合は、スクリプトを直接実行する: `python3 ~/.claude/skills/nb3-inochi2d/scripts/<name>.py`（Pillow・numpy・scipy・psd-toolsが必要）。

## 始める前に

1. `NANOGPT_API_KEY` が設定されているか確認する。未設定ならユーザーに設定を依頼する（キーを会話に貼らせない）。NanoGPTの残高が必要。
   `nb3 models` でNanoGPTが今サポートしているパラメータと料金を確認できる（キー不要）。
2. 作業ディレクトリを決め、次の構成にする。
   ```
   work/
     src/        ユーザーの元画像
     base.png    基準画像（全パーツの座標の基準）
     crops/      顔まわりの拡大作業用
     layers/     NN_<name>.png（全てキャンバスと同サイズのRGBA）
     layers.json マニフェスト
   ```
3. 費用の目安を伝える。NanoGPTの見積もりで2K 1枚あたり約$0.05（実使用量で課金、レイヤー分解は1層$0.06）。1キャラで12〜20回呼ぶので$0.6〜1.2程度。作り直しで増える。各呼び出しの実費は出力の `.json` の `cost` に残る。
4. 元画像と生成物はNanoGPTと提供元（Google）に保存されうる（ZDRの対象外）。未公開のキャラクターなどはユーザーに確認する。

## 手順

### 1. 基準画像を作る

正面・左右対称・無表情（目を開き口を閉じる）・明るい単色背景・余白あり・3:4・2K。全てのパーツ抽出でこの1枚を参照する。

- 元画像がこの条件を満たすなら、背景だけ整えて使う。
- 斜め向き・ポーズ付き・背景ありなら正面化する:
  ```bash
  nb3 generate --ref src/orig.png --aspect 3:4 --out base.png \
    --prompt "Redraw the character in the reference image facing the viewer: front view, upper body, symmetrical neutral pose, eyes open, mouth closed, arms down, same outfit, colors and art style, on a flat light grey background with generous margins."
  ```
  `edit` は「キャンバスと座標を維持」という指示を自動で付け足すので、構図を変える正面化には `generate --ref` を使う。背景を整えるだけなら `edit` でよい。
- 作った基準画像はユーザーに見せて確認をとる。以降の全工程がこれに依存する。

### 2. パーツを抽出する

パーツ一覧と命名は [references/layers.md](references/layers.md)。最小構成は12層（後ろ髪・体・顔・白目・瞳・閉じ目・眉・口閉じ・口開き・前髪＋揺れ物）。

- **大きいパーツ**（後ろ髪・体・顔・前髪・揺れ物）は基準画像から全面で1枚ずつ抽出する:
  ```bash
  nb3 extract --image base.png --aspect 3:4 --out layers/16_front_hair.png \
    --part "front hair (bangs) only" --exclude "the face, eyes, back hair and the ribbon"
  ```
  「顔（head_base）」は目・眉・口・前髪を除いて肌だけにし、前髪に隠れていた額を補完させる。
  「後ろ髪」は顔と体に隠れていた部分を補完させる。「体」は首を上に伸ばしておく（首の付け根の隙間防止）。
- **顔のパーツ**（目・眉・口）は頭部を切り出して拡大してから抽出し、元の座標に戻す:
  ```bash
  i2d-layers crop base.png --box 380,300,820,760 --scale 2 --out crops/head.png
  nb3 extract --image crops/head.png --part "both eye whites (sclera) only, without irises" --out crops/eye_whites.png
  i2d-layers uncrop crops/eye_whites.png --base base.png --box 380,300,820,760 --out layers/06_eye_whites.png
  ```
  白目は瞳の下まで途切れずに塗りつぶさせる（瞳を動かしたときに穴が出ないように）。
- **差分パーツ**（閉じ目・開いた口）は頭部の切り出しを局所編集し、変わった部分だけ取り出す:
  ```bash
  nb3 edit --image crops/head.png --prompt "Close both eyes gently." --out crops/head_closed.png
  i2d-layers diff crops/head.png crops/head_closed.png --out crops/eyes_closed.png
  i2d-layers uncrop crops/eyes_closed.png --base base.png --box 380,300,820,760 --out layers/09_eyes_closed.png
  ```
- `decompose` は1回で背景込み3〜6層を返す（前景の名前は2〜5個）。パーツが少ない絵の下書きには速いが、細かいパーツは `extract` のほうが安定する。接続が切れたら表示された `clientRequestId` で `nb3 recover` する。
- NanoGPTのNB3はマスク編集（inpainting）に対応していない。部分的な編集は「切り出し → `edit` → `i2d-layers diff`」で行う。
- 独立した呼び出しは並列に実行してよい（1回約30秒）。

### 3. 検証して直す

```bash
for f in layers/*.png; do i2d-layers fit "$f" --base base.png; i2d-layers fix-alpha "$f"; i2d-layers clean "$f"; done
i2d-layers init layers --base base.png --out layers.json   # roleを確認・修正する
i2d-layers compose layers.json --out composite.png --diff diff.png
```

- `compose` は通常状態（閉じ目・開いた口を除く）で重ね直して基準画像と比べる。`holes`（基準にあるのにレイヤーにない）が1%を超える、`p95 err` が大きい、`EMPTY` / `OPAQUE` 警告が出る、のいずれかなら該当レイヤーを作り直す。
- `composite.png` と `diff.png` は必ず画像として見る。赤は色ずれ、緑は穴、青ははみ出し。
- よくある失敗と直し方は [references/layers.md](references/layers.md) の「チェックリスト」。壊れたレイヤーだけ作り直す。
- **NB3の出力サイズが基準と違うことがある**。`fit` で揃えないと位置がずれる。縦横比が違う警告が出たら作り直す。

### 4. Inochi2Dに読み込む

```bash
i2d-layers psd layers.json --out model.psd
inochi new project import --file=model.psd -o model.inx
inochi model.inx node list
```

画像フォルダを直接importすると重なり順が崩れるので、必ずPSDを経由する。
`layers.json` に `group` を書いて `i2d-layers psd --groups` で出し、`project import --keep-structure` で読み込むと、グループがノードとして残る。`i2d-rig` はどちらでも使える。

### 5. リグを付ける

```bash
i2d-rig layers.json --out rig.json --name "<キャラ名>"
inochi model.inx batch rig.json -o rigged.inx
```

`i2d-rig` が作る基本リグ: 顔の向き（視差）・首傾げ・まばたき・視線・口パク・呼吸・髪と揺れ物の物理。
内容と調整方法、inochi-cliの書き方は [references/rigging.md](references/rigging.md)。

### 6. レンダリングで確認して調整する

```bash
inochi rigged.inx render grid --param "Head:: Yaw-Pitch" --values=-1,0,1 -o check_yaw.png
inochi rigged.inx render --param "Eye:: Blink=1" -o check_blink.png
inochi rigged.inx render --param "Mouth:: Open=1" -o check_mouth.png
```

- 画像は必ず自分で見る。破綻（穴・はみ出し・パーツの離れ・不自然な変形）があれば `i2d-rig` のオプションを変えて作り直すか、batchを追加で当てる。
- 1回の修正は小さなbatchにして、適用→レンダリング→確認を繰り返す。
- ユーザーには確認用のグリッド画像を見せる。

### 7. 書き出す

```bash
inochi rigged.inx project check
inochi rigged.inx export inp -o <name>.inp
```

`.inx` は編集用、`.inp` はInochi Session用。Inochi Sessionでの顔トラッキングの割り当ては [references/rigging.md](references/rigging.md) の最後。

## 守ること

- 全パーツを同じ基準画像・同じキャンバスサイズで作る。座標がずれたレイヤーは使わない。
- 生成画像は確認せずに次の工程へ進めない。`compose` の数値と画像の両方を見る。
- inochi-cliの編集は必ず `-o` で別ファイルに出す。`--in-place` は使わない。
- 既存キャラクターや他人の作品を元にする場合は、権利をユーザーに確認する。
- NB3の出力にはSynthIDの透かしとC2PAメタデータが付く。
- Live2D Cubism（.moc3）は出力できない。Cubismが必要なら、手順4の `model.psd` をCubism Editorに読み込む方法を案内する。

## 参照

- [references/layers.md](references/layers.md): パーツ一覧・命名・role・抽出プロンプト・チェックリスト
- [references/rigging.md](references/rigging.md): 基本リグの中身、inochi-cliの書き方と注意点、物理、Inochi Session
- [references/nanogpt-api.md](references/nanogpt-api.md): NanoGPT Image APIでのNB3のリクエスト・レスポンス・料金・制限
