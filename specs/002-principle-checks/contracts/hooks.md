# Contract: Claude Code hooks の入出力

**Feature**: [../spec.md](../spec.md) | 根拠: [../research.md](../research.md) R2〜R6

hook スクリプトが受け取る入力と返す出力を定める。テスト(`.claude/hooks/tests/`)はこの契約に
沿って書く。入出力の JSON の仕様は Claude Code の Hooks reference に従う。

## 設定(`.claude/settings.json`)

| イベント | matcher | スクリプト | 失敗時 |
|----------|---------|------------|--------|
| PreToolUse | `Bash` | `.claude/hooks/guard_bash.py` | `onFailure: "block"` |
| PreToolUse | `Skill` | `.claude/hooks/speckit_gate.py` | 既定(エラー表示して続行) |
| UserPromptExpansion | `speckit-specify\|speckit-plan` | `.claude/hooks/speckit_gate.py` | 既定 |

あわせて `permissions.ask` に、research R2 の操作の代表的な書き方を登録する
(例: `Bash(git push --force *)`、`Bash(git push -f *)`、`Bash(git branch -D *)`、`Bash(gh pr merge *)`、
`Bash(rm -rf *)`、`Bash(git reset --hard *)`、`Bash(git clean -f*)`)。

## guard_bash.py

**入力**(標準入力、JSON): `cwd`、`tool_name`(`Bash`)、`tool_input.command`。

**コマンドの解析**:

- `&&`、`||`、`;`、`|`、`&`、改行で部分コマンドに分割し、それぞれを判定する。
- 先頭の `timeout` / `time` / `nice` / `nohup` / `env VAR=...` / `sudo` などの前置きは読み飛ばす。
- `git` は `-C <dir>`、`-c <k=v>` などの全体オプションを読み飛ばしてサブコマンドを特定する。
  `-C` があれば、そのディレクトリを判定に使う。
- hook はコマンド行全体の実行前に動くため、同じ行の中でコミットより前にある `git switch` / `git checkout`
  (移動先のブランチ)と `git add`(追加される変更。`-u` 以外は未追跡の新規ファイルも含む)を予測して、
  `main-commit` と `secret` の判定に使う(T036、quickstart 2-10 の注記への対応)。

**出力**(判定の優先順位: `irreversible` → `secret` → `main-commit`。複数該当時は最も強い動作を返す):

| 判定 | 終了コード | 標準出力の JSON |
|------|------------|-----------------|
| `irreversible` に該当 | 0 | `hookSpecificOutput.permissionDecision: "ask"`、`permissionDecisionReason`: 操作の種類・理由・確認後の注意 |
| `secret` に該当(外し方の指定なし) | 0 | `permissionDecision: "deny"`、`permissionDecisionReason`: ファイル・行・種類・対処方法・外し方(値は含めない) |
| `main-commit` に該当 | 0 | `permissionDecision` なし。`systemMessage` と `hookSpecificOutput.additionalContext` に警告と作業ブランチの作り方 |
| いずれにも該当しない | 0 | 出力なし |
| 内部エラー(git が使えない等) | 0 | `systemMessage` に「チェックを実行できなかった」旨と理由(`secret` は判定できないため `ask` を返す) |

**`secret` の外し方**: コミットメッセージ(`-m` / `--message` / `-F` のファイル / HEREDOC)に
`Secret-Check-Skip: <理由>` の行がある場合は `deny` しない。理由が空なら外せない。

## speckit_gate.py

**入力**: PreToolUse(`tool_name: "Skill"`)または UserPromptExpansion の JSON。コマンド名は、
入力 JSON に含まれる文字列値から `speckit-specify` / `speckit-plan`(`speckit.plan` 形式を含む)を探して
特定する(フィールド名に依存しない。research R5)。該当しなければ何もしない。

**出力**:

| 場面 | 出力 |
|------|------|
| `speckit-specify`、既定ブランチ上 | `additionalContext`: Issue 番号を確認すること(分からなければブランチも仕様も作らずに運用者に尋ねる)、命名規則(`<NNN>-<short-name>`)、`GIT_BRANCH_NAME` と `SPECIFY_FEATURE_DIRECTORY` の指定方法、同名ブランチがすでにある場合は作らずに運用者に「既存ブランチに切り替える(拡張の `--allow-existing-branch`)か別名にするか」を確認すること。未コミットの変更がある場合は、その件数と、ブランチを作る前に扱い(コミット・退避・そのまま持ち込む)を運用者に確認することを加える |
| `speckit-specify`、命名規則どおりの作業ブランチ上 | `additionalContext`: 現在のブランチをそのまま使うこと。git 拡張の `before_specify` hook(`speckit.git.feature`)で新しいブランチを作らず、`GIT_BRANCH_NAME=<現在のブランチ>` と既存ブランチの許可(`--allow-existing-branch`)で実行するか、実行を省略して理由を運用者に伝えること。`SPECIFY_FEATURE_DIRECTORY=specs/<現在のブランチ>` を指定すること(具体的な渡し方は quickstart 手順 0 の結果で確定する) |
| `speckit-specify`、命名規則に合わない作業ブランチ上 | `additionalContext`: 命名規則に合わない旨と、続行するか(続行する場合は上の行と同じく現在のブランチを使う)、命名規則どおりのブランチを作るかを運用者に確認するよう促す |
| `speckit-plan`、未解決の不明点あり | `systemMessage` と `additionalContext`: 仕様ファイル、行番号、`/speckit-clarify` で解消すること、続行する場合の記録先 |
| `speckit-plan`、不明点なし | 出力なし |
| `speckit-plan`、対象機能を特定できない | `systemMessage`: 対象機能を特定できず確認できなかった旨 |

いずれも止めない(`permissionDecision` を返さない、`decision: "block"` を返さない)。

**不明点の数え方**: Markdown のコードブロック(```` ``` ```` で囲んだ範囲)と、インラインコード(`` ` `` で
囲んだ範囲)を取り除いた本文に `[NEEDS CLARIFICATION` があれば、未解決として数える。
