# ADR 0003: Replay Semantics

## Status

Accepted.

## Context

The product needs reproducibility, but OCR engines, VLMs, and LLMs are often nondeterministic or externally controlled.

## Decision

DocScope replay means deterministic reconstruction from captured artifacts and locked versions. Provider reruns create new runs and cannot be called exact replay.

## Consequences

- Raw and normalized artifacts are mandatory for production traces.
- Dataset versions, ground-truth sets, prompt versions, validator versions, metric-definition versions, and plugin versions are mandatory for benchmark reproducibility.
- Reports must disclose partial replay when artifacts expire under retention policy.
