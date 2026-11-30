# Specification Quality Checklist: 種別ごとのテンプレート

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-01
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

- Spec Kit・plan/tasks テンプレート・CLAUDE.md への言及は、このフェーズの対象(雛形の標準そのもの)であり、
  実現手段の指定ではないため実装詳細とみなさない。Spec Kit への載せ方は FR-007 で計画時の調査に委ねている。
- 不明点は推測で埋め、Assumptions に記録した(ADR の置き場所・採番、一巡の題材の規模、報告資料本体の形式)。
  `/speckit-clarify` で確認する候補: 3 種別の一巡を独立した機能ディレクトリ(Issue・ブランチ付き)で行うか、
  このフェーズの検証記録の中で行うか。
