# Specification Quality Checklist: 原則を守るための自動チェック

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-11-30
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- Claude Code の hooks・permissions、CLAUDE.md、`/speckit-*` コマンド、git・bash・python3 への言及は、
  運用者が Issue #11 で決定済みの前提条件(Assumptions に記載)であり、実現手段の選択ではないため
  実装詳細には当たらないと判断した。hooks の種類やスクリプトの構成、検出パターンの具体は `/speckit-plan` で決める。
- [NEEDS CLARIFICATION] は 1 件(FR-009: 機密情報チェックの対象範囲)あったが、2026-11-30 に運用者の回答(案 B: Claude Code のチェック + GitHub の push protection)で解消した。
- 以下は合理的な既定値として Assumptions・FR に記載したもので、運用者の確認が望ましい:
  - 命名規則は Issue 番号を先頭に置く形(例: `11-principle-checks`)。仕様ディレクトリの連番とは独立
  - Issue 番号が分からないときは、仕様の作成前に運用者へ確認する(FR-002)
  - 確認を求める操作に「作業内容を破棄する操作」(未コミットの変更の破棄、履歴の強制的な巻き戻し)を含める(FR-005)
  - 機密情報の検出は代表的な形式のパターンに基づく簡易的なもの
- 検証は 2 回目(不明点の解消後)で全項目合格。
