# Fixtures

The official specification references baseline, corrected, advanced and agentic packs, but none
were present. `scenario-a/` is therefore labeled `specification-derived`; its manifest records the
source, limitations, expected mechanism and exact dataset checksum. It is not an official fixture.

Future manifests must use `official`, `specification-derived`, `synthetic`, or
`operator-captured`. Loader validation must pass before replay. Adapters parse records at the
boundary and never hard-code scenario outcomes in domain logic.
