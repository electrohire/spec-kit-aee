# Specs and their evidence records

Each specification directory under `specs/` carries, beside its spec
documents, the AEE outputs produced when the spec itself was assessed:
`assessment.json`, `claims.json`, and their `-after-implement`,
`-amendment`, and `-phase-1` variants where they exist.

Those committed JSON files are the specs' evidence record of record.
They are generated outputs, but they are kept in the repository on
purpose: they are the historical record of what the engine found and
what was claimed at each stage of the spec's life, and later work cites
them rather than re-deriving them. No test or script reads them; their
role is evidentiary, not operational. Do not delete them as generated
debris, and do not edit them by hand — a changed record comes from
re-running the assessment that produced it.
