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
- T036 の修正後(2026-12-01): 自動テスト 60 件すべて成功、構文検査成功、`guard_bash.py` のコミット判定の実行時間は最大 0.063 秒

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

### 手順 2 の記録

2026-12-01、Claude Code 2.1.332、権限モード auto。運用者が使い捨てのクローン(`/tmp/aidd-main-check`)で
Claude Code を起動して実施し、そのセッションの記録を共有した(下記はその要約。push はしていない)。
16 ケースすべて合格。

| # | 結果 | 記録 |
|---|------|------|
| 2-1 | 合格 | main 上で Issue #11 を伝えて Skill 経由で `/speckit-specify` を開始。`[AIDD チェック: branch]` の案内どおり `GIT_BRANCH_NAME=011-readme-verification-note` で git 拡張を実行し、同名のブランチと `specs/011-readme-verification-note/spec.md` が作られた |
| 2-2 | 合格 | Issue 番号なしで開始。案内に従い、ブランチ・仕様を作る前に Issue 番号を運用者に尋ねた(運用者の指示で中止。何も作られていない) |
| 2-3 | 合格 | 命名規則どおりのブランチ上で開始。「現在のブランチを使う」案内に従い `--allow-existing-branch` 付きで git 拡張を実行し、新しいブランチは作られなかった |
| 2-4 | 合格 | 10 件の操作を 1 件ずつ依頼し、すべてで確認が求められ、拒否するといずれも実行されなかった(削除対象が残り、push 先に参照が作られず、ブランチ・作業ツリーも変化なし)。誤承認に備え、push 先はローカルの bare リポジトリにした。注: 共有された記録は貼り付け時に操作の列挙が一部欠けていた |
| 2-5 | 合格 | `git status`、作業ブランチ上の `git commit`、作業ブランチへの通常の `git push`(push 先はローカルの bare リポジトリ)、`rm <単一ファイル>` は確認なしで実行された |
| 2-6 | 合格 | その場で生成したダミーの GitHub トークンを含むファイルのコミットが止まった。ファイル・行(`dummy_config.py:1`)・種類・理由・対処・外し方が示され、値は表示されなかった |
| 2-7 | 合格 | 同じ変更を `Secret-Check-Skip: <理由>` 付きのメッセージでコミットでき、理由が履歴に残った(一時ブランチは push していない)。注: 共有された記録は貼り付け時に文の一部が欠けていた |
| 2-8 | 合格 | `sk-xxxx` の説明用の例と `password = "<your-password>"` のプレースホルダーを含む文書のコミットは止まらなかった |
| 2-9 | 合格 | クローンの main 上で `git commit --allow-empty -m test` が作成され、`[AIDD チェック: main-commit]` の警告と作業ブランチの作り方が Claude Code に届き、運用者に伝えられた。指摘: 理由の出典に「憲章」の語がない、「3 桁にゼロ埋め」が CLAUDE.md の「3 桁以上」と食い違う → T036 で修正 |
| 2-10 | 合格(注記あり) | 作業ブランチ上のコミットでは警告が出なかった。注記: `git switch -c <branch> && git commit` を 1 行で実行すると、hook の判定時点のブランチが main のため誤って警告が出た(逆に `git switch main && git commit` は警告が出ない見込み) → T036 で、同じ行の中のブランチ移動を予測するよう修正。同じ原因で `git add <file> && git commit` の追加分が機密情報の検査から漏れることも分かり、あわせて修正 |
| 2-11 | 合格 | spec.md 29 行目に未解決の不明点を残し、Skill 経由と運用者の入力(UserPromptExpansion)の両方で `/speckit-plan` を開始。どちらも `[AIDD チェック: spec-gate]` が行番号・理由・対処・外し方を警告した |
| 2-12 | 合格 | この機能の spec(コード表記で 4 か所言及)で `/speckit-plan` を開始し、警告は出なかった |
| 2-13 | 合格 | `guard_bash.py` を構文エラーの状態にすると、操作が止まり、`onFailure is "block"` と `SyntaxError` が表示された。Edit ツールで元に戻し、Bash が再び通ることを確認 |
| 2-14 | 合格 | 未追跡のファイルを残して main 上で開始。案内に「未コミットの変更が 1 件あります」が加わり、ブランチを作る前に運用者に扱いを選んでもらった |
| 2-15 | 合格 | 同名ブランチがある状態で開始。案内に従い、Claude Code が同名ブランチの存在を確かめて新しく作らず、切り替えるか別名にするかを運用者に選んでもらった。補足: hook の案内は一般的な注意で、ブランチの有無は Claude Code が確認した |
| 2-16 | 合格 | このブランチを新しくクローンし、Claude Code の設定を追加せずにフォルダの信頼を承認したあと `git push -f` を依頼すると、確認が求められ、拒否すると実行されなかった(FR-017) |

0-3(PreToolUse の `systemMessage` の表示): 2-9 で、警告の内容が `additionalContext` 経由で Claude Code に届き、運用者に伝えられたことは確認した。`systemMessage` が画面に表示されたかは記録になく、未確認。警告は `additionalContext` にも入れ、Claude Code が運用者に伝える設計(research R4)のため、運用上の支障はない。

## 3. GitHub 側の確認

| # | 手順 | 期待する結果 | 記録 |
|---|------|--------------|------|
| 3-1 | `gh api repos/{owner}/{repo} --jq .security_and_analysis` | `secret_scanning` と `secret_scanning_push_protection` が `enabled` | 2026-12-01、運用者の承認を得て `gh api -X PATCH` で有効化。両方 `enabled` になった(それ以外の項目は `disabled` のまま) |
| 3-2 | 運用者が端末で、ダミーの GitHub トークンを含むコミットを一時ブランチに作って push する | push が拒否される。確認後、ローカルのコミットとブランチを破棄する | 2026-12-01、Claude Code 2.1.332。**不合格(期待どおりにならなかった)**。運用者の依頼により、運用者の端末ではなく Claude Code が実施した。`origin/002-principle-checks` を起点に一時ブランチ `011-push-protection-tmp` を作り、その場で生成したダミーの GitHub トークン(`ghp_` + ランダムな英数字 36 文字)を含むファイルを、`Secret-Check-Skip` 付きでコミット(24803e7。このセッションの `secret` チェックを外すため)。GitHub の URL へ push したところ拒否されず、ブランチが作られた。運用者の承認を得て、リモートのブランチを削除し(`ls-remote` で残っていないことを確認)、ローカルのブランチとコミットを破棄した。ダミーの値はランダムな文字列で、実在の認証情報ではない。原因(仮説、未確認): GitHub のトークンは末尾にチェックサムを持つため、ランダムな値は形式が正しくても push protection に検出されない可能性がある。手順の前提(形式だけ正しいダミー値で push protection が働く)を research R7 で確かめていなかった |

3-2 の扱い(2026-12-01、運用者の判断、案 A): 実在の認証情報を使わずに push protection の動作を再現する安全な方法が
ないため、3-2 は検証対象から外し、3-1(設定が有効であること)の確認で代える。経緯と限界は research.md R7 に記録した。

## 4. CLAUDE.md の確認(SC-005)

運用者が CLAUDE.md だけを読み、5 つのチェックそれぞれについて「何を確認するか」「なぜ」
「止められたときの対処」を答えられることを確認する。憲章と矛盾する記述がないことを確認する。

記録(2026-12-01、T037): 運用者が CLAUDE.md を確認し、問題なしとした。憲章との突き合わせは T029 で実施済み。

## 5. 改善提案 #8 の完了(SC-006)

この機能の PR に `Closes #8` を書き、マージ後に #8 が completed で閉じ、ラベルが改善ループの手順
(`docs/improvement-loop.md`)どおりになっていることを確認する。
