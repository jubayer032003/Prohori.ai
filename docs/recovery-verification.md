# Recovery verification

Cause removal checks exact applied fields and the desired/applied revision. Symptom recovery uses
the existing reliability evaluator over a complete post-change window. The configured default
hold is 300 seconds. The window must show eligible traffic, sufficient coverage, availability
meeting the configured objective, measured latency, and no triggered detection. Missing evidence
keeps verification open. When live ingestion is enabled, the worker uses a closed
minute at or before the configured observation lateness cutoff. The full hold begins after
the recorded sync. Persistent symptoms with retry attempts are reported for operator review.

A recorded verified result allows a separate named operator closure while the result is fresh
and the applied revision still matches. The closure includes the evaluation budget snapshot.
The result does not yet independently query mechanism-specific overflow rates. Full metastability
acceptance, granular merchant/replica recovery and a separately validated baseline remain open.
