# Generated Artifacts

Only artifacts reproducible through Make targets belong in `build/`, which
is excluded from Git and removed by `make clean`. Keep coverage reports and
lasting analysis under `docs/`, including the saved reports in `docs/reports/`.
Explicit coverage targets update those reports; ordinary `make` does not.

One-off experiment output and verification logs belong in ignored `artifacts/`
(or a temporary directory), not `build/`. Existing native verification logs
are retained under `artifacts/native-verification/`; their results and commands
are recorded in [native-runtime.md](native-runtime.md).

## Static Image

Source:

```sh
besmtool dump 2148 --start=01201 --length=017 --to-file=build/poplan.bin
```

Regenerate with:

```sh
make image
```

Expected size: 92,160 bytes.

## BEMSH Modules And Monitor Library

The editable recovered sources are tracked under [bemsh/](../bemsh/README.md).
`make bemsh` assembles all 140 through historical Monitor `*BEMSH` and creates
`build/bemsh/poplan.perso.bin`, the byte-identical reconstructed `poplan.bin`,
per-module decks/listings, and `verification.json`. All build artifacts can be
recreated by that Make target. Both BEMSH targets also assemble the shared
[src/bemsh-program.madlen](../src/bemsh-program.madlen) as a zero-length
`PROGRAM` importing `PSTART`. The saved `assemble-PROGRAM.*` files and
verification records confirm the default entry without a `*MAIN` card.
`make bemsh-recover` explicitly overwrites the
tracked sources from the image and annotated listing; it is not part of an
ordinary build. The system macro package is read from volume `2099`, zone
`0070`; its hash is included in the build verification record.

`make bemsh-test` saves historical comparisons and a load audit under
`artifacts/bemsh-tests/`. Ad-hoc terminal runs use `artifacts/bemsh/run-*/`.
The durable [rebuild report](reports/bemsh-rebuild.md) stays outside `build/`.

`make bemsh-code-audit` regenerates independent entry listings and `audit.json`
under `build/bemsh-code-audit/`, and the durable status matrix
[reports/bemsh-code-audit.md](reports/bemsh-code-audit.md). The
[recovery report](reports/bemsh-code-recovery.md) records the code/data corrections
and their evidence. The audit checks actual `КОНД` lines in both source variants.

`make bemsh-dubna` assembles the [Monitor source variant](../bemsh/dubna/README.md)
into `build/bemsh-dubna/poplan.perso.bin` with its launcher manifest
`poplan.perso.json`. Startup, exit and card input are assembled from source;
there is no image/object patch stage. `make bemsh-dubna-test` saves batch and
TELE results in `artifacts/bemsh-dubna-tests/`.

## Interactive Trace

Source:

```sh
tools/run-dispak.sh --bootstrap -t -t --coverage=build/quine.cov \
    poplan.b6 < quine.pop2 > build/quine.out 2> build/trace.quine
```

Regenerate with:

```sh
make trace
```

The trace is intentionally not committed. It is large, deterministic apart
from session output, and can be reproduced from the disk image and input.

## Listing, Call, And Dictionary Inventories

`make listing` invokes `disbesm6` with `poplan.sym` and the quine trace. Trace
addresses seed code discovery, while explicit symbols retain names for
confirmed routines not reached by that input.

`make calls` parses direct `vjm` instructions from the trace. It does not infer
indirect-call destinations. Its leaf/nonleaf column reports only whether
nested `vjm` execution was observed during traced invocations.

`make dictionary` combines decoded names from the listing with raw words from
the extracted image. Using the image is required because a tagged data word
can be a valid BESM-6 instruction encoding and may be rendered as code in the
listing.

## Historical Source Coverage

`make coverage-corpus` runs `quine.pop2` and the recovered `zone*.pop2`
sources separately, writing their output and coverage maps under `build/`.
`tools/summarize-coverage.py` produces `docs/reports/coverage-corpus.md` with
per-input word and halfword counts, exclusive contributions, and union
coverage.

The zone sources remain the inputs of record. `zone1222.pop2` and
`zone1223.pop2` contain only 7-bit bytes. In `zone1224.pop2`, lowercase Latin
KOI-7 characters and the `` `{|}~`` positions were mechanically converted to
UTF-8 Cyrillic with `tools/convert-koi7-lower.py`; uppercase POP-2 syntax and
other punctuation were left unchanged. POPLAN accepts the converted UTF-8
source with the same runtime behavior.

## Reproducibility Boundary

Volume `2148` is an external input and is not copied into this repository.
Record all semantic claims against:

- the extracted-image SHA-256;
- the `dispak`, `besmtool`, and `disbesm6` versions;
- the exact POP-2 input;
- the command that produced the trace or listing.

Volatile greeting and exit times are removed only when comparing program
output. They remain intact in raw traces and output files.
