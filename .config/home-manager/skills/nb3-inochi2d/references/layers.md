# パーツ一覧と抽出

## 命名とrole

ファイル名は `NN_<name>.png`。`NN` が重なり順（小さいほど奥）。`i2d-layers init` は `<name>` からroleを推測し、`layers.json` に書く。
roleは `i2d-rig` がリグを決めるのに使うので、推測が外れたら `layers.json` を手で直す。

| NN | name / role | 内容 | 抽出のポイント |
|---|---|---|---|
| 01 | `back_hair` | 後ろ髪 | 顔・体に隠れた部分を補完。頭頂から毛先まで1枚 |
| 02 | `body` | 体・服・首 | 首を顎の下まで伸ばす。腕を分けるなら `static` で別レイヤー |
| 03 | `neck` | 首（任意） | 体と分けるときだけ |
| 04 | `head_base` | 顔の肌 | 目・眉・口・前髪なし。前髪に隠れた額を補完。耳を含めてよい |
| 05 | `ear_l` / `ear_r` | 耳（任意） | 顔の向きで逆方向に動く |
| 06 | `eye_whites` または `eye_white_l` / `eye_white_r` | 白目 | 瞳なし。瞳の下も途切れず塗る |
| 07 | `irises` または `iris_l` / `iris_r` | 瞳＋ハイライト | 白目の外にはみ出してよい（マスクで切る） |
| 08 | `eyelashes` または `eyelash_l` / `eyelash_r` | 上まつげ・アイライン | 開いた目の線 |
| 09 | `eyes_closed` または `eye_closed_l` / `eye_closed_r` | 閉じ目 | 差分抽出（下記）。通常は非表示 |
| 10 | `eyebrows` または `brow_l` / `brow_r` | 眉 | 前髪より奥。前髪から透けさせるなら前髪の後ろに置く |
| 11 | `nose` | 鼻（任意） | 線だけの鼻は `head_base` に含めてよい |
| 12 | `cheek` | 頬の赤み（任意） | |
| 13 | `mouth_closed` | 閉じた口 | 基準画像の口 |
| 14 | `mouth_open` | 開いた口 | 差分抽出。口の中・歯・舌を含める。通常は非表示 |
| 15 | `side_hair_l` / `side_hair_r` | 横髪・もみあげ | 揺れる |
| 16 | `front_hair` | 前髪 | 最前面。眉や目に被る部分もそのまま |
| 17+ | `sway` | 揺れ物（リボン・ツインテール・アホ毛・帽子の飾り） | 1つずつ別レイヤー。名前に `ribbon` `braid` `tail` `ahoge` `hat` を含めると自動で `sway` になる |
| — | `static` | 動かさないもの | リグ対象外 |

左右に分ける場合、`_l` はキャラクターから見た左（画像の右側）にそろえる。

最小構成（目を左右まとめる）: `back_hair, body, head_base, eye_whites, irises, eyes_closed, eyebrows, mouth_closed, mouth_open, front_hair` ＋揺れ物。
左右のまばたきを分けたいときだけ `_l` / `_r` に分ける。

## 抽出のやり方

### 全面抽出（大きいパーツ）

```bash
nb3 extract --image base.png --aspect 3:4 --out layers/01_back_hair.png \
  --part "back hair (the hair behind the head and shoulders)" \
  --exclude "the face, body, front bangs and accessories" \
  --complete "Complete the parts of the back hair that were hidden behind the head, neck and shoulders."
```

`--part` と `--exclude` で「何を残し、何を消すか」を明示する。揺れ物は自分のレイヤー以外の抽出では `--exclude` に入れて除外する。

### 頭部の切り出し（顔のパーツ）

顔のパーツは小さいので、頭部を切り出して2倍にしてから抽出する。

1. `i2d-layers bbox layers.json` か画像を見て、頭部の箱 `x0,y0,x1,y1`（基準画像のピクセル）を決める。縦横比は3:4に近づける。
2. `i2d-layers crop base.png --box ... --scale 2 --out crops/head.png`
3. `nb3 extract --image crops/head.png ...`（`--aspect` は付けないか切り出しの比率に合わせる）
4. `i2d-layers uncrop crops/<part>.png --base base.png --box ... --out layers/NN_<part>.png`

同じ箱を全ての顔パーツで使う。箱の値は作業メモ（`crops/box.txt` など）に残す。

### 差分抽出（閉じ目・開いた口）

```bash
nb3 edit --image crops/head.png --prompt "Close both eyes gently, as in a relaxed blink." --out crops/head_closed.png
i2d-layers diff crops/head.png crops/head_closed.png --out crops/eyes_closed.png
nb3 edit --image crops/head.png --prompt "Open the mouth as if saying 'ah', showing the inside of the mouth." --out crops/head_open.png
i2d-layers diff crops/head.png crops/head_open.png --out crops/mouth_open.png
```

`diff` は変わった画素だけを残す。他の部分まで変わっていたら（髪の毛先が動いたなど）、`--threshold` を上げるか作り直す。
差分レイヤーは肌ごと切り出されるので、閉じ目は目の周りの肌も含む。これは開いた目を覆うのに都合がよい。

### 下書き用の一括分解

```bash
nb3 decompose --image base.png --out-dir draft \
  --layers "back hair,body,face skin without features,front hair"
```

背景込みで3〜6層（前景の名前は2〜5個）。返ってきた枚数が違うと警告が出るので、ファイル名と中身を見比べる。細かいパーツには向かない。全体の分け方を確かめる下書きとして使う。

## プロンプトのコツ

- 英語で書く。パーツ名は具体的に（`bangs` より `front hair (bangs) covering the forehead`）。
- 「同じキャンバス・座標・画風を維持」は `nb3` が自動で付ける。
- 補完させたい場所を具体的に書く（`the forehead hidden by the bangs`）。
- 輪郭線を残すか消すかを明示する（`keep the outline of the face`）。
- 同じパーツの作り直しは、失敗内容を `--extra` に足す（`The previous result included the ribbon; remove it.`）。

## チェックリスト

| 症状 | 原因 | 対処 |
|---|---|---|
| `OPAQUE` 警告、背景が残る | 透過されずに返った（約5%） | `i2d-layers fix-alpha`。直らなければ作り直す |
| 位置・大きさがずれる | NB3が構図を変えた / サイズ違い | `fit` 後も `compose` で穴やはみ出しが出るなら作り直す |
| `holes` が多い | パーツの取りこぼし | `diff.png` の緑の場所を担当するレイヤーを作り直す |
| 白目に瞳の跡が残る | 白目が瞳の形に抜けている | `--complete "Fill the sclera fully under where the iris was."` |
| 顔を動かすと額に穴 | `head_base` の額が補完されていない | `head_base` を作り直す |
| 首の付け根に隙間 | 体の首が短い | `body` に `--extra "Extend the neck upward under the chin."` |
| 閉じ目の周りに色の段差 | `diff` が肌の色まで拾った | `--threshold` を上げる、`--feather` を大きくする |
| 揺れ物が別レイヤーにも入る | 除外指示がない | 他のレイヤーの `--exclude` に揺れ物を入れて作り直す |
| 画風・色が変わる | 抽出時に描き直された | `--thinking high` を確認し、作り直す。顔の肌は厳密な色合わせを要求しない（上のレイヤーの跡が残りやすい） |
