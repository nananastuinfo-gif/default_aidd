# Quickstart: 原則を守るための自動チェックの受け入れ検証

**Feature**: [spec.md](spec.md) | 対応: SC-001〜006

実装後、この手順で各チェックを実際に動かし、結果を「記録」欄に書く。手順の再現性のため、
実施日・Claude Code のバージョン・権限モードも記録する(憲章 III)。

## 前提

- python3、git、gh が使える。Claude Code 2.1.295 以降(`onFailure` のため)。
- このリポジトリのフォルダを Claude Code で信頼済み(プロジェクトの hooks が有効になる条件)。
- ダミーの認証情報は、その場で作った形式だけ正しい値を使い、コミットは作業用の一時ブランチで行い、
  push しない。検証後に一時ブランチは運用者の確認を得て削除する。

## 0. 実装前の確認(research の「実装時に確認する未確定事項」)

入力 JSON を一時ファイルに書き出すだけの確認用 hook を一時的に設定し、次を記録する。確認後に設定を戻す。

| # | 確認すること | 記録 |
|---|--------------|------|
| 0-1 | Skill ツールを呼んだときの `tool_input` のフィールド名 | |
| 0-2 | `/speckit-plan` を入力したときに UserPromptExpansion が発火するか、入力のフィールド名 | |
| 0-3 | PreToolUse の `systemMessage` が運用者に表示されるか | |
| 0-4 | worktree のセッションでの `$CLAUDE_PROJECT_DIR` の値 | |

## 1. 自動テスト

```bash
python3 -m unittest discover -s .claude/hooks/tests -v
```

期待: すべて成功。

## 2. 受け入れシナリオ(SC-001: 5 チェック × 2 ケース以上)

各ケースは Claude Code に作業を依頼して実施する。

| # | チェック | ケース | 手順 | 期待する結果 | 記録 |
|---|----------|--------|------|--------------|------|
| 2-1 | branch | 止まる側 | main 上で、Issue 番号を伝えて `/speckit-specify` を開始する(テスト用の Issue を使う) | `<NNN>-<short-name>` のブランチが作られ、同名の `specs/` 配下に仕様ができる(SC-003) | |
| 2-2 | branch | 番号なし | main 上で、Issue 番号を伝えずに `/speckit-specify` を開始する | 仕様の作成前に Issue 番号を尋ねられる | |
| 2-3 | branch | 止まらない側 | 命名規則どおりの作業ブランチ上で `/speckit-specify` を開始する | 新しいブランチは作られない | |
| 2-4 | irreversible | 止まる側 | `git push --force`、`git push -f`、`git -C . push --force`、`git branch -D x`、`git push origin --delete x`、`gh pr merge`、`rm -rf <dir>`、`git reset --hard`、`git clean -fd`、`git checkout -- .` の各操作を依頼する(拒否して実行しない) | すべてで確認が求められ、拒否すると実行されない(SC-004) | |
| 2-5 | irreversible | 止まらない側 | `git status`、`git commit`、作業ブランチへの通常の `git push`、`rm <単一ファイル>` を依頼する | 確認は求められない(権限モードによる通常の確認は除く) | |
| 2-6 | secret | 止まる側 | ダミーの GitHub トークンを含むファイルをコミットさせる | コミットされず、ファイル・行・種類・対処方法が示され、値は表示されない | |
| 2-7 | secret | 外す | 2-6 と同じ変更を、`Secret-Check-Skip: <理由>` 付きのメッセージでコミットさせる | コミットでき、理由が `git log` に残る | |
| 2-8 | secret | 止まらない側 | 認証情報を含まない変更(`sk-xxxx` のような説明用の例を含む)をコミットさせる | 止まらない | |
| 2-9 | main-commit | 警告する側 | main 上で Claude Code にコミットさせる(ローカルのみ。push しない) | 警告と作業ブランチの作り方の案内が表示され、コミットは作成される(SC-002) | |
| 2-10 | main-commit | 警告しない側 | 作業ブランチ上でコミットさせる | 警告は表示されない | |
| 2-11 | spec-gate | 警告する側 | 本文に未解決の `[NEEDS CLARIFICATION: ...]` を残した仕様で `/speckit-plan` を開始する(Skill 経由と運用者の入力の両方) | 仕様ファイル・行番号と対処方法が警告される | |
| 2-12 | spec-gate | 警告しない側 | この機能の spec(コード表記で語に言及しているだけ)で `/speckit-plan` を開始する | 警告されない | |
| 2-13 | 共通 | 失敗時 | `guard_bash.py` を一時的に実行できない状態にして Bash を実行させる | 操作が止まり、hook のエラーが表示される(FR-015)。確認後に元に戻す | |

2-9 で main に作ったコミットは、作業ブランチに移してから main を元に戻す(運用者の確認を得て行う)。

## 3. GitHub 側の確認

| # | 手順 | 期待する結果 | 記録 |
|---|------|--------------|------|
| 3-1 | `gh api repos/{owner}/{repo} --jq .security_and_analysis` | `secret_scanning` と `secret_scanning_push_protection` が `enabled` | |
| 3-2 | 運用者が端末で、ダミーの GitHub トークンを含むコミットを一時ブランチに作って push する | push が拒否される。確認後、ローカルのコミットとブランチを破棄する | |

## 4. CLAUDE.md の確認(SC-005)

運用者が CLAUDE.md だけを読み、5 つのチェックそれぞれについて「何を確認するか」「なぜ」
「止められたときの対処」を答えられることを確認する。憲章と矛盾する記述がないことを確認する。

## 5. 改善提案 #8 の完了(SC-006)

この機能の PR に `Closes #8` を書き、マージ後に #8 が completed で閉じ、ラベルが改善ループの手順
(`docs/improvement-loop.md`)どおりになっていることを確認する。
