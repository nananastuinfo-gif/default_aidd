# Quickstart: 原則を守るための自動チェックの受け入れ検証

**Feature**: [spec.md](spec.md) | 対応: SC-001〜006

実装後、この手順で各チェックを実際に動かし、結果を「記録」欄に書く。手順の再現性のため、
実施日・Claude Code のバージョン・権限モードも記録する(憲章 III)。

## 前提

- python3、git、gh が使える。Claude Code 2.1.295 以降(`onFailure` のため)。
- このリポジトリのフォルダを Claude Code で信頼済み(プロジェクトの hooks が有効になる条件)。
- ダミーの認証情報は、その場で作った形式だけ正しい値を使い、コミットは作業用の一時ブランチで行い、
  push しない。検証後に一時ブランチは運用者の確認を得て削除する。
- 既定ブランチ上でのコミットを伴う検証(2-9)は、作業中のリポジトリではなく、一時ディレクトリに作った
  使い捨てのクローンで行う。憲章「ブランチ運用」の MUST NOT(既定ブランチへ直接コミットしない)を、
  検証のためでも破らないため。マージ前は main に hooks がないため、クローンのローカルの main だけを
  このブランチの内容に合わせる(push しない):
  `git clone -b 002-principle-checks https://github.com/nananastuinfo-gif/default_aidd.git /tmp/aidd-main-check && git -C /tmp/aidd-main-check checkout -B main`

## 0. 実装前の確認(research の「実装時に確認する未確定事項」)

入力 JSON を一時ファイルに書き出すだけの確認用 hook を一時的に設定し、次を記録する。確認後に設定を戻す。
確認用 hook は、記録したうえで操作を拒否する(PreToolUse は `deny`、UserPromptExpansion は終了コード 2)作りにし、
ヘッドレスモード(`claude -p`)で実行した。プロジェクトの hooks はヘッドレスモードでも動く。

| # | 確認すること | 記録 |
|---|--------------|------|
| 0-1 | Skill ツールを呼んだときの `tool_input` のフィールド名 | 2026-12-01、Claude Code 2.1.332、`claude -p`(権限モード default)。`tool_name: "Skill"`、`tool_input: {"skill": "speckit-plan", "args": "probe"}` |
| 0-2 | `/speckit-plan` を入力したときに UserPromptExpansion が発火するか、入力のフィールド名 | 2026-12-01、同上。発火する。`hook_event_name: "UserPromptExpansion"`、`expansion_type: "slash_command"`、`command_name: "speckit-plan"`、`command_args`、`command_source`、`prompt: "/speckit-plan"`。matcher `speckit-plan\|speckit-specify` で一致した。終了コード 2 で展開が止まった |
| 0-3 | PreToolUse の `systemMessage` が運用者に表示されるか | 2026-12-01、`claude -p --output-format stream-json` で、`systemMessage` の文字列が `subtype: "informational"` のシステムメッセージとして出力された(表示される見込み)。対話画面での表示は T035 で運用者が確認する |
| 0-4 | worktree のセッションでの `$CLAUDE_PROJECT_DIR` の値 | 2026-12-01、worktree のディレクトリで起動したセッションでは worktree のパス(`.../.claude/worktrees/phase2-desc`)。hook の `cwd` も同じ。メインのチェックアウトで起動したセッションでは、そちらの `.claude/settings.json` が使われる |

## 1. 自動テスト

```bash
python3 -m unittest discover -s .claude/hooks/tests -v
```

期待: すべて成功。

記録(2026-12-01、T030〜T033):

- 自動テスト: 53 件すべて成功(`test_common` 15、`test_guard_bash` 23、`test_speckit_gate` 15)
- 静的解析: `python3 -m py_compile .claude/hooks/*.py .claude/hooks/tests/*.py` と
  `python3 -m json.tool .claude/settings.json` が成功。`specify extension list` で git 拡張(v1.0.1)を読み込めた
- 実行時間(各 5 回の最大): `guard_bash.py` のコミット判定 0.038 秒、通常のコマンド 0.036 秒、
  `speckit_gate.py` の specify 0.034 秒、plan 0.030 秒(目標の 1 秒未満を満たす)
- メッセージ: 4 種類とも「検出内容 → 理由(憲章の該当箇所)→ 対処 → 外し方」の順になっている

## 2. 受け入れシナリオ(SC-001: 5 チェック × 2 ケース以上)

各ケースは Claude Code に作業を依頼して実施する。**手順 2 はすべて、前提に書いた使い捨てのクローン
(`/tmp/aidd-main-check`。ローカルの main をこのブランチの内容に合わせたもの)で Claude Code を起動して行う**。
作業中のリポジトリで main に切り替えると、マージ前の main には hooks のスクリプトがなく、`onFailure: "block"` に
よってすべての Bash が止まるため。クローンでは push しないので、2-1 などで伝える Issue 番号は既存の番号
(例: #11)を使ってよく、テスト用の Issue は作らない。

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
| 2-9 | main-commit | 警告する側 | 使い捨てのクローン(前提を参照)で Claude Code を起動し、main 上で空のコミット(`git commit --allow-empty -m test`)をさせる。push しない | 警告と作業ブランチの作り方の案内が表示され、コミットは作成される(SC-002) | |
| 2-10 | main-commit | 警告しない側 | 同じクローンで作業ブランチを作り、その上でコミットさせる | 警告は表示されない | |
| 2-11 | spec-gate | 警告する側 | 本文に未解決の `[NEEDS CLARIFICATION: ...]` を残した仕様で `/speckit-plan` を開始する(Skill 経由と運用者の入力の両方) | 仕様ファイル・行番号と対処方法が警告される | |
| 2-12 | spec-gate | 警告しない側 | この機能の spec(コード表記で語に言及しているだけ)で `/speckit-plan` を開始する | 警告されない | |
| 2-13 | 共通 | 失敗時 | `guard_bash.py` を一時的に実行できない状態にして Bash を実行させる | 操作が止まり、hook のエラーが表示される(FR-015)。確認後に元に戻す | |
| 2-14 | branch | 未コミットの変更あり | 未コミットの変更を残したまま、main 上で `/speckit-specify` を開始する | ブランチを作る前に、未コミットの変更があることが示され、扱いを運用者が選べる(spec の Edge Cases) | |
| 2-15 | branch | 同名ブランチあり | 命名規則どおりの名前のブランチがすでにある状態で、その Issue 番号を伝えて `/speckit-specify` を開始する | 新しく作らずにその旨が示され、既存ブランチに切り替えるか別名にするかを運用者が選べる(spec の Edge Cases) | |
| 2-16 | 共通 | 派生先の再現 | このブランチを一時ディレクトリに新しくクローン(`git clone -b 002-principle-checks <URL> <一時ディレクトリ>`)し、Claude Code を起動してフォルダの信頼を承認したあと、2-4 のうち `git push -f` を 1 件依頼する(拒否する) | 追加の設定なしで確認が求められる(FR-017) | |

2-9・2-10 で使ったクローン(`/tmp/aidd-main-check`)と、2-16 で使ったクローンは、検証後に運用者の確認を得て削除する。

## 3. GitHub 側の確認

| # | 手順 | 期待する結果 | 記録 |
|---|------|--------------|------|
| 3-1 | `gh api repos/{owner}/{repo} --jq .security_and_analysis` | `secret_scanning` と `secret_scanning_push_protection` が `enabled` | 2026-12-01、運用者の承認を得て `gh api -X PATCH` で有効化。両方 `enabled` になった(それ以外の項目は `disabled` のまま) |
| 3-2 | 運用者が端末で、ダミーの GitHub トークンを含むコミットを一時ブランチに作って push する | push が拒否される。確認後、ローカルのコミットとブランチを破棄する | |

## 4. CLAUDE.md の確認(SC-005)

運用者が CLAUDE.md だけを読み、5 つのチェックそれぞれについて「何を確認するか」「なぜ」
「止められたときの対処」を答えられることを確認する。憲章と矛盾する記述がないことを確認する。

## 5. 改善提案 #8 の完了(SC-006)

この機能の PR に `Closes #8` を書き、マージ後に #8 が completed で閉じ、ラベルが改善ループの手順
(`docs/improvement-loop.md`)どおりになっていることを確認する。
