# Research: 原則を守るための自動チェック

**Feature**: [spec.md](spec.md) | **Date**: 2026-11-30

各項目は「決定」「理由」「検討した代替案」の形式で記録する(憲章 VII の決定記録を兼ねる)。
記述は、事実(出典あり)・推論・仮定を区別する(憲章 III)。

## 調査に使った出典

- [S1] Claude Code Hooks reference: https://code.claude.com/docs/en/hooks.md
- [S2] Claude Code Permissions(Wildcard patterns、What a Bash rule doesn't match、Extend permissions with hooks、
  Project allow rules and workspace trust): https://code.claude.com/docs/en/permissions.md
- [S3] Claude Code Permission modes: https://code.claude.com/docs/en/permission-modes.md
- [S4] Spec Kit git 拡張 v1.0.1(`specify extension add git` を作業用の一時コピーに導入して確認。
  `extension.yml`、`git-config.yml`、`speckit-git-feature` / `speckit-git-validate` の SKILL.md、
  `create_new_feature_branch.py`)。2026-11-30 時点、Spec Kit CLI 1.2.6.dev0、Claude Code 2.1.332
- [S5] GitHub REST API でこのリポジトリの設定を確認した結果(`gh api repos/nananastuinfo-gif/default_aidd`)

## R1. 作業ブランチの自動作成(FR-001〜004、改善提案 #8)

**決定**: Spec Kit の git 拡張(`specify extension add git`)を導入する。ブランチ名は
`<Issue 番号を 3 桁にゼロ埋め>-<短い名前>`(例: Issue #11 → `011-principle-checks`)とし、
`/speckit-specify` の実行時に拡張が受け付ける `GIT_BRANCH_NAME` で渡す。仕様のディレクトリ名も
ブランチ名と同じにする(`SPECIFY_FEATURE_DIRECTORY=specs/<ブランチ名>`)。Issue 番号の確認と
この命名規則は、R5 の hook が `/speckit-specify` の開始時に Claude Code へ伝える。

**理由**:

- 事実 [S4]: 拡張を導入すると `.specify/extensions.yml` に `before_specify` の必須 hook
  (`speckit.git.feature`、`optional: false`)が登録され、`/speckit-specify` の冒頭でブランチが作成・
  切り替えられる。`/speckit-specify` の手順書も、利用者が `GIT_BRANCH_NAME` を指定した場合は
  そのまま渡すと定めている。
- 事実 [S4]: `speckit-git-validate` はブランチ名の末尾の区切りが `[0-9]{3,}-` で始まることを求める。
  Issue 番号をそのまま使う `11-...` は検証に通らないため、3 桁にゼロ埋めする。
- 事実 [S4]: 同名ブランチの存在、Git のない環境(警告して省略)の扱いが実装済みで、Spec Kit 本体と
  一緒に保守される。独自に書くより保守の手間が少ない(憲章 IV)。
- 推論: ブランチ名と仕様ディレクトリ名を揃えると、`speckit-git-validate` が仕様ディレクトリを
  見つけられ、Issue・ブランチ・仕様の三者を番号で辿れる(FR-003)。既存の `001`(Issue #3)、
  `002`(Issue #11)は命名規則の制定前のものとして残す。

**検討した代替案**:

- 独自の hook でブランチを作成する: 同名ブランチや Git のない環境の扱いを自前で書く必要があり、
  Spec Kit の更新にも追従できない。不採用。
- 拡張の連番(`--number` を渡さない既定の動作)をそのまま使う: Issue 番号と対応しないため #8 の
  要件を満たさない。不採用。
- `--number <Issue 番号>` で渡す: 結果は同じ名前になるが、拡張の手順書が「`--number` を渡さない」と
  明記しており、手順書どおりの経路である `GIT_BRANCH_NAME` を選ぶ。

**補足(拡張に付属する hook の扱い)**: 拡張は各コマンドの前後に、任意の自動コミット hook
(`speckit.git.commit`、`optional: true`)も登録する。コミットメッセージを変更の意図が分かる形で
手書きする運用(憲章 VII)と合わないうえ、毎回案内が表示されて煩雑なため、`.specify/extensions.yml` で
`enabled: false` にする。`before_constitution` の `speckit.git.initialize` は既存リポジトリでは何もしないため
そのまま残す。

## R2. 取り消しが困難な操作の確認(FR-005、FR-006)

**決定**: Bash の PreToolUse hook(`.claude/hooks/guard_bash.py`)でコマンドを解析し、対象の操作なら
`permissionDecision: "ask"` を返して運用者に確認を求める。あわせて、代表的な書き方を
`.claude/settings.json` の `permissions.ask` にも登録し、hook が働かない状況への備えとする。

対象(FR-005 の具体化):

| 区分 | 対象とするコマンドの形 |
|------|------------------------|
| force push | `git push` に `--force` / `-f` / `--force-with-lease` / `--force-if-includes` / `+` 付きの refspec |
| ブランチの削除 | `git branch -d` / `-D` / `--delete`、`git push --delete` / `-d`、`git push <remote> :<branch>` |
| PR のマージ | `gh pr merge` |
| 再帰的な削除 | `rm` に `-r` / `-R` / `--recursive`(`-rf` などの結合形を含む) |
| 作業内容の破棄 | `git reset --hard`、`git clean` の `-f`、`git checkout -- <path>` / `git checkout .`、`git restore`(`--staged` のみの場合を除く)、`git stash drop` / `git stash clear` |

**理由**:

- 事実 [S2]: Bash の permissions ルールは先頭一致で、`Bash(git push --force *)` は
  `git push origin --force` や `git push -f`、`git -C . push` に一致しない。ドキュメントは、
  ルールはセキュリティ境界ではなく、コマンド全体を検査するなら PreToolUse hook を使うよう勧めている。
- 事実 [S1]: hook が `permissionDecision: "ask"` を返すと確認が求められ、理由
  (`permissionDecisionReason`)は確認画面で運用者に表示される。
- 事実 [S3]: settings の `ask` ルールは bypassPermissions や auto mode でも確認を求め、auto mode の
  分類器も上書きできない。一方、hook の `"ask"` が bypassPermissions で確認を求めるかは明記がない。
  このため、代表的な書き方は `ask` ルールにも登録して二重にする。
- 事実 [S2]: `&&`、`;`、`|`、改行などでつないだ複合コマンドでは、`ask` ルールはいずれかの部分に
  一致すれば働く。hook 側も同じ区切りで分割して判定する。

**検討した代替案**:

- `permissions.ask` だけで実現する: 上記のとおり、フラグの順序や `-C` に弱く、FR-005 を満たせない。不採用。
- hook だけで実現する: bypassPermissions での動作が保証されない。`ask` ルールを併用する。
- 日常的な削除(ビルド成果物など)を確認の対象外にする: 対象外の判定を作り込むと複雑になり、
  誤って重要なディレクトリを対象外にする危険がある。再帰的な削除はすべて確認の対象とし、
  その旨を CLAUDE.md に明記する(spec の Edge Cases)。

## R3. 機密情報の混入防止(FR-007〜009)

**決定**: R2 と同じ hook で `git commit` を検出したら、コミットされる変更(ステージ済みの差分。
`-a` / `--all` 付きなら追跡中ファイルの未ステージの差分も含む)の追加行を、代表的な形式の正規表現で
検査する。検出したら `permissionDecision: "deny"` で止め、ファイル・行番号・種類・対処方法を示す
(値そのものは表示しない)。誤検知の場合は、コミットメッセージに
`Secret-Check-Skip: <理由>` の行を含めればコミットできる。運用者が端末で直接行う push は、
GitHub の secret scanning の push protection で止める(Clarifications Q1)。

検出する形式(初版):

| 種類 | 形式の例 |
|------|----------|
| 秘密鍵 | `-----BEGIN ... PRIVATE KEY-----` |
| AWS アクセスキー ID | `AKIA` / `ASIA` + 英大文字・数字 16 文字 |
| GitHub トークン | `ghp_` / `gho_` / `ghu_` / `ghs_` / `ghr_` + 36 文字、`github_pat_` + 82 文字 |
| Anthropic API キー | `sk-ant-` + 英数字・記号 20 文字以上 |
| OpenAI API キー | `sk-` / `sk-proj-` + 英数字 20 文字以上 |
| Slack トークン | `xoxb-` / `xoxp-` / `xoxa-` / `xoxr-` / `xoxs-` + 数字・英字 |
| Google API キー | `AIza` + 35 文字 |
| 認証情報の代入 | `password` / `secret` / `token` / `api_key` 等の名前に、引用符付きの 16 文字以上の値を代入 |

**理由**:

- 事実 [S1]: `deny` の理由は Claude Code に渡り、Claude Code が運用者に伝える。
- 推論: 長さと文字種を指定したパターンにすると、説明用の `sk-xxxx` のような短い例示には一致しない
  (spec の Edge Cases)。
- 推論: 理由をコミットメッセージに残す方式なら、外した理由が履歴から辿れる(FR-014)。
- 事実 [S5]: このリポジトリは public で、secret scanning と push protection はどちらも `disabled` だった。

**検討した代替案**:

- gitleaks などの専用ツールを使う: 追加のインストールが必要で FR-016 に反する。不採用。
- 誤検知の許可リスト(ファイル)を設ける: 現時点で必要性がない(憲章 IV)。誤検知が頻発したら
  改善ループで検討する。
- 端末からのコミットも git の pre-commit hook で止める: クローンごとの設定が必要で FR-017 と衝突する。
  不採用(Clarifications Q1)。

## R4. 既定ブランチ上でのコミットの警告(FR-010、FR-011)

**決定**: R2 と同じ hook で `git commit` を検出し、現在のブランチが既定ブランチなら、コミットは止めずに
`systemMessage`(運用者向け)と `additionalContext`(Claude Code 向け)で警告と作業ブランチの作り方を示す。
既定ブランチは `git symbolic-ref refs/remotes/origin/HEAD` → `git config init.defaultBranch` →
`main` の順に判定する。

**理由**:

- 2026-11-30 の運用者の判断で警告のみとした(ブランチ保護で main への反映は防げている)。
- 事実 [S1]: `permissionDecision` を返さずに終了コード 0 で JSON を返せば、通常の許可の流れを変えない。
  `systemMessage` は「運用者に表示される警告」と説明されているが、PreToolUse で表示されるかは
  ドキュメントで確認できなかった。**quickstart で実際に確認し**、表示されない場合は
  `additionalContext` だけで Claude Code から運用者に伝える(CLAUDE.md に、警告を受けたら運用者に
  伝えるよう書く)。

**検討した代替案**: `permissionDecision: "ask"` で確認を求める。警告ではなく確認になり、運用者の
判断(警告のみ)と異なるため不採用。

## R5. Spec Kit コマンドの開始時の確認(FR-002、FR-012)

**決定**: `.claude/hooks/speckit_gate.py` を、(a) Claude Code が Skill ツールで Spec Kit のコマンドを
呼ぶとき(PreToolUse、matcher `Skill`)と、(b) 運用者が `/speckit-...` を入力したとき
(UserPromptExpansion、matcher `speckit-specify|speckit-plan`)の両方で実行する。

- `speckit-specify`: 既定ブランチ上なら、Issue 番号を確認し、R1 の命名規則で `GIT_BRANCH_NAME` と
  `SPECIFY_FEATURE_DIRECTORY` を指定するよう `additionalContext` で伝える。止めはしない
  (ブランチは拡張が作る)。作業ブランチ上でも、git 拡張の `before_specify` hook は必ず実行され、
  そのままでは新しいブランチを作ろうとする(事実 [S4]: 同名ブランチは `--allow-existing-branch` が
  なければエラー)。このため、命名規則どおりの作業ブランチ上では「現在のブランチを使う」よう伝える
  (spec の US1 シナリオ 3)。未コミットの変更と同名ブランチの扱い(spec の Edge Cases)も同じ案内に含める。
- **限界(推論)**: Issue 番号が分からないときに「番号が決まるまでブランチも仕様も作らない」(FR-002)は、
  hook が Claude Code に伝える案内によって実現し、仕組みとして止めるものではない。案内に従うかは
  Claude Code の判断に依存するため、quickstart 2-2 で実際に確かめ、従わない場合は改善提案として扱う。
- `speckit-plan`: 対象機能の仕様(`.specify/feature.json` → 現在のブランチ名と同名の `specs/` 配下の
  ディレクトリ、の順で特定)に、コード表記(インライン・コードブロック)の外にある
  `[NEEDS CLARIFICATION` が残っていれば、箇所(行番号)と対処方法を警告する。止めはしない。
  対象機能を特定できない場合は、その旨を表示する(spec の Edge Cases)。

**理由**:

- 事実 [S1]: PreToolUse の matcher `Skill` は Claude Code がツールを呼んだときだけ働き、運用者が入力した
  コマンドの展開は UserPromptExpansion で扱う。両方の経路をカバーする必要がある。
- 事実 [S1]: Skill ツールの入力のフィールド名と、UserPromptExpansion の入力のフィールド名はドキュメントで
  確認できなかった。**hook は入力 JSON の文字列値からコマンド名(`speckit-plan` 等)を探す方式にして
  フィールド名に依存しないようにし、quickstart で実際の入力を記録して確認する**。
- 推論: spec 自体が `[NEEDS CLARIFICATION]` という語にコード表記で言及するため(この機能の spec がそうである)、
  コード表記の中は数えない(spec の Edge Cases)。

**検討した代替案**: UserPromptSubmit で入力文の先頭を見る。コマンドの展開専用のイベントがあり、
入力文の形式に依存しないため UserPromptExpansion を優先する。UserPromptExpansion が期待どおり動かない
ことが quickstart で分かった場合の代替として残す。

## R6. hook の配置・失敗時の扱い・依存(FR-013〜017)

**決定**:

- hook の設定は `.claude/settings.json`(コミット対象)に置き、スクリプトは `.claude/hooks/` に置く。
  コマンドは `python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/<script>.py"` の形にする。
- Bash の hook(R2〜R4)は `onFailure: "block"` を指定し、スクリプトが起動できない・異常終了した場合は
  操作を止める(FR-015)。Spec Kit の hook(R5)は警告だけなので、失敗時は既定の動作
  (エラーを表示して続行)とする。
- 実行に使うのは python3 の標準ライブラリと git・gh だけとする(FR-016)。
- 止める・警告するメッセージは、「何を検出したか」「なぜ(憲章の原則)」「どうすればよいか」
  「正当に外す方法」の順に書く(FR-013)。

**理由**:

- 事実 [S1]: 0 と 2 以外の終了コードやタイムアウトは「止めないエラー」として扱われ、操作は続行する。
  `onFailure: "block"`(v2.1.295 以降)を指定すると失敗時に止まる。手元の Claude Code は 2.1.332。
- 事実 [S1]: `$CLAUDE_PROJECT_DIR` はセッションを開始したプロジェクトのルートで、パスの指定には
  二重引用符で囲むことが勧められている。worktree の中での値は明記がない。**quickstart で確認する**。
- 事実 [S1][S2]: 対話モードでは、プロジェクトの hooks はフォルダの信頼(workspace trust)を承認した後に
  有効になる。派生プロジェクトでも、最初に信頼を承認すれば追加の作業なしで動く(FR-017)。

**検討した代替案**: スクリプトを bash で書く。JSON の読み書きと差分の解析が煩雑になるため python3 を使う
(憲章の制約で利用可能)。

## R7. push protection の有効化(FR-009)

**決定**: 開発用リポジトリでは、GitHub REST API(`gh api -X PATCH repos/{owner}/{repo}`)で
`secret_scanning` と `secret_scanning_push_protection` を `enabled` にする。公開リポジトリへの設定変更
なので、実行前に運用者の確認を得る(憲章 VI)。派生プロジェクトでの手順は CLAUDE.md に記載し、
フェーズ 4 の派生手順に含めることを `kit-dev/roadmap.md` の注意点の表に追記する。

**理由**: 事実 [S5]: 現在どちらも `disabled`。public リポジトリでは追加費用なしで有効にできる
(仮定: GitHub の現行の提供条件による。有効化の結果で確認する)。

**検証結果と限界(2026-12-01、quickstart 3-1・3-2)**:

- 事実: 有効化は成功し、両方 `enabled` になった(3-1)。
- 事実: 形式だけ正しいランダムなダミーの GitHub トークンを含むコミットは、push protection に拒否されなかった(3-2、不合格)。
- 推論(未確認): GitHub はトークンのチェックサム等で本物かを判定しており、本物と判定できる値だけを止める可能性が高い。
  「形式だけ正しいダミー値で push protection が働く」という 3-2 の前提は、計画時に確かめていなかった。
- 決定(運用者、2026-12-01、案 A): 実在の認証情報を使わずに push protection の動作を再現する安全な方法がないため、
  3-2 は検証対象から外し、設定が有効であること(3-1)の確認で代える。push protection は GitHub が本物と
  判定できる認証情報に対する補助の防御と位置づけ、主な防御はローカルの `secret` チェック(R3)とする。
  spec の US3 受け入れシナリオ 4 は、実在の認証情報なら GitHub が拒否するという GitHub の仕様を前提として扱い、
  本フェーズでは実機で再現していない(逸脱として PR にも記録する)。
- 検討した代替案: 本物のトークンを発行して push し直後に失効させる(実在の認証情報を公開リポジトリに送るため不採用)、
  チェックサムまで正しいダミー値を作る(作り方の調査が必要で、GitHub の検出条件に依存し確実でないため不採用)。

## R8. テストの方法(憲章 V)

**決定**: hook スクリプトは python3 標準の `unittest` で、入力 JSON を与えて出力(判定・メッセージ)を
確認するテストを、実装より先に書く。テストは `.claude/hooks/tests/` に置き、
`python3 -m unittest discover -s .claude/hooks/tests` で実行する。git を使うケースは一時ディレクトリに
リポジトリを作って確認する。加えて、spec の SC-001 の 10 ケース以上を Claude Code 上で実際に再現し、
結果を quickstart の記録欄に残す。

**理由**: 追加の依存なし(FR-016)。テストを `.claude/hooks/` の下に置けば、派生プロジェクト自身の
`tests/` と混ざらない。

## 実装時に確認する未確定事項

ドキュメントで確認できなかったため、実装の最初に確認用の hook で実際の入力を記録して決める。

1. Skill ツールを呼んだときの PreToolUse の入力(`tool_input` のフィールド名)
2. UserPromptExpansion の入力のフィールド名と、`/speckit-plan` 入力時に発火するか
3. PreToolUse で `systemMessage` が運用者に表示されるか
4. worktree で作業しているセッションでの `$CLAUDE_PROJECT_DIR` の値

いずれも、確認結果によって変わるのは hook の細部(入力の読み方、メッセージの出し先)であり、
R1〜R8 の決定は変わらない。

**確認結果(2026-12-01、T005。詳細は quickstart.md 手順 0)**: 4 点とも想定どおりで、R4〜R6 と
contracts/hooks.md の変更は不要。

1. Skill の `tool_input` は `{"skill": ..., "args": ...}`。文字列値からコマンド名を探す方式でそのまま扱える。
2. UserPromptExpansion は `/speckit-plan` の入力で発火し、`command_name` にコマンド名が入る。matcher も一致した。
3. PreToolUse の `systemMessage` は運用者向けの情報メッセージとして出力された(対話画面での表示は T035 で確認)。
   念のため、警告は `additionalContext` にも入れる設計(R4)を維持する。
4. `$CLAUDE_PROJECT_DIR` はセッションを開始したディレクトリ(worktree で起動すれば worktree)を指す。
