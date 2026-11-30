# Implementation Plan: 原則を守るための自動チェック

**Branch**: `002-principle-checks` | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-principle-checks/spec.md`

## Summary

憲章の原則のうち機械的に判定できる 5 つ(作業ブランチ、取り消しが困難な操作、機密情報、既定ブランチでの
コミット、仕様ゲート)を、Claude Code の hooks・permissions 設定と Spec Kit の git 拡張で自動チェックし、
日々の進め方と各チェックの対処を CLAUDE.md にまとめる。端末からの push での機密情報は GitHub の
push protection で止める。

主な設計判断(詳細は [research.md](research.md)):

- 作業ブランチは Spec Kit の git 拡張で作り、名前は `<Issue 番号を 3 桁にゼロ埋め>-<短い名前>`、
  仕様ディレクトリも同じ名前にする(R1)。
- Bash の実行前に 1 本の hook(`guard_bash.py`)でコマンドを解析し、取り消しが困難な操作は確認、
  機密情報を含むコミットは停止、既定ブランチでのコミットは警告する(R2〜R4)。代表的な書き方は
  `permissions.ask` にも登録して二重にする。
- Spec Kit のコマンド開始時に別の hook(`speckit_gate.py`)で、specify では命名規則を伝え、plan では
  未解決の不明点を警告する(R5)。
- Bash の hook は失敗時に操作を止める(`onFailure: "block"`)。依存は python3 標準ライブラリ・git・gh のみ(R6)。

## Technical Context

**Language/Version**: Python 3(標準ライブラリのみ。hook スクリプトとテスト)、JSON(Claude Code 設定)、
YAML(Spec Kit 拡張の設定)、Markdown(CLAUDE.md)

**Primary Dependencies**: Claude Code 2.1.295 以降(hooks の `onFailure` のため。UserPromptExpansion の
対応バージョンは未確認で、quickstart 手順 0 で動作を確認する)、
Spec Kit CLI 1.2.6 と git 拡張 v1.0.1、git、GitHub CLI(`gh`)

**Storage**: N/A(逸脱の理由はコミットメッセージ・plan.md・PR に記録)

**Testing**: `python3 -m unittest`(hook の入出力の自動テスト)、quickstart.md の受け入れシナリオを
Claude Code 上で実施(SC-001 の 10 ケース以上)

**Target Platform**: Linux / macOS / WSL 上の Claude Code(CLI)。GitHub.com の public リポジトリ

**Project Type**: プロセスキット(Claude Code の設定 + hook スクリプト + ガイド文書)

**Performance Goals**: hook 1 回の実行が 1 秒未満(毎回の Bash 実行の前に動くため、作業を妨げない)

**Constraints**: 追加のインストール不要(FR-016)。設定はコミットで派生プロジェクトに引き継がれる(FR-017)。
止める・警告するときは理由と対処を示す(FR-013)

**Scale/Scope**: 運用者 1 人。チェック 5 種、hook スクリプト 2 本

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

対象: 憲章 v1.1.0。本機能のタスク種別は「システム開発」。

| 原則 | 判定 | 根拠 |
|------|------|------|
| I. 目的・成功基準の先行定義 | 合格 | 承認済み(2026-11-30)の spec に目的・スコープ・測定可能な成功基準があり、未解決の不明点は 0 件 |
| II. タスク種別に応じたプロセス選択 | 合格 | システム開発として Spec Kit の流れに従う。不明点 1 件は specify の中で運用者に確認して解消したため、`/speckit-clarify` は省略する(理由をこの表に記録し、計画の承認時に Issue #11 にも記録する) |
| III. 根拠に基づく判断と検証可能性 | 合格 | 判断は research.md に出典付きで記録し、事実と推論を区別した。ドキュメントで確認できなかった 4 点は「実装時に確認する未確定事項」として明示し、quickstart の手順 0 で確認する |
| IV. 小さく段階的に進める | 合格(複雑さを記録) | ブランチ作成は既存の拡張を使い、独自コードは hook 2 本に限る。hook と `permissions.ask` の二重化、拡張の導入は Complexity Tracking に理由を記録 |
| V. テストと品質ゲート | 合格 | hook の入出力テストを実装より先に書き、失敗を確認してから実装する(R8)。静的解析は、追加の依存なしで使える構文検査(`python3 -m py_compile`)と設定ファイルの構文検証(`python3 -m json.tool`)を行う(T032)。リンター・型チェッカーは追加のインストールが必要で FR-016 に反するため使わない(下の「解釈に頼った判定」に記録) |
| VI. 人間による判断と承認 | 合格 | 本計画は承認後に tasks へ進む。push protection の有効化(公開リポジトリの設定変更)と、検証で作る一時ブランチ・コミットの削除は、実行前に運用者の確認を得る |
| VII. トレーサビリティと知識の蓄積 | 合格(解釈あり) | 成果物はすべて Git 管理。決定は research.md に「決定・理由・代替案」の形で記録する(下表) |

### 解釈に頼った判定

> 原則の文言どおりに読むと違反になり得るのに、解釈によって合格にした原則は、ここに必ず明記する。
> 明記しないまま合格にしてはならない。該当がなければ「なし」と書く。(default_aidd #9)

| 原則 | 文言どおりに読んだ場合の懸念 | 採用した解釈 | 解釈の根拠 |
|------|------------------------------|--------------|------------|
| 開発ワークフロー「ブランチ運用」(既定ブランチへ直接コミットしてはならない、MUST NOT) | main 上でのコミットを止めず警告だけにすると、MUST NOT を機械的に担保していないことになる | 「既定ブランチへのコミット」はリモートの既定ブランチへの反映を指し、それは GitHub のブランチ保護(PR 必須、管理者にも適用)で機械的に防いでいる。ローカルの hook は早く気づくための補助とする | 2026-11-30 の運用者の判断(spec の Assumptions)。ブランチ保護の設定は `kit-dev/roadmap.md` の前提の表に記録済み |
| VII(重要な意思決定は決定記録(ADR 形式等)として残す) | ADR ファイルを作らず research.md に判断を書くと、ADR の要件を満たさない可能性がある | research.md の各項目を「決定・理由・検討した代替案」の形式で書き、ADR 相当の決定記録とする。ADR の専用テンプレートはフェーズ 3 で整備する | 憲章が「ADR 形式等」と形式を限定していないこと。フェーズ 1 も同じ扱いで承認された |
| V(テスト・静的解析(リンター/型チェック等、該当する場合)を通過しなければマージしない) | リンター・型チェッカーを使わないと、静的解析の要件を満たさない可能性がある | 「該当する場合」の範囲を、追加の依存なしで実行できる検査(構文検査と設定ファイルの構文検証)とする | FR-016(追加のインストールを求めない)は運用者が Issue #11 で定めた制約であり、憲章 V も静的解析を「該当する場合」に限っている。hook は python3 標準ライブラリのみの小さなスクリプトである |
| FR-017(設定はコミットで派生プロジェクトに追加作業なしで引き継がれる) | push protection はリポジトリ設定のため、派生プロジェクトでは追加の作業が必要になる | push protection は FR-017 の例外とし、派生時の手順で扱う。コミットで引き継がれる hook・設定は FR-017 を満たす | spec の Assumptions に例外として明記し、運用者が Clarifications Q1 で選んだ案 B の前提である |

## Project Structure

### Documentation (this feature)

```text
specs/002-principle-checks/
├── plan.md              # This file
├── research.md          # Phase 0: 調査と決定(R1〜R8)
├── data-model.md        # Phase 1: チェック・命名規則・逸脱の記録
├── quickstart.md        # Phase 1: 受け入れ検証の手順と記録欄
├── contracts/
│   ├── hooks.md         # hook の入出力
│   └── claude-md.md     # CLAUDE.md の構成
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2(/speckit-tasks で作成)
```

### Source Code (repository root)

```text
.claude/
├── settings.json                 # 新規: hooks と permissions.ask(コミット対象)
├── hooks/
│   ├── guard_bash.py             # 新規: irreversible / secret / main-commit
│   ├── speckit_gate.py           # 新規: specify の案内 / plan の仕様ゲート
│   ├── _common.py                # 新規: 入出力・git 操作の共通処理
│   └── tests/
│       ├── test_guard_bash.py
│       └── test_speckit_gate.py
└── skills/
    └── speckit-git-*/            # 追加: git 拡張の導入で作られる skill(5 つ)

.specify/
├── extensions.yml                # 追加: git 拡張の hook 登録(自動コミット hook は無効化)
└── extensions/git/               # 追加: git 拡張本体と git-config.yml

CLAUDE.md                         # 全面改訂(contracts/claude-md.md の構成)
kit-dev/roadmap.md                # 更新: 派生時の手順に push protection の有効化を追記
```

**Structure Decision**: Claude Code が読み込む場所(`.claude/`)に設定とスクリプトをまとめ、テストも
その下に置く。派生プロジェクトの `src/` や `tests/` と混ざらず、`kit-dev/` の外なので配布物に含まれる。

## Complexity Tracking

| 複雑さ | 必要な理由 | より単純な案を採らない理由 |
|--------|------------|----------------------------|
| hook と `permissions.ask` の二重化(R2) | hook はフラグの順序や `git -C` に強い。`ask` ルールは bypassPermissions・auto mode でも確実に確認を求める | どちらか一方では、書き方の揺れか権限モードのどちらかに弱くなる |
| Spec Kit の git 拡張の導入(R1、skill 5 つと設定が増える) | ブランチの作成・同名ブランチ・Git のない環境の扱いが実装済みで、Spec Kit と一緒に保守される | 独自の hook で作ると同じ処理を自前で書いて保守することになる。手順書への記載だけでは #8 の「忘れやすい」が解決しない |
| hook スクリプト 2 本 + 共通モジュール | Bash の実行前と Spec Kit のコマンド開始時で契機と入力が異なる | 1 本にまとめると入力の判別が複雑になる。共通処理を分けないと重複する |
