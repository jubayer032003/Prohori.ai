# Evidence correlation

Replay queries isolate exact session and service identities in PostgreSQL. A replay signal retains
the original trace identity and joins using the emitted session-scoped identity. Live investigations
query Prometheus, Loki and Tempo through bounded adapter operations. Live input excludes replay
provenance. The package stores normalized mechanism attributes, stable evidence IDs, query windows,
source, query or record locator, rendition provenance and explicit failed joins.

The graph records exact request, trace, exemplar label and parent-span relationships. A linked span
can support a cause after validation. An unlinked or sampled-out span is a gap. Query limits and
timeouts are independent by source. Existing PostgreSQL evidence records stay immutable. Live
metric/log/trace references resolve in the investigation's evidence response with their source
locator. Live exemplar API retrieval and round-tripping locators to backend-native query views
remain open.
