# Access control for Coherent-RAG (implemented, tested, and honestly scoped)

## What this is, and is not
A **library-level** document access control, per-principal spend limits and an audit log. **There is no login, no server and no user
store.** The caller (your app, a gateway, SSO) must establish who the user is and pass a `Principal(user_id, groups)`. Nothing here
authenticates anyone. `principal=None` is the trusted batch path (no filtering) and is what every earlier experiment used.

## Design
| Piece | How it works | Test that fails if it breaks |
|---|---|---|
| Permissions | `doc_acl(doc_id, grp)` table in the registry. A document is visible if it has a row for `public` or one of the principal's groups. **A document with no rows is hidden** (fail closed). `apply_acl(registry, rules)` sets rows from glob rules (first match wins) and reports unmatched docs | `test_apply_acl_first_match_wins_and_reports_unmatched`, `test_doc_without_acl_is_hidden...` |
| Filtering | Done in retrieval, **before** the 20-candidate cut, so a restricted user still gets k chunks. Permissions are read from the registry at query time, so revoking access needs no index rebuild | `test_restricted_best_match_is_never_returned_and_k_is_still_filled`, `test_filter_happens_before_the_candidate_cut` (verified to fail when I moved the filter after the cut), revocation test |
| Cache | **Unchanged key**: question + ids/hashes of the retrieved (filtered) chunks. Because retrieval is filtered first, anyone who gets a cache hit was allowed to see every chunk behind it; users with identical visibility share hits safely, different visibility never does; revocation needs no purge | `test_cache_never_leaks_across_visibility_but_shares_within_it` |
| Spend | `Budget(max_usd, max_escalations)` per principal. Spend is checked before every model call and raises `BudgetExceeded` (fail closed). An exhausted escalation allowance keeps the cheap draft (`escalation_budget_exhausted`) instead of erroring | `test_budget_blocks_spend_and_escalation_allowance_keeps_draft` |
| Audit | `AuditLog(path)`: one JSON line per call with time, user id, SHA-256 of the question (not its text), chunk ids, tier, cache hit, cost | `test_audit_log_has_query_hash_not_text` |
| Ingestion | Symlinks that resolve outside the corpus root and files over 2 MB are skipped and counted | `test_ingest_skips_symlink_outside_root_and_huge_files` |

## A real bug found on the way (fixed)
With `retry_k` on, the pipeline stored the answer under the hashes of the **first top-5** even though the answer was built from the
retry's top-12. Editing a chunk that only the retry saw would not invalidate the cached answer, and a user who could not see that chunk
could be served an answer built from it. Fix: the cache key is recomputed from the final context before storing, so retried answers never hit
the top-5 key (safe failure). Regression test `test_retried_answers_do_not_hit_the_cache_under_the_top5_key` fails without the fix (checked).
No published number changes: every retry experiment ran with `cache=None`.

## Measured demo (free, no model calls): `eval/acl_demo.py`, `results/acl_demo.json`
The 11 corpus projects were split into three groups (infra: 9 docs, libs: 9 docs, boot: 3 docs) plus a principal with no groups. Every question
of the real set (130 answerable) and the hard set (97) was run as each principal.

| Principal | Restricted chunks returned (real + hard) | Recall@5 real, filtered vs unfiltered (visible-gold questions) | Hidden-gold chunks in top 5 |
|---|---|---|---|
| infra | 0 of 1135 | 86.0% vs 88.0% (n=50) | 0 |
| libs | 0 of 1135 | 96.6% vs 96.6% (n=59) | 0 |
| boot | 0 of 1135 | 90.5% vs 90.5% (n=21) | 0 |
| no groups | 0 (nothing returned) | n/a | 0 |

Hard set (visible-gold questions): infra 43.9% vs 43.9%; libs 58.1% vs 58.1%; boot 53.8% vs 46.2% (n=13).
- "0 restricted chunks" is guaranteed by construction; measuring it checks the implementation, not the idea.
- Filtering does not systematically cost recall: it was equal on 5 of 6 comparisons, higher once (fewer competing chunks) and 1 question
  lower once (infra, real set: reordering after the filter changed the fusion). These are tiny samples; do not read a trend into them.

## Known limits (not fixed)
- **Side channel:** BM25 term statistics and the embedding index are built over *all* documents, so scores carry a little statistical
  information about restricted content. Per-group indexes would remove it.
- **No authentication, rate limiting per user, or encryption at rest.** The SQLite file and the disk LLM cache are readable by anyone with
  filesystem access; the LLM cache holds responses derived from restricted chunks.
- **Prompt injection is separate:** see `docs/security-plan.md`; the citation check cannot detect injected claims, so ACLs limit *who sees which
  documents*, not whether a visible document is trustworthy.
- Filtering ranks the whole corpus then filters: exact and fine at about 1k chunks, needs per-group indexes or filtered ANN at scale.
- The group assignment in the demo is arbitrary; real ACLs would come from the organisation's own document permissions.
- Not claimed: that this system is secure.
