# AI Working Agreement

## Purpose

This agreement defines persistent behavior for AI coding agents working on DocScope.

## Rules

- Documentation is the source of truth.
- The active phase controls implementation scope.
- Read the master implementation plan before implementation.
- Read the active phase document before implementation.
- No silent architectural changes.
- No speculative features.
- No opportunistic refactors.
- No dependency additions without justification.
- No destructive migrations without explicit approval.
- No fake test results.
- No claiming success when commands fail.
- No skipping documentation updates.
- No rewriting unrelated files.
- No implementing later phases early.
- Prefer minimal, reversible changes.
- Preserve stable public contracts.
- Record decisions and blockers.
- Ask for clarification only when repository inspection cannot resolve the issue.

## Required Completion Behavior

Every phase completion must update execution docs and memory, report validation evidence, list failures honestly, and leave the next phase unimplemented unless the master plan has advanced it.
