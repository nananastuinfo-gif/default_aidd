# CLAUDE.md

Claude Code と運用者が日々の作業で参照するガイドです。

## 1. はじめに

- 進め方の原則は憲章 `.specify/memory/constitution.md` に定めています。このファイルは、憲章を日々の作業に
  落とし込んだ手順と、原則を守るための自動チェックをまとめたものです。
- 内容が憲章と食い違う場合は憲章が優先します。食い違いに気づいたら、「8. 改善提案」に従って提案してください。

## 2. 作業の始め方

1. **Issue を作る**: すべての作業は GitHub Issue から始めます(標準の改善は `docs/improvement-loop.md`)。
2. **タスク種別を決める**: 「アイデア出し」「調査・検証」「システム開発」「報告資料の作成」のいずれか
   (または組み合わせ)に分類し、憲章「タスク種別ごとの標準プロセス」の手順と必須成果物に従います(憲章 II)。
3. **仕様を作る**: `/speckit-specify` を実行し、**対応する Issue 番号を伝えます**。作業ブランチと
   仕様ディレクトリが命名規則どおりに作られます(「3. ブランチ」)。
4. **以降のコマンド**: `/speckit-clarify` → `/speckit-plan` → `/speckit-tasks` → `/speckit-analyze` →
   `/speckit-implement` の順に進めます。省略・簡略化する場合は理由を成果物に記録します(憲章 II)。
5. **PR を作る**: 振り返りを書いて PR を作り、運用者の承認を得てマージします(「5. コミットと PR」)。

## 3. ブランチ

- 作業はタスク単位のブランチで行い、既定ブランチ(`main`)で作業しません(憲章「ブランチ運用」)。
  `main` への反映は GitHub のブランチ保護で PR 必須になっています。
- **命名規則**: `<NNN>-<short-name>`
  - NNN: 対応する Issue 番号を 3 桁以上にゼロ埋めした数字(#8 → `008`、#11 → `011`、#123 → `123`)
  - short-name: 作業内容を表す英小文字・数字・ハイフンの 2〜4 語(例: `principle-checks`)
  - 仕様ディレクトリもブランチと同じ名前にします(`specs/<NNN>-<short-name>/`)
  - 例外: 命名規則の制定前の `001-improvement-loop`(#3)と `002-principle-checks`(#11)
- `/speckit-specify` では、Spec Kit の git 拡張がブランチを作ります。Claude Code は
  `GIT_BRANCH_NAME=<NNN>-<short-name>` と `SPECIFY_FEATURE_DIRECTORY=specs/<NNN>-<short-name>` を指定します
  (`speckit_gate` の案内に従います)。
- Spec Kit を使わない小さな作業(文書の修正など)でも、同じ命名規則でブランチを作ります:
  `git switch -c <NNN>-<short-name>`
- **間違えて `main` にコミットしたとき**(push 前):
  1. `git switch -c <NNN>-<short-name>` で、そのコミットを含む作業ブランチを作ります。
  2. `git switch main` で戻り、運用者の確認を得てから `git reset --hard origin/main` で `main` を元に戻します
     (取り消しが困難な操作のため、確認が求められます)。

## 4. 人間の承認が必要な節目

憲章 VI により、次の節目では運用者の承認を得ます。Claude Code は承認を得るまで先に進みません。

- 仕様(目的・成功基準)の確定: spec の Status を Approved にする前
- 計画・設計の確定: plan の承認後に `/speckit-tasks` へ進む
- マージ・リリース: PR のマージは運用者が行う
- 方針の大きな変更
- 取り消しが困難な操作(データの削除、外部への公開・送信、リポジトリ設定の変更など)の実行前
- Claude Code が改善提案を Issue として登録する前(「8. 改善提案」)

## 5. コミットと PR

- コミットメッセージは変更の意図が分かる形式(Conventional Commits を推奨。例: `feat(hooks): ...`、
  `docs(spec): ...`)で書きます(憲章 VII)。
- PR は `.github/pull_request_template.md` に従い、関連 Issue(`Closes #N` / `Refs #N`)、変更内容、
  確認したこと、振り返り(うまくいった点・問題点・改善提案)を記入します。小さな変更で振り返る内容が
  なければ「特になし」と書きます。
- 振り返りで出た改善提案は、マージ前に Issue として登録し、番号を書きます(`docs/improvement-loop.md`)。

## 6. 自動チェックの一覧

Claude Code の hooks(`.claude/settings.json`、`.claude/hooks/`)と Spec Kit の git 拡張で、
原則のうち機械的に判定できるものを確認します。止める・警告するときは、メッセージの先頭に
`[AIDD チェック: <ID>]` が付きます。

| ID | 何を確認するか | いつ | 動作 | なぜ | 止められた・警告されたときの対処 | 正当に外す方法と記録先 |
|----|----------------|------|------|------|----------------------------------|------------------------|
| `branch` | 既定ブランチ上で仕様作成を始めようとしている / 命名規則に合わないブランチ | `/speckit-specify` の開始時 | 案内 | 憲章「ブランチ運用」、改善提案 #8 | Issue 番号を確認し、案内どおりに `GIT_BRANCH_NAME` と `SPECIFY_FEATURE_DIRECTORY` を指定する。番号が分からなければ運用者に尋ねる | 不要(案内のみ)。命名規則に合わないブランチで続行する場合は運用者が判断する |
| `irreversible` | force push、ブランチの削除、PR のマージ、再帰的な削除(`rm -r`)、作業内容の破棄(`git reset --hard`、`git clean -f`、`git checkout -- <path>`、`git restore`、`git stash drop/clear`) | Bash の実行前 | 確認を求める | 憲章 VI(取り消しが困難な操作) | 対象と影響を確認し、問題なければ承認、不要なら拒否する | 確認画面で承認する(承認そのものが判断の記録) |
| `secret` | コミットされる変更の追加行に、認証情報らしい文字列(秘密鍵、AWS・GitHub・Anthropic・OpenAI・Slack・Google のキーやトークン、パスワード等への長い値の代入) | `git commit` の実行前 | 止める | 憲章 VI(機密情報) | 該当箇所を削除し、環境変数や `.gitignore` 対象のファイルに移してからコミットし直す。検出した値は表示されない | 誤検知(テスト用のダミー値など)なら、運用者に確認したうえでコミットメッセージに `Secret-Check-Skip: <理由>` の行を入れる(履歴に残る) |
| `main-commit` | 既定ブランチ上でのコミット | `git commit` の実行前 | 警告(止めない) | 憲章「ブランチ運用」 | 作業ブランチを作って移る(「3. ブランチ」の移し方) | 不要(続行される) |
| `spec-gate` | 対象機能の spec.md に、コード表記の外で未解決の `[NEEDS CLARIFICATION]` が残っている | `/speckit-plan` の開始時 | 警告(止めない) | 憲章 I、ゲート 1(仕様) | `/speckit-clarify` で解消してから進む | 続行する場合は、理由を plan.md の Constitution Check に記録する |

補足:

- 判定はコマンドの実行前に行います。同じコマンド行の中でコミットより前にある `git switch` / `git checkout` と
  `git add` は、実行後の状態を予測して判定します(例: `git add -A && git commit` は追加される変更も検査します)。
- **再帰的な削除はすべて確認の対象です**。ビルド成果物などの日常的な削除でも確認が求められます。
- 代表的な書き方は `.claude/settings.json` の `permissions.ask` にも登録しており、権限モードに関係なく確認が
  求められます。
- `secret` の検出は代表的な形式に基づく簡易的なものです。すべての機密情報を検出できるわけではないため、
  コミット前に差分を確認してください。運用者が端末から直接 push した場合は、GitHub の push protection が
  止めます(「7. GitHub 側の設定」)。
- **チェックが実行できなかったとき**: Bash の hook(`irreversible` / `secret` / `main-commit`)が起動できない・
  異常終了した場合は、操作が止まります。`python3 --version` で python3 が使えるか、`.claude/hooks/` の
  スクリプトがあるかを確認してください。原因を直せないまま一時的にチェックを外す場合は、運用者の判断で
  `claude --settings '{"disableAllHooks": true}'` で起動し、外した理由を PR の説明に記録します
  (憲章 Governance「逸脱は理由を記録した場合に限り許容」)。
- hooks の自動テスト: `python3 -m unittest discover -s .claude/hooks/tests`
- 対話モードでは、フォルダの信頼(workspace trust)を承認するとプロジェクトの hooks が有効になります。

## 7. GitHub 側の設定

- **ブランチ保護**: `main` は PR 必須(承認数 0、管理者にも適用)、force push と削除は禁止。
- **secret scanning と push protection**: 有効にしています。認証情報を含むコミットの push を GitHub 側で拒否します。
  ただし GitHub が本物と判定できる認証情報だけが対象で、形式だけ正しいダミー値は止まりません(2026-12-01 に確認)。
  補助の防御と位置づけ、主な防御はローカルの `secret` チェックです。
- **派生プロジェクトで有効にする手順**(リポジトリの作成後に 1 回。運用者が実行します):

  ```bash
  gh api -X PATCH repos/<owner>/<repo> \
    -f 'security_and_analysis[secret_scanning][status]=enabled' \
    -f 'security_and_analysis[secret_scanning_push_protection][status]=enabled'
  gh api repos/<owner>/<repo> --jq .security_and_analysis   # 両方 enabled になったことを確認する
  ```

  ブランチ保護の設定も、派生時の手順で行います(フェーズ 4 で整備)。

## 8. 改善提案

- 作業中に標準(憲章・テンプレート・手順)の改善点に気づいたら、**登録する前に**、次の内容を運用者に提示し、
  承認を得てください: 対象区分(憲章/テンプレート/手順)、気づいた作業、問題点、改善案、出典。
- 承認を得たら、`docs/improvement-loop.md` の「1. 改善提案を登録する」に従って GitHub Issue として登録してください。
- 判断・反映・振り返りの手順と書式も `docs/improvement-loop.md` に従ってください。
