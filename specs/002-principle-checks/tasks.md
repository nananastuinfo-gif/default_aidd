---

description: "Task list for 原則を守るための自動チェック"
---

# Tasks: 原則を守るための自動チェック

**Input**: Design documents from `/specs/002-principle-checks/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 憲章 V と plan.md(R8)に従い、各 hook の振る舞いは `.claude/hooks/tests/` の unittest を
実装より先に書き、失敗することを確認してから実装する。Claude Code 上の動作は quickstart.md の
受け入れシナリオで確認する。

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

plan.md の構成に従う。hook と設定は `.claude/`、Spec Kit の拡張は `.specify/`、ガイドはリポジトリ直下の
`CLAUDE.md`。いずれも `kit-dev/` の外に置く(FR-017)。テストの実行:
`python3 -m unittest discover -s .claude/hooks/tests -v`

**実機での検証について**: プロジェクトの hooks は、そのフォルダで起動した Claude Code のセッションでだけ有効になる。
quickstart.md の手順 0・2 は、運用者がこのブランチの作業ディレクトリで新しく Claude Code を起動して行う
(T005、T035)。

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: git 拡張の導入と、実装前の未確定事項の確認

- [X] T001 リポジトリのルートで `specify extension add git` を実行し、`.specify/extensions.yml`、`.specify/extensions/git/`、`.claude/skills/speckit-git-*/`(5 つ)が作られたことを確認する(research R1)
- [X] T002 `.specify/extensions.yml` の `speckit.git.commit` の hook(`before_clarify` 〜 `after_taskstoissues` の全項目)を `enabled: false` にする。`before_specify` の `speckit.git.feature` と `before_constitution` の `speckit.git.initialize` は `enabled: true` のまま残す(research R1 の補足)
- [X] T003 [P] リポジトリ直下の `.gitignore` に `.specify/extensions/.cache/` を追加する(拡張カタログのキャッシュ)
- [X] T004 [P] 入力 JSON を `/tmp/aidd-hook-probe.jsonl` に追記するだけの確認用スクリプトを `.claude/hooks/probe.py` に作り、PreToolUse(`Skill`、`Bash`)と UserPromptExpansion に登録した一時的な `.claude/settings.json` を用意する(コミットしない)
- [X] T005 運用者がこのブランチの作業ディレクトリで Claude Code を起動し、quickstart.md 手順 0 の 0-1〜0-4 を確認する(`/speckit-plan` の入力、Skill の呼び出し、`systemMessage` の表示、`$CLAUDE_PROJECT_DIR` の値)。結果を `specs/002-principle-checks/quickstart.md` の記録欄に書き、`.claude/hooks/probe.py` と一時的な設定を削除する(実施メモ: 運用者のセッションではなく、Claude Code がヘッドレスモード `claude -p` で実施した。0-3 の対話画面での表示は T035 で運用者が確認する)
- [X] T006 T005 の結果が research.md の想定と異なる場合は、`specs/002-principle-checks/research.md` の R4・R5・R6 と `specs/002-principle-checks/contracts/hooks.md` を更新する(異ならなければ「想定どおり」と research.md の「実装時に確認する未確定事項」に追記する)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 2 本の hook が共通で使う処理と、hook を登録する設定

**⚠️ CRITICAL**: このフェーズが終わるまで、ユーザーストーリーの実装を始めない

- [X] T007 共通処理のテストを `.claude/hooks/tests/test_common.py` に書く: (a) コマンド文字列を `&&`・`||`・`;`・`|`・`&`・改行で部分コマンドに分割し、引用符の中の区切りでは分割しない、(b) 先頭の `timeout`・`time`・`nice`・`nohup`・`env VAR=...`・`sudo` を読み飛ばす、(c) `git -C <dir>`・`git -c k=v` を読み飛ばしてサブコマンドと作業ディレクトリを返す、(d) 一時ディレクトリの git リポジトリで現在のブランチと既定ブランチ(`refs/remotes/origin/HEAD` → `init.defaultBranch` → `main` の順)を返す。実行して失敗を確認する
- [X] T008 `.claude/hooks/_common.py` を実装する: 標準入力の JSON の読み込み、T007 の分割・解析、git の実行(作業ディレクトリ指定)、現在のブランチと既定ブランチの判定、出力用の関数(`ask`・`deny`・`warn` = `systemMessage` + `additionalContext`)。python3 標準ライブラリのみ(FR-016)。T007 のテストを通す
- [X] T009 [P] `.claude/hooks/guard_bash.py` を、入力を読んで何も出力せず終了コード 0 で終わる最小の形で作る(各ストーリーで判定を追加する)
- [X] T010 [P] `.claude/hooks/speckit_gate.py` を、入力を読んで何も出力せず終了コード 0 で終わる最小の形で作る
- [X] T011 `.claude/settings.json` を作り、contracts/hooks.md の「設定」の表どおりに hook を登録する: PreToolUse `Bash` → `python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/guard_bash.py"`(`onFailure: "block"`、`timeout: 10`)、PreToolUse `Skill` と UserPromptExpansion `speckit-specify|speckit-plan` → `speckit_gate.py`(`timeout: 10`)。T005 の結果で `$CLAUDE_PROJECT_DIR` やイベントの扱いが異なる場合はそれに合わせる

**Checkpoint**: hook が登録され、何もしない状態で動く。ユーザーストーリーの実装を始められる

---

## Phase 3: User Story 1 - 仕様作成の開始時に作業ブランチが用意される (Priority: P1) 🎯 MVP

**Goal**: `/speckit-specify` の開始時に、Issue 番号と対応づいた命名規則どおりの作業ブランチと仕様ディレクトリが作られる(FR-001〜004、#8)

**Independent Test**: quickstart.md 2-1〜2-3

### Tests for User Story 1

- [X] T012 [US1] `.claude/hooks/tests/test_speckit_gate.py` に specify のテストを書く: (a) 入力 JSON のいずれかの文字列値に `speckit-specify`(または `speckit.specify`)があればコマンドを特定する(フィールド名に依存しない)、(b) 既定ブランチ上なら `additionalContext` に「Issue 番号を確認すること」「命名規則 `<NNN>-<short-name>`(NNN は Issue 番号を 3 桁以上にゼロ埋め)」「`GIT_BRANCH_NAME` と `SPECIFY_FEATURE_DIRECTORY=specs/<ブランチ名>` の指定」を含める、(c) `[0-9]{3,}-` で始まるブランチ上なら、現在のブランチを使い git 拡張で新しいブランチを作らないこと(`GIT_BRANCH_NAME=<現在のブランチ>`、`--allow-existing-branch`、`SPECIFY_FEATURE_DIRECTORY=specs/<現在のブランチ>`)を `additionalContext` で伝える(spec の US1 シナリオ 3)、(d) それ以外のブランチ上なら命名規則に合わない旨と、続行するか運用者に確認するよう促す文を出す、(e) Spec Kit 以外のコマンドでは何も出力しない、(f) 既定ブランチ上で未コミットの変更がある場合は、その件数と、ブランチを作る前に扱いを運用者に確認する文を含める、(g) 既定ブランチ上の案内に、同名ブランチがすでにある場合は作らずに「既存ブランチに切り替えるか別名にするか」を運用者に確認する文を含める、(h) `refs/remotes/origin/HEAD` が `origin/trunk` を指すリポジトリでは `trunk` 上を既定ブランチ上として扱う(FR-011)。実行して失敗を確認する

### Implementation for User Story 1

- [X] T013 [US1] `.claude/hooks/speckit_gate.py` に specify の案内を実装し、T012 を通す(contracts/hooks.md の speckit_gate.py の表)
- [X] T014 [US1] `.specify/extensions.yml` の `before_specify` に `speckit.git.feature` が `enabled: true`、`optional: false` で登録されていることを確認し、`.specify/extensions/git/git-config.yml` の `branch_template`・`branch_prefix` が空(既定の `{number}-{slug}`)であることを確認する

**Checkpoint**: 自動テストが通る。Claude Code 上の確認は T039 でまとめて行う

---

## Phase 4: User Story 2 - 取り消しが困難な操作の前に確認を求められる (Priority: P2)

**Goal**: research R2 の表の操作で、実行前に確認が求められる(FR-005、FR-006)

**Independent Test**: quickstart.md 2-4、2-5

### Tests for User Story 2

- [X] T015 [US2] `.claude/hooks/tests/test_guard_bash.py` に irreversible のテストを書く。`ask` になるもの: `git push --force`、`git push origin main --force`、`git push -f`、`git push --force-with-lease`、`git push origin +main`、`git -C . push --force`、`git branch -d x`、`git branch -D x`、`git branch --delete x`、`git push origin --delete x`、`git push origin :x`、`gh pr merge 12`、`rm -r d`、`rm -rf d`、`rm -R d`、`rm --recursive d`、`git reset --hard`、`git clean -fd`、`git checkout -- .`、`git checkout .`、`git restore a.txt`、`git stash drop`、`git stash clear`、`cd x && git push -f`。`ask` にならないもの: `git status`、`git commit -m x`、`git push`、`git push -u origin 011-x`、`rm a.txt`、`git restore --staged a.txt`、`git checkout 011-x`、`echo "git push -f"`。`permissionDecisionReason` に操作の種類と理由(憲章 VI)が含まれることも確認する。実行して失敗を確認する

### Implementation for User Story 2

- [X] T016 [US2] `.claude/hooks/guard_bash.py` に irreversible の判定を実装し、T015 を通す
- [X] T017 [US2] `.claude/settings.json` の `permissions.ask` に代表的な書き方を登録する: `Bash(git push --force *)`、`Bash(git push -f *)`、`Bash(git push --force-with-lease *)`、`Bash(git branch -D *)`、`Bash(git branch -d *)`、`Bash(git push origin --delete *)`、`Bash(gh pr merge *)`、`Bash(rm -rf *)`、`Bash(rm -r *)`、`Bash(git reset --hard *)`、`Bash(git clean -f*)`

**Checkpoint**: 自動テストが通る

---

## Phase 5: User Story 3 - 機密情報を含むコミットが止められる (Priority: P3)

**Goal**: 認証情報らしい文字列を含むコミットを止め、端末からの push は push protection で止める(FR-007〜009)

**Independent Test**: quickstart.md 2-6〜2-8、3-1、3-2

### Tests for User Story 3

- [X] T018 [US3] `.claude/hooks/tests/test_guard_bash.py` に secret のテストを書く(一時ディレクトリの git リポジトリを使う。ダミー値はテストの中で文字列を連結して組み立て、テストファイル自体が検出されないようにする): (a) research R3 の表の各形式をステージしたファイルで `git commit -m x` が `deny` になる、(b) `permissionDecisionReason` にファイル名・行番号・種類・対処方法・外し方が含まれ、値そのものは含まれない(FR-008)、(c) `git commit -am x` では未ステージの追跡中ファイルの変更も検査する、(d) メッセージに `Secret-Check-Skip: テスト用のダミー値` の行があれば `deny` しない(`-m`、HEREDOC の両方)、(e) `Secret-Check-Skip:` の理由が空なら `deny` する、(f) `sk-xxxx` のような短い例示や、削除行だけの差分では `deny` しない、(g) `git -C <dir> commit` では `<dir>` の差分を検査する、(h) git が実行できないときは `ask` を返し、チェックを実行できなかった旨を示す(FR-015)。実行して失敗を確認する

### Implementation for User Story 3

- [X] T019 [US3] `.claude/hooks/guard_bash.py` に secret の判定を実装し、T018 を通す(research R3 の表のパターン。`irreversible` を先に判定する)
- [X] T020 [US3] 運用者の確認を得てから、`gh api -X PATCH repos/nananastuinfo-gif/default_aidd` で `security_and_analysis.secret_scanning.status` と `security_and_analysis.secret_scanning_push_protection.status` を `enabled` にし、quickstart.md 3-1 の結果を `specs/002-principle-checks/quickstart.md` に記録する(research R7、憲章 VI)
- [X] T021 [P] [US3] `kit-dev/roadmap.md` の「雛形コピー方式の注意点と対策」の表に、「派生先で push protection が無効のまま」→「派生時の手順に secret scanning と push protection の有効化を含める(フェーズ 4)」の行を追加する

**Checkpoint**: 自動テストが通り、開発用リポジトリで push protection が有効

---

## Phase 6: User Story 4 - 既定ブランチ上でのコミットに警告が出る (Priority: P4)

**Goal**: 既定ブランチ上のコミットで警告と作業ブランチの作り方を示し、コミットは止めない(FR-010、FR-011)

**Independent Test**: quickstart.md 2-9、2-10

### Tests for User Story 4

- [X] T022 [US4] `.claude/hooks/tests/test_guard_bash.py` に main-commit のテストを書く: (a) 既定ブランチ上の `git commit` で `permissionDecision` を返さず、`systemMessage` と `additionalContext` に警告と作業ブランチの作り方(命名規則、`git switch -c <NNN>-<short-name>`)が含まれる、(b) 作業ブランチ上では何も出力しない、(c) `refs/remotes/origin/HEAD` が `origin/trunk` を指すリポジトリでは `trunk` を既定ブランチとして扱う(FR-011)、(d) 既定ブランチ上で secret にも該当する場合は `deny` を返す(強い動作を優先)。実行して失敗を確認する

### Implementation for User Story 4

- [X] T023 [US4] `.claude/hooks/guard_bash.py` に main-commit の判定を実装し、T022 を通す(T005 で `systemMessage` が表示されないと分かった場合は、`additionalContext` に「運用者にこの警告を伝えること」を含める)

**Checkpoint**: 自動テストが通る

---

## Phase 7: User Story 5 - 未解決の不明点を残したまま計画に進むと警告される (Priority: P5)

**Goal**: `/speckit-plan` の開始時に、仕様に未解決の `[NEEDS CLARIFICATION]` があれば警告する(FR-012)

**Independent Test**: quickstart.md 2-11、2-12

### Tests for User Story 5

- [X] T024 [US5] `.claude/hooks/tests/test_speckit_gate.py` に plan のテストを書く(一時ディレクトリに `specs/` とブランチを用意する): (a) `.specify/feature.json` の `feature_directory` の `spec.md` を対象にする、(b) `feature.json` がなければ現在のブランチ名と同名の `specs/<ブランチ名>/spec.md` を対象にする、(c) 本文の未解決の不明点を行番号付きで `systemMessage` と `additionalContext` に示し、`/speckit-clarify` で解消すること、続行する場合は理由を plan.md の Constitution Check に記録することを含める、(d) コードブロックとインラインコードの中の語は数えない(`specs/002-principle-checks/spec.md` の実ファイルで警告が出ないことも確認する)、(e) 不明点がなければ何も出力しない、(f) 対象機能を特定できなければ、その旨を `systemMessage` に示す、(g) どの場合も止めない。実行して失敗を確認する

### Implementation for User Story 5

- [X] T025 [US5] `.claude/hooks/speckit_gate.py` に plan の仕様ゲートを実装し、T024 を通す

**Checkpoint**: 自動テストが通る

---

## Phase 8: User Story 6 - CLAUDE.md だけで日々の進め方とチェックが分かる (Priority: P6)

**Goal**: CLAUDE.md に日々の進め方と各チェックの一覧を載せる(FR-018〜020)

**Independent Test**: quickstart.md 4

### Implementation for User Story 6

- [X] T026 [US6] `CLAUDE.md` を contracts/claude-md.md の章立て 1〜5(はじめに、作業の始め方、ブランチ、人間の承認が必要な節目、コミットと PR)で書き直す。冒頭の「全体の整備はフェーズ 2 で行います」を取り除き、ブランチの節に data-model.md の命名規則と、間違えて既定ブランチにコミットしたときの移し方を書く
- [X] T027 [US6] `CLAUDE.md` に章 6「自動チェックの一覧」を書く: data-model.md のチェックの表(ID、確認する内容、契機、動作、根拠、外し方と記録先)を基に、止められた・警告されたときの対処、再帰的な削除はすべて確認の対象であること、チェックが実行できなかったときの対処(python3 の確認と、一時的に外す場合は理由を PR に記録すること)を含める
- [X] T028 [US6] `CLAUDE.md` に章 7「GitHub 側の設定」(ブランチ保護、secret scanning と push protection、派生プロジェクトで有効にする `gh api` の手順)と章 8「改善提案」(現在の記述をそのまま維持)を書く
- [X] T029 [US6] `CLAUDE.md` を憲章 `.specify/memory/constitution.md` と突き合わせ、矛盾する記述や MUST/MUST NOT の言い換えがないことを確認する

**Checkpoint**: CLAUDE.md だけで 5 つのチェックの内容・理由・対処が分かる

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: 全体の確認、受け入れ検証、改善ループの完了

- [X] T030 `python3 -m unittest discover -s .claude/hooks/tests -v` を実行し、すべて成功することを確認する
- [X] T031 [P] 各 hook の実行時間を測り、1 回 1 秒未満であることを確認する(plan.md の Performance Goals)。結果を `specs/002-principle-checks/quickstart.md` の手順 1 に追記する
- [X] T032 [P] 静的解析として、`python3 -m py_compile .claude/hooks/*.py .claude/hooks/tests/*.py` で構文を検査し、`.claude/settings.json` を `python3 -m json.tool` で検証し、`.specify/extensions.yml` を読み込めることを確認する(plan.md の Constitution Check V)
- [X] T033 [P] 各 hook のメッセージを見直し、「何を検出したか」「なぜ(憲章の該当箇所)」「どうすればよいか」「正当に外す方法」の順になっていることを確認する(FR-013、research R6)
- [X] T034 コミットして push し、運用者がこのブランチの作業ディレクトリで Claude Code を起動できる状態にする
- [X] T035 運用者がこのブランチの作業ディレクトリで Claude Code を起動し、quickstart.md 手順 2(2-1〜2-16)と手順 3-2 を実施して記録欄に書く。手順 2 はすべて使い捨てのクローンで行い、作業中のリポジトリの既定ブランチにコミットしない(憲章「ブランチ運用」。作業中のリポジトリで main に切り替えると hooks のスクリプトがなく Bash が止まるため)。2-16 は新しいクローンで行う(FR-017)。2-1 用のテスト Issue、検証で作る一時ブランチ・コミット・クローンは、運用者の確認を得てから作成・削除する
- [X] T036 T035 で期待どおりでなかったケースがあれば修正し、該当するテストを追加して T030 を再実行する
- [ ] T037 quickstart.md 手順 4(CLAUDE.md の確認)を運用者と行い、結果を記録する
- [ ] T038 `kit-dev/roadmap.md` のフェーズ 2 の状態を「完了」にし、最終更新日を更新する
- [ ] T039 改善提案 #8 に、反映内容(git 拡張の導入と命名規則)を `docs/improvement-loop.md` の書式で記録する。PR の「関連 Issue」に `Closes #8` と `Closes #11` を書き、振り返り 3 項目を記入して PR を作成する(SC-006)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 依存なし。T005 は運用者の作業が必要
- **Foundational (Phase 2)**: Setup の完了(特に T005・T006 の結果)に依存し、すべてのユーザーストーリーをブロックする
- **US1(Phase 3)と US5(Phase 7)**: どちらも `speckit_gate.py` を変更するため、US1 → US5 の順に行う
- **US2(Phase 4)→ US3(Phase 5)→ US4(Phase 6)**: どれも `guard_bash.py` を変更し、判定の優先順位(irreversible → secret → main-commit)を順に積み上げるため、この順に行う
- **US1 系列と US2 系列**: 変更するファイルが異なるため、Foundational の後は並行できる
- **US6(Phase 8)**: 各チェックの最終的な動作を書くため、US1〜US5 の後に行う
- **Polish(Phase 9)**: すべてのユーザーストーリーの完了後

### Within Each User Story

- テストを先に書き、失敗を確認してから実装する(憲章 V)
- 各ストーリーの完了時に、それまでのテストがすべて通ることを確認する

### Parallel Opportunities

- T003 と T004(異なるファイル)
- T009 と T010(異なるファイル)
- Foundational の後、US1(`speckit_gate.py`)と US2(`guard_bash.py`)
- T021(`kit-dev/roadmap.md`)は US3 の他のタスクと並行できる
- T031、T032、T033

---

## Parallel Example: Foundational の後

```text
# speckit_gate.py の系列と guard_bash.py の系列を並行して進める
Task: "T012 [US1] test_speckit_gate.py に specify のテストを書く"
Task: "T015 [US2] test_guard_bash.py に irreversible のテストを書く"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1: Setup(git 拡張の導入、未確定事項の確認)
2. Phase 2: Foundational(共通処理と設定)
3. Phase 3: User Story 1(作業ブランチ。改善提案 #8 の中心)
4. **STOP and VALIDATE**: quickstart.md 2-1〜2-3 を運用者のセッションで確認する

### Incremental Delivery

1. Setup + Foundational → hook が何もしない状態で登録される
2. US1 → 作業ブランチの案内(#8)
3. US2 → 取り消しが困難な操作の確認(憲章 VI)
4. US3 → 機密情報の停止と push protection(憲章 VI)
5. US4 → 既定ブランチの警告
6. US5 → 仕様ゲートの警告
7. US6 → CLAUDE.md
8. Polish → 受け入れ検証、PR、#8 の完了

各ストーリーの完了時に自動テストが通る状態でコミットする。Claude Code 上での確認は、運用者のセッションの
起動回数を減らすため、T005(実装前)と T035(実装後)の 2 回にまとめる。
