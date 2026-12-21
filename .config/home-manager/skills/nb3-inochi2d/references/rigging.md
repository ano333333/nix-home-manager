# リグ付け（inochi-cli）

inochi-cliはInochi Creator 0.8.6の操作をCLIで行う。対象は0.8系の `.inx` / `.inp` だけ（0.9系のINP2は非対応）。
ここの書き方は実際に動かして確かめたもの。

## i2d-rig の基本リグ

| パラメータ | 種類 | 中身 | 調整オプション |
|---|---|---|---|
| `Head:: Yaw-Pitch` | 2D | 顔のパーツを奥行きに応じて平行移動する（前髪が一番動き、後ろ髪は逆に動く） | `--yaw-px` `--pitch-px` |
| `Head:: Roll` | 1D | 頭のパーツを首の点を中心に回転（メッシュ変形） | `--roll`（ラジアン） |
| `Eye:: Blink`（または `Eye:: Left:: Blink` / `Eye:: Right:: Blink`） | 1D 0..1 | 0.6で開いた目を縦に潰し、1で開いた目を消して閉じ目を出す | — |
| `Eye:: Gaze` | 2D | 瞳を平行移動し、白目でマスクする | `--gaze-px` |
| `Mouth:: Open` | 1D 0..1 | 0.3で閉じた口を消し、開いた口を潰した状態で出し、1で元の大きさにする（開いた口がなければ閉じた口を縦に伸ばす） | — |
| `Breath` | 1D 0..1 | 体を下端を中心にわずかに伸ばす。sineのautomationで自動で動く | — |
| `Hair:: <名前>` / `Sway:: <名前>` | 2D | パーツの上端を中心にX方向へ回転し、SimplePhysicsで揺らす | `--sway` `--no-physics` |

メッシュ: 大きいパーツは輪郭に沿った自動メッシュ（contour）、目・眉・口などの小さいパーツは格子メッシュ（grid）。
contourはメッシュの外側のテクスチャを切り落とすので、小さいパーツや、1枚に複数の線がある眉では欠けてしまう。そのためgridにしている。

生成後は必ず次で確認する:

```bash
inochi rigged.inx render grid --param "Head:: Yaw-Pitch" --values=-1,0,1 -o yaw.png
for p in "Head:: Roll=1" "Eye:: Blink=0.6" "Eye:: Blink=1" "Eye:: Gaze=1,1" "Mouth:: Open=0.3" "Mouth:: Open=1"; do
  inochi rigged.inx render --param "$p" -o "pose_$(echo "$p" | tr -cd 'A-Za-z0-9').png"
done
```

## inochi-cli の書き方

- 形式: `inochi MODEL GROUP ACTION --option=value -o OUT.inx`。新規作成は `MODEL` に `new` を指定する。
- まとめて編集: `inochi MODEL batch edits.json -o OUT.inx`。`[{"command":"group action","options":{...}}]` の配列。途中で失敗すると何も保存されず、失敗した操作の番号（0始まり）が表示される。
- オプションの値は文字列で書く（`"min":"-1,-1"`、`"vec2":true`）。
- ノードとパラメータは名前・フルパス・UUIDで指定する。名前は大文字と小文字を区別する。
- 調べる: `node list` / `node get --node N --json` / `param list` / `param get --param P --json` / `mesh get --node N --json` / `binding list --param P`。

### 座標

- 既定はノードのローカル座標（ピクセル）。`"space":"world"` でモデル座標になる。
- PSDを既定の位置でimportした場合、**ワールド座標 = キャンバスのピクセル座標 − キャンバス中心**（x右、y下）。`i2d-layers bbox layers.json` がこの座標で箱・中心・上端を出す。
- 角度はラジアン。

### パラメータとキー

- `param add --name N --min=-1 --max=1 --defaults=0`（2Dは `--vec2 --min=-1,-1 --max=1,1 --defaults=0,0`）。
- -1..1のパラメータには最初から-1・0・1の軸点がある（0..1なら0と1）。途中の値にキーを置くときは先に `param axis-add --param P --axis 0 --value 0.6`（`axis` は0がX、1がY）。既にある軸点を追加するとエラーになる。
- `--at` は**パラメータの値**で指定する（1Dは `1`、2Dは `1,0`）。軸点がない値はエラー。
- スカラー値（位置・回転・不透明度）: `binding add --param P --node N --property transform.t.x` の後で `key set ... --property transform.t.x --at 1,0 --value 25`。
  - 使えるプロパティ: `transform.t.x/y/z`、`transform.r.x/y/z`、`transform.s.x/y`、`zSort`、Partの `opacity`、`tint.r/g/b`、`screenTint.r/g/b`、`emissionStrength`。
- メッシュ変形: `mesh transform --node N --param P --at 1,0 [--move=dx,dy | --scale=sx,sy | --angle=rad] --center=x,y --space world`。bindingは自動で作られる。
  - 選択した頂点だけ動かすなら `--vertices=1,2,3`。頂点番号は `mesh get` や `mesh select --rect` で調べる。
  - 頂点ごとの移動量を直接渡すなら `key set --property deform --offsets=@offsets.json`（頂点ごとに `[dx,dy]`）。
- **キーを置かなかった軸点は補間・外挿される**。0..1で0.3にだけキーを置くと1でも同じ変形が続く。変形しない点は `key reset --param P --node N --property deform --at 1` で明示する（deformのbindingが先に必要なので、`mesh transform` の後に置く）。
- 左右対称: `param pair-auto`、`key mirror`、`param autofill` がある（Creatorの機能と同じ）。

### マスク

`mask add --node 瞳 --source 白目 --mode Mask`（`Mask` か `DodgeMask`）。瞳を白目の形で切る。

### 物理

```json
{"command":"node add","options":{"type":"SimplePhysics","name":"Physics:: Front Hair","parent":"head_base"}},
{"command":"physics map","options":{"node":"Physics:: Front Hair","param":"Hair:: Front Hair"}},
{"command":"physics set","options":{"node":"Physics:: Front Hair","model":"Pendulum","mapping":"AngleLength",
  "length":"80","frequency":"1.4","angle-damping":"0.6","length-damping":"0.6","output-scale":"1,1"}}
```

- `model`: `Pendulum` / `SpringPendulum`。`mapping`: `AngleLength` / `XY` / `LengthAngle` / `YX`。
- 物理ノードは揺れの元になる位置に置き、頭と一緒に動くノード（`head_base`）の子にする。
- 揺れの強さは、パラメータ側のキー（回転角）と `output-scale` で調整する。
- 全体の重力などは `physics set --gravity` / `--pixels-per-meter`（ノード指定なし）。

### 自動で動かす（automation）

`automation add --name Breathing --type sine` → `automation bind --name Breathing --param Breath --axis 0 --range 0,1` → `automation set --name Breathing --speed 0.25`。

### アニメーション

`animation add --name idle --length 120 --fps 30` → `animation lane-add --name idle --param "Head:: Roll" --axis 0` → `animation key-set --name idle --param "Head:: Roll" --axis 0 --frame 0 --value 0`。

### レンダリング

- `render -o x.png`: 透過PNGと、姿勢・範囲・座標変換を記録した `x.json` を出す。
- `--param "NAME=値"`（2Dは `NAME=x,y`）で姿勢を指定する。`render grid --param 2D --values=-1,0,1` は9姿勢を同じカメラで並べる（1Dのパラメータには使えない）。
- `--focus NODE` は拡大、`--isolate NODE` はそのノードだけ、`--mesh --vertices` はメッシュの線と頂点を描く。
- ディスプレイがない環境ではXvfbが使われる。`--software` でMesaのソフトウェア描画になる。

## よくあるエラー

| エラー | 原因 |
|---|---|
| `Key not on axis points; use param axis-add first` | `--at` の値に軸点がない。`param axis-add` する |
| `Axis point already exists` | 既定の軸点（-1/0/1など）を追加しようとした |
| `Unexpected 'x' when converting ... uint` | `axis` に `x` を渡した。`0` / `1` で指定する |
| `Binding not found` | `key reset` / `key set` の前にbindingがない。`binding add` か `mesh transform` を先に実行する |
| `Automesh mode must be grid or contour` | `mode` の綴り（`contours` ではなく `contour`） |
| `Grid requires 2D parameter` | 1Dパラメータに `render grid` を使った。`render --param` を値ごとに実行する |

## Inochi Sessionで使う

1. `inochi rigged.inx export inp -o model.inp`
2. `inochi-session` を起動し、`model.inp` を画面にドラッグする。
3. 顔トラッキング（VTubeStudioのスマホアプリやOpenSeeFaceなど）を設定し、パラメータごとにトラッキングの値を割り当てる。
   - `Head:: Yaw-Pitch` ← head yaw / pitch、`Head:: Roll` ← head roll
   - `Eye:: Blink`（左右別なら各目）← eye blink、`Eye:: Gaze` ← eye gaze
   - `Mouth:: Open` ← mouth open（音声で口パクさせることもできる）
   - `Breath` と物理はSession側で自動で動く
