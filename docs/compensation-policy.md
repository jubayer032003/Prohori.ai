# Compensation policy

When simulated sync fails before application, discard the Saga's own staged desired state only
if its revision and owner still match. The transaction records the compensation. A concurrent
revision, incompatible autonomy or emergency stop leaves the state held and requires review.

After successful application, persistent symptoms or missing evidence do not restore the degrading
revision. Investigation and escalation are separate from a new compensating action. A subsequent
configuration mutation requires renewed authorization.
