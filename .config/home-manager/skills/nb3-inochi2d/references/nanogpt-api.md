# NanoGPT経由のNano Banana 3

出典: NanoGPTのドキュメント（https://docs.nano-gpt.com/api-reference/image-generation.md 、`/api-reference/endpoint/image-api-generate.md`、OpenAPI仕様）と、`GET /api/v1/images/models` の実際の応答。2026年12月時点。
仕様は変わりうる。パラメータや料金は `nb3 models`（キー不要）で今の値を確認する。

## エンドポイント

- 生成・編集: `POST https://api.nano-gpt.com/api/v1/images`（JSONのみ、同期）
- 認証: `x-api-key: $NANOGPT_API_KEY`（`Authorization: Bearer` も可）
- モデル一覧: `GET /api/v1/images/models`、詳細と料金: `GET /api/v1/images/models/nano-banana-3/endpoints`（どちらも認証不要）
- 環境変数: `NANOGPT_API_KEY`（必須）、`NB3_MODEL`（既定 `nano-banana-3`）、`NANOGPT_BASE_URL`、`NB3_TIMEOUT`（既定600秒）

## リクエスト

```json
{
  "model": "nano-banana-3",
  "prompt": "...",
  "input_references": ["data:image/png;base64,..."],
  "resolution": "2k",
  "aspect_ratio": "3:4",
  "background": "transparent",
  "thinking_level": "high",
  "output_format": "png",
  "n": 1
}
```

`nano-banana-3` の `supported_parameters`（実際の応答より）:

| パラメータ | 値 |
|---|---|
| `resolution` | `1k` / `2k` / `4k` |
| `aspect_ratio` | `auto` `1:1` `2:3` `3:2` `3:4` `4:3` `4:5` `5:4` `9:16` `16:9` `21:9` `1:4` `4:1` `1:8` `8:1` |
| `background` | `auto` / `opaque` / `transparent` |
| `thinking_level` | `minimal` / `high`（Google APIの `medium` はない） |
| `output_format` | `png` / `jpeg` / `webp` |
| `seed` | 整数 |
| `system_prompt` | 文字列 |
| `enable_web_search` | 真偽値（$0.014/回） |
| 入力画像 | 最大14枚。8〜16384px、30MiBまで、png/jpeg/webp |
| 出力 | 1回最大4枚（`n`） |
| `nano_banana_3_mode` | `generate`（既定）/ `layer-decomposition` / `upscale` / `text-to-vector` |

- `input_references` はHTTPS URL・data URL・`{"type":"image_url","image_url":{"url":...}}` のいずれか。`imageDataUrl` などの旧形式と混ぜると `conflicting_image_inputs`。
- **マスク編集（inpainting）は非対応**（`capabilities.inpainting: false`）。
- providerの指定やパラメータの素通しは非対応（`unsupported_provider_options`）。

### レイヤー分解

```json
{
  "model": "nano-banana-3",
  "nano_banana_3_mode": "layer-decomposition",
  "num_layers": 4,
  "resolution": "2k",
  "input_references": ["data:image/png;base64,..."],
  "prompt": "（任意）各層の内容",
  "clientRequestId": "nb3-..."
}
```

- 入力画像は1枚、`num_layers` は3〜6（既定4）、出力はPNG。`nb3 decompose` は `num_layers` を背景込みの総数として扱う（前景の名前＋1）。返ってきた枚数が違えば警告する。
- アカウントにメディアを紐付けていない設定では `clientRequestId`（16〜80文字の英数字・`_`・`-`）か `Idempotency-Key` ヘッダが必須。`nb3` は両方に同じ値を付ける。
- 接続が切れたら同じキーで `GET /api/generate-image/recovery?clientRequestId=<id>` から結果を取り直せる（`nb3 recover`）。

### 続けて編集する（multi-turn）

結果に `data[i].image_edit_details` があれば、次の呼び出しでその画像を `input_references` の先頭に置き、配列をそのまま `image_edit_details` に入れると編集の文脈を引き継げる。`nb3` は使っていない（毎回基準画像を送るほうが位置がぶれにくい）。

## レスポンス

```json
{"created": 1796774400, "data": [{"b64_json": "..."}], "cost": 0.052, "paymentSource": "...", "remainingBalance": 12.3}
```

`data[i]` は `b64_json` か `url`（24時間で失効する署名付きURL）のどちらか。`nb3` は両方を処理し、`cost` と `remainingBalance` を出力の `.json` に残す。
`/api/v1/images` の応答形式はドキュメントに明記されておらず、上はOpenAI互換ルートの仕様に基づく。初回の実行で形が違えば `nb3.py` の `collect()` を直す。

## エラー

```json
{"error": {"message": "...", "type": "invalid_request_error", "code": "missing_model", "parameter": "model"}}
```

| HTTP | 意味 | 対処 |
|---|---|---|
| 401 | キーがない・間違い（`missing_api_key`） | `NANOGPT_API_KEY` を確認。間違ったキーで繰り返すと429になる |
| 402 | 残高不足 | ユーザーにチャージを依頼する |
| 429 | 上限超過（`Retry-After` あり） | 待って再試行（`nb3` は自動で3回まで） |
| 408 / 500 / 503 | 一時的な障害 | 再試行（自動） |
| 400 | パラメータ誤り | `nb3 models` で対応パラメータを確認する |

## 料金（2026年12月の `nb3 models` より）

| 内容 | 料金 |
|---|---|
| 生成・編集 | 実使用量で課金。入力$1.50・思考$7.50・画像出力$30（100万トークンあたり）。見積もりの上限は1k $0.036 / 2k $0.052 / 4k $0.115 |
| レイヤー分解 | 1層あたり 1k $0.04 / 2k $0.06 / 4k $0.12 |
| アップスケール | 2k $0.05 / 4k $0.12 / 8k $0.35 |

## データの扱い

- 画像生成・編集はNanoGPTのZDR（データを保存しない設定）の対象外。プロンプト・入力画像・出力は提供元に保存されうる（モデル説明にも「provider may store generated media indefinitely」とある）。
- 出力にはGoogleのSynthID透かしとC2PAメタデータが付く。
