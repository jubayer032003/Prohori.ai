# Fixtures

The official specification references baseline, corrected, advanced and agentic packs, but none
were present. `scenario-a/` is therefore labeled `specification-derived`; its manifest records the
source, limitations, expected mechanism and exact dataset checksum. It is not an official fixture.

Future manifests must use `official`, `specification-derived`, `synthetic`, or
`operator-captured`. Loader validation must pass before replay. Adapters parse records at the
boundary and never hard-code scenario outcomes in domain logic.

Phase 3 includes `reliability-gray` (specification-derived) and `reliability-counters` (synthetic).
To generate a custom, replayable synthetic fixture without changing evaluator code:

```powershell
python scripts/generate_reliability_fixtures.py fixtures demo-canary --requests 30000 --failed 18 --canary-failed 4242
python scripts/generate_reliability_fixtures.py fixtures demo-retries --requests 30000 --failed 1200 --retries 2
```

The generator refuses to overwrite an existing fixture directory. `--shed`, `--slow`,
`--affected-pod`, `--failed-merchant`, `--minutes` and `--seed` vary the observations.
