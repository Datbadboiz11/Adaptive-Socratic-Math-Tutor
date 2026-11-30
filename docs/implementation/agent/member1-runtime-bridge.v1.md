# Member 1 runtime bridge proposal (draft)

Status: design only. `AGENT_PIPELINE_ENABLED` is not wired into production code by this change. The current Phase 3/4 runtime remains authoritative until the adapter and transaction requirements below have implementation and regression coverage.

## Current boundary

`backend/app/tutor_service.py::process` prepares a turn with `app.tutor.run_graph`, then writes the turn, BKT observation, mastery history, delivery, and opportunity update in a database transaction. `backend/app/agent/graph.py` is a separate graph whose `TutorEngine` owns a `StudentState` checkpoint and can run with in-memory services or `approved_services`. Its state is not currently loaded from the database session row by `tutor_service`.

Calling `TutorEngine.turn()` directly from `process` would create two state owners. The Agent graph's `KnowledgeObserver` and checkpoint must therefore be adapted before the Agent can replace the current pipeline; otherwise a retry could checkpoint policy state while the relational transaction rolled back.

## Contract decisions for §7

1. **Hint range:** Agent contract is 0–4 (`HintLevel`); legacy public/session contract remains 0–3. Keep legacy 0–3 while the flag is off. Enabling the Agent path requires a versioned API/session migration and UI compatibility decision for level 4.
2. **Assessment:** keep `final_answer_only: bool` on `AssessmentView`. It is adapter metadata describing the shape of the student's submission. It must not alter the SymPy validator's `assessment_status`, `first_error_step`, or misconception result.
3. **`diagnose`:** treat it as assistance for BKT eligibility conservatively. It raises support/assistance state even though the hint level remains 0; it does not count as an independent observation. This must be represented separately from the number of hints delivered.
4. **Readiness:** compute it in the deterministic `readiness` graph node with `compute_readiness`; the proposer cannot write or override readiness.
5. **`return_stack` and support state:** make the relational session snapshot the durable source of truth and persist them in a versioned `agent_state` JSONB field on `sessions`, in the same transaction as turn/state-version commit. A LangGraph checkpoint may hold transient node progress, but it must not become a second independently committed source of the learner's current support state.

## Proposed feature-flag patch

Add a strict boolean parser in `tutor_service.py`:

```python
def agent_pipeline_enabled() -> bool:
    value = os.getenv("AGENT_PIPELINE_ENABLED", "false").strip().lower()
    if value not in {"true", "false"}:
        raise ValueError("AGENT_PIPELINE_ENABLED must be true or false")
    return value == "true"
```

Then make one pipeline selection point immediately before preparation:

```python
if agent_pipeline_enabled():
    prepared = run_agent_database_adapter(state, thread)
else:
    prepared = tutor.run_graph(state, thread)
```

`run_agent_database_adapter` is a required bridge module, not a direct call to `TutorEngine.turn`. It must:

- hydrate `StudentState` from the locked DB snapshot: current opportunity/problem/skill, `state_version`, hint/support state, prior submissions/assessment, BKT summary, hypotheses, attempted problems, and `return_stack`;
- build `Services` from the same bounded `math_validator.validate_bounded`, DB-backed approved KG/RAG/problem tools, and response verifier used by the legacy runtime;
- translate `AssessmentView` to/from the existing assessment object while preserving validator fields, including `final_answer_only` and reason codes;
- run `observe` as a pure eligibility/preview step. The existing `tutor_service.operation` remains the sole writer of `observations` and `mastery_history`;
- map the graph result to the existing `prepared` shape (`validation`, `policy`, `response`, `retrieval`, and selected content receipt) so the current atomic commit remains the only commit path;
- use `state_version` optimistic locking; an old snapshot returns the existing recoverable 409 response;
- avoid writing a committed graph checkpoint before the DB transaction succeeds. Either make checkpoint persistence participate in the same transaction or reconstruct graph input from the committed DB snapshot on retry.

## Rollout and compatibility

- Default is `AGENT_PIPELINE_ENABLED=false`; unset, empty, or invalid values must not silently enable the new path.
- Phase 3/4 tests continue through `tutor.run_graph` when disabled. The flag-on path needs adapter contract tests, idempotency/retry tests, and the named Phase 3/4 suites before activation.
- Enable only after Member 2's review packages and the DB-backed Agent tools can serve the same problem IDs. Member 1's draft task kinds `square_root`, `rational_simplify`, `rational_equation`, `linear_substitution`, `linear_function_sign`, and `quadratic_sign` are not all in the current public `AuthoringMathTask` / `assessment_modes.TASK_KINDS`; those kinds must remain blocked from DB seed and Agent retrieval until runtime validators and public contracts support them.
- Rollback is setting the flag to `false`; no DB data migration may be required for that rollback.

## Seed behavior

`build_member1_release.py --seed` performs a complete preflight over all 13 packs before opening a DB connection. It refuses the entire seed if any task kind is not accepted by the current public/runtime checker, so it cannot leave a partially loaded batch. At present this is expected to reject unsupported Member 1 kinds. After the public checker contract is extended and reviewed, the same command seeds all supported rows in one transaction. If export succeeded but PostgreSQL was unavailable, `--seed-existing <release-dir>` verifies the release hashes and review provenance and retries only the seed step.
