# Staging rollout note

This note was written after reading the evidence file and running the validator, and it summarizes what the source says about the staging rollout. According to the file evidence.md, which was consulted for this note, the validator was run and the following findings were produced.

## Results

The validator found that all 12 staging checks passed on 2026-09-24. The source also states that approval covers staging only, as the file shows. Production recovery time is unknown in the evidence, so nothing here concludes that production is ready.

## Operations

To restart the staging stack, run `scripts/restart-staging.sh`. Run it again only after the previous run has exited. Restart only when the health check at https://staging.example.com/health reports unhealthy.

## Evidence

The evidence is in [evidence.md](evidence.md). It lists the checks, the approval scope and the recovery-time gap. Readers who need to confirm any claim above should open that file rather than rely on this note, since the file is the single record of what was observed during the rollout.
