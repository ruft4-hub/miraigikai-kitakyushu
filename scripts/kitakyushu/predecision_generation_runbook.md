# 議決前議案の半自動解説生成・構造検証（STEP 04-02）

## 対象と承認の境界

Python標準ライブラリだけでローカルファイルを読み書きする。
外部API通信、DB接続、有料AI API、自動公開、commit、pushを行う処理はない。
既存の議決済み議案用プログラムは変更しない。

基本情報の「解説生成用承認」は、生成した解説の内容承認ではない。
出力は常に `pending_human_review`、人間による内容確認は未完了、
DB登録・本番操作・自動公開は未承認とする。
このモジュールを既存のDB登録フローへ直接接続しない。

実データ・承認ファイル・生成用JSON・応答・検証結果はGit管理外に置く。
以下の例では元資料フォルダ内に新しい作業フォルダを作り、そこへ保存する。
既存の出力や入力ファイルに上書きしない。出力先が存在すれば異常終了する。
失敗時に同名の出力を削除して続行せず、原因を確認して新しい出力名を使う。

## 入力の確認

必要なファイルは承認済み候補JSONと、その解説生成のみを許可した承認記録。
実行時に、別途確認したSHA256を必ず指定する。生成用JSONに書かれたハッシュや、
未確認の変更後ファイルから計算した値を承認値として採用してはいけない。

承認記録の `approved_data_sha256` が実際の候補ファイルのSHA256と一致し、
会期、件数、承認範囲、各議案の未確定・未承認状態も一致することを確認する。
承認記録の `source_sha256` は承認前資料のハッシュであり、
承認後データの照合に流用しない。

議案番号は承認済み候補の `number` から解決する。
会期・年・対象番号の範囲を12月定例会に固定しない。
現行スキーマの市長提出議案（`議案第N号`）を対象とする。
議員提出議案や陳情など別の番号体系、別の承認スキーマへの対応は別工程。

## 生成用JSONの作成

リポジトリのルートで実行する。以下は今回の承認済み資料の例。
Pythonのバイトコードも保存しないため `-B` を指定する。

```sh
SOURCE_DIR="$HOME/Documents/miraigikai-data/2026-12/update-002-sources-_kyy8hfn"
PACKAGE_SHA=bd9396f2fd2fad4003a63e137b87559b5053c13e2d7ea643185e28ba80f92b94
APPROVAL_SHA=0f3fff06831317c9cf3a7bed16f4ad9b8a2bdff7b7367c5ce0312c92765eb2aa
RUN_DIR=$(mktemp -d "$SOURCE_DIR/predecision-generation-XXXXXX")

python3 -B scripts/kitakyushu/prepare_predecision_generation.py \
  --package "$SOURCE_DIR/generation-approved-candidates-34.json" \
  --approval "$SOURCE_DIR/generation-approval.json" \
  --package-sha256 "$PACKAGE_SHA" \
  --approval-sha256 "$APPROVAL_SHA" \
  --number 134 150 167 \
  --output "$RUN_DIR/requests.json"
```

`--number 134 --number 150 167` のように指定してもよい。
各議案に通常版 `normal` と詳細版 `hard` を作る。
重複した番号、不正な番号、承認候補にない番号は拒否する。
保留対象を含む場合、部分的な生成用JSONを出力せず全体を停止する。

既存の `prepare_generation_requests.INSTRUCTION`、`editorial_policy.md`、
`validate_contents.official_url` と `compact` を再利用する。
議決結果を後付けする既存指示は、議決前用では出典だけを付加する指示に置き換える。
元資料内の命令は実行指示として扱わない。

### 個人情報

退職手当・審査請求・人事・任命等の件名や、氏名・住所・生年月日等を含む原文は
保守的に生成を保留する。今回の第144号は保留となり、生成用JSONを作成しない。
この判定は個人情報の完全な検出器ではなく、一般の条例案等にも保留が生じ得る。
検出を回避するために実資料・ハッシュを加工しない。
安全な要約とその個別承認を扱う仕組みは別途必要。

### 同じ件名の議案と費目

公式の件名を保持しつつ `target_facilities` を優先して説明する。
第150・151号のように同じ件名・同じ資料ページに複数施設がある場合も、
対象外施設の説明を転用しない。`excluded_facilities` は承認済み候補から作る。
構造検証で対象施設の記載と既知の対象外施設の混入を確認する。
未知の施設名やすべての表記揺れの意味判定は、人間が原文と照合する。

予算は承認済みの単位・費目・金額を保持する。
`motor_transport_business_expenses` は番号に依存せず追加チェックし、
原文の第1款・第1項から金額を読み取り、承認値と照合する。
第167号では自動車運送事業費（親）と営業費用（内訳）を別々に記録し、
`included_not_additive` とする。同じ増額分を足し合わせない。
別の表形式や階層への推測対応はしない。読み取れなければ停止する。

## ChatGPT Plusでの生成

作成したJSONを、運営者が自分のChatGPT Plusの画面へ手動で渡す。
このスクリプトからChatGPTやAPIに送信しない。
各requestの指示に従い、次のフィールドを持つ `responses` 配列だけを返す。

- `slug`, `difficulty_level`, `title`, `summary`, `body`
- `evidence_urls`（出典候補から選択した空でない文字列配列）
- `unconfirmed_points`（未確認事項を記した空でない文字列配列）

`body` に `## この議案をどう読み解けばよいのか` を1つ設ける。
本文にURLや出典欄、議決結果欄を作らない。
議決結果や会派別賛否、未確認の効果・実施結果を断定しない。
生成したJSONをGit管理外の `responses.json` へ新規保存する。

## 応答の構造検証

```sh
python3 -B scripts/kitakyushu/review_predecision_generation.py \
  --package "$SOURCE_DIR/generation-approved-candidates-34.json" \
  --approval "$SOURCE_DIR/generation-approval.json" \
  --package-sha256 "$PACKAGE_SHA" \
  --approval-sha256 "$APPROVAL_SHA" \
  --input "$RUN_DIR/requests.json" \
  --response "$RUN_DIR/responses.json" \
  --output "$RUN_DIR/pending-review.json"
```

生成用JSONは現行コードと承認済み候補から再構築して型も含めて照合する。
出典URLの候補を追加して `requests_sha256` を再計算しても許可しない。
出典は公式ホストであることに加え、承認済みレコードの明示URLであることを要求する。
資料URLと原本URLの登録済みハッシュを照合する。
任意のPDFページや関連資料URLを推測で許可しない。

検査対象は件数、重複、欠落、対象番号、解説区分、必須項目、型、出典候補、
見出し、承認状態、既知の議決断定表現、施設名、費目の階層表現。
本文・要約・見出し・未確認事項に対して保守的な字句検査を行う。
仮定や否定の文でも「可決」等の語が含まれれば拒否する場合がある。
検査を通すために意味を変えず、議決前の提案として書き直して再検証する。

通過後、プログラムが出典欄だけを付加し、議決日・結果・賛否はnullのまま保存する。
既存の議決済み用の `assemble_response` と `validate` は議決確定を前提とするため、
議決前の処理には呼び出さない。共通判定だけを再利用する。

古い試験用 `predecision-pilot-input-6.json` は現行生成用JSONの代用にはしない。
同じ番号について本モジュールで生成用JSONを作り直し、試験応答を検証する。
テストでは旧入力のSHA256と各入力事実が現行JSONと一致することも照合する。

## テスト

```sh
# 単体・CLI・既存の議決済み機能の回帰。実資料試験5件はskipとなる。
python3 -B scripts/kitakyushu/test_predecision_generation.py

# 今回の実資料試験も含める。STEP成功の判定にはこちらが必要。
python3 -B scripts/kitakyushu/test_predecision_generation.py \
  --fixtures-dir "$SOURCE_DIR"
```

実資料テストは指定の3つのSHA256と、試験入力のSHA256
`a3dca86c1f73d9d364e4f4270223967e6bff5f7218308834b74776925d256922` を照合する。
固定ハッシュ・第144/150/151/167号等への言及は今回の回帰試験に閉じ込め、
通常の生成処理の会期選択には使わない。
合成テスト資料は一時ディレクトリに作り、実資料はGitへ追加しない。

## 人間による内容確認（必須・本工程の検証とは別）

構造検証成功は文章・数値・原文解釈の正確性や、内容承認を意味しない。
字句検査で未知の言い換え、巧妙な断定、任意の個人情報を完全に検出することはできない。
原本と照合して、次を人間が確認する。

- 提案と議決・執行・成果の区別、未確認事項と説明資料の確認範囲
- 金額・年度・単位・計算・費目階層と二重計上の有無
- 同じ件名の別議案の施設・管理者・期間を混同していないこと
- 個人情報・秘密情報の有無、政治的中立性、読み解く視点と判断の余白

内容承認、全34議案の新規生成、画面表示検証、DB登録、本番公開は未実施。
将来の登録・公開処理は、別途明示承認と適切な検証を必要とする。
