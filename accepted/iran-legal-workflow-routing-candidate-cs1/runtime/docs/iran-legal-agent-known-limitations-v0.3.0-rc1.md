# Known limitations — v0.3.0-rc1

1. This is a deterministic staging implementation.  It does not fetch laws,
   run a scheduler, or claim always-current coverage.
2. All 38 official-source adapter families remain `Pending`; no public,
   retrieval, historical, or runtime source access is enabled here.
3. The source-freshness mechanism detects byte changes only.  It does not
   decide whether a change amends, repeals, suspends, annuls, corrects, or is
   legally effective.
4. A full current-law conclusion still requires official source identity,
   complete rendition, temporal/version/effect facts, jurisdiction/rank/span
   fit, counter-authority handling, and required Human review.
5. Actual-model, qualified Human legal, live official-source, ChatGPT live,
   production, court, filing, police, account, signature, payment, and
   evidence-alteration acceptance are all Pending or out of scope.
6. The new CLI records/inspects local snapshots only; it never pulls a source.
7. An external scheduler, if later authorized, is a separate deployment with
   its own identity, credentials, rate limits, locking, monitoring, incident
   response, backup/retention, and acceptance evidence.
8. The system does not assert complete coverage of every field of Iranian law.
   The previous coverage registry still contains partial/route-only areas.
