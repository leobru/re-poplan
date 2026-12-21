# POPLAN through historical Monitor Dubna

Implemented 2026-12-19; trailing-space correction 2026-12-20.
Addresses are octal; counts are decimal.

The reconstructed PERSO contains actual `PROGRAM` and `POPLAN` object modules.
Monitor Dubna loads `PROGRAM` through `*EXECUTE`, links the monitor library
imports and runs POPLAN's original compiler and generated BESM code. The
implementation consists of a Madlen bridge and Python build/launch tools.
The original PERSO is unavailable; this records the reconstructed interface
and the behavior verified with the available POPLAN 2.1 image.

## Building and running

Requirements: `dispak`, `besmtool`, Python 3, volume 2148 and the reviewed
MONITOR-80 3.7 volume 2048. The monitor identifies itself as 25.09.84.
The build checks its complete source-volume SHA-256 to keep startup and READ*
format validation tied to the reviewed monitor. The prefetched card is linked
through the shared common array `MONCARD*`, with no fixed address in the adapter:

`45064bd16bd5c40d0f53285c2e517bd529d238d3ea4214eba66feee212535110`.

```sh
make dubna-library
tools/run-poplan-dubna.sh tests/inputs/primitives.pop2
tools/run-poplan-dubna.sh --listing artifacts/dubna-batch.txt quine.pop2
tools/run-poplan-dubna.sh --tele tests/inputs/primitives.pop2
make dubna-test dubna-tele-test
```

With TELE, enter:

```pop2
99=>
[CI].POPMESS.COMPILE;
88=>
^
```

The results are terminal `99`, the card program's results, then terminal `88`.
Card EOF returns from the nested compilation; the final terminal caret exits
POPLAN. Redirecting stdin still uses TELE when the passport contains TELE.

`--listing FILE` selects a printer file. TELE saves its printer listing
separately by default and prints its location on stderr. For separate output,
the wrapper selects DISPAK's `-x -p -o FILE`: `-x` enables its established E64
printer implementation. The monitor, Madlen, loader, READ* and interpreter
continue to execute BESM instructions. A batch run without `--listing` uses
the monitor printer implementation and writes the listing to stdout.

Every run creates an isolated HOME and private volume 3776, installs a copy of
the generated library and submits this Monitor control sequence:

```text
*NAME POPLAN
*PERSO:670000
*CALL FICMEMORY:64000
*EXECUTE
        ... POPLAN cards ...
*END FILE
```

The passport mounts 2048 read-only on unit 41, 2148 read-only on 42, the
wrapper's private compatibility-library volume 2157 on 57, and private PERSO
3776 on 67. `--tele` adds `tele^` to the passport. Source volumes are hashed
before and after execution. All launches use `tools/run-dispak.sh`.

The Make target generates `build/dubna/program.madlen`, `poplan.madlen`, the
control/build/audit decks and listings, `poplan.perso.bin` and its JSON
manifest. Each build includes a traced load audit and batch arithmetic smoke
test. These products are reproducible through Make. Test sessions and JSON
status summaries are retained separately in `artifacts/dubna-tests/`;
ordinary launcher sessions go in `artifacts/dubna/session-*`. `--session-dir`
selects a different session directory; `--trace` records instructions in its
`dispak.stderr`. These directories survive `make clean`.

## Object and resident layout

| Address | Contents / change |
|---|---|
| `00000..00777` | Live Monitor resident; the frozen image prefix is excluded from the object modules |
| `01000..01003` | Four-word `PROGRAM`; its first jump enters `PLSTART`, and its normal call targets `POPLAN` |
| `01004..33063` | Original POPLAN body, emitted as Madlen OCT declarations; one farewell word is replaced |
| `20723` | `UJ PLXEXIT`, followed by `UTC 0`, replacing standalone E74 termination |
| `33064` | `PLSTART`: original cold start, supplier bindings, then original PROGRAM continuation `01002` |
| `33105` | `PLREAD`: POP-callable character supplier over Monitor READ* |
| `33255` | `PLXEXIT`: switch to the Monitor stack and call STOP* |
| `33351..34134` | Linked READ*, STOP* and their monitor-library dependencies |
| `34135` | First free word reported by the loader in the validated build |

The appended bridge occupies `33064..33350` (181 words including constants and
storage). Imports occupy another 372 words. Thus this build reserves 553 more
low heap words than the original `33064` boundary. The loader's live `00017`
supplies the allocator boundary automatically. The original `66000` heap limit,
`67000` watchpoint and `70000` POP-stack base remain in place. The adapter adds
no closure correction or stack-partition experiment.

`PLSTART` calls original cold start `05230`, installs `PLREAD` as `CUCHIN`
(`01563`), and installs it as `CHARIN` (`01513`) when the original console
status `20377` reports no TELE. It also updates the reader's captured supplier
at `20666` and the CI constructor entry at `12553`. With TELE, CHARIN and the
TI constructor retain the original terminal supplier `07472`. The original
mode-dependent output bindings select the printer in batch and terminal with
TELE; `[LPO].POPMESS` selects the original printer consumer `07514`.

The bridge saves all 15 nonzero index registers and switches from the POP
hardware stack to a Monitor stack at `73000` while calling READ*. The initial
Monitor stack at `64000` would intersect POPLAN's downward-growing heap.
The separate stack sits above the POP-stack base and below collector scratch
at `74000`. READ* invokes no POP callbacks. Before returning a character, the
bridge restores the registers, selects `NTR 3`, and enters `07473`, where the
original integer tagging and POP return machinery run. Madlen's register
numbers are decimal: 13, 14, 15 denote BESM M15, M16, M17 respectively.

READ* copies the current prefetched card and then prefetches the next card.
The adapter declares `MONCARD*:,LC,25` in the POPLAN object module and reads
`MONCARD*` through symbolic operands. The loader resolves this common array
shared with READ*; the adapter does not assign its address or allocate a
separate prefetched card.
The related recovered source is in the `READ*` module of
`/home/leob/git/besm6/os-dubna/besmmons/system2.txt` (around line 6399).
That source also establishes READ*'s END FILE / NAME handling and its CALL to
STOP* at EOF and declares the same `MONCARD*` common. The installed 3.7
implementation was checked by instruction trace.

The bridge checks `*END F` and `*NAME ` before calling READ*. It returns the
POPLAN stop character `0136` while leaving the control card for the Monitor.
This permits nested CI compilation to return to terminal compilation.
Final farewell reaches STOP* and normal
Monitor termination at `00411`.

The submitted job must contain `*END FILE`. A bare subsequent `*NAME` during
MONREAD* prefetch produces Monitor's `NO *END FILE` before control returns to
the bridge. The launcher submits one job per DISPAK invocation; the NAME guard
does not establish support for chaining multiple jobs in that invocation.

## Loaded-word audit

Source POPLAN SHA-256:
`98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9`.

Madlen converts address fields, including those in OCT words, into its
relocation representation. Comparing the serialized object commands directly
with the executable would incorrectly report 1,447 body-word differences.
The build instead follows the loader's explicit stores, E75 code stores and
E70 page save/restores in the DISPAK trace, stopping at `01000: UJ PLSTART`.
Unobserved disk pages remain unknown, rather than being assumed zero.

All **13,364 words** at `01000..33063` are compared at that boundary. The only
allowed differences are `01000` and `20723`, with their exact linked targets
checked. The source image itself is read-only. The manifest records object
entries, source-volume hashes, library hash, allocation boundary and the
loaded-word audit checksum. Runtime verifies the library against that manifest
and requires the reviewed monitor volume.

## Card representation and trailing spaces

The CI provider reads **80 card positions, removes trailing spaces and returns
one LF**. Leading and internal spaces remain unchanged. An empty or all-blank
card returns LF alone. Monitor READ* provides 14 ISO words: the 80 card
positions, three trailing packing bytes, and LF. The bridge excludes those
packing bytes. Bytes are Monitor ISO/KOI-7, already in POPLAN's internal
character alphabet; no GOST reinterpretation is applied. Unicode Cyrillic in
source cards is converted by DISPAK's card reader.

Trimming happens in the BESM bridge after READ*, before any characters reach
POPLAN. The adapter scans backwards from column 80 (byte 1 of BUFFER+13),
stops at the last non-space and saves the resulting character count. Forward
reading then emits that many characters followed by LF. The all-blank case
stops at column 1 without reading before the buffer. No host-side source
rewriting implements the trim.

A source card containing `'A   `, followed by a card starting `B'`, makes a
three-character string: `A`, LF, `B`. Regressions check its length and bytes,
an all-blank card inside a quoted string, preserved leading/internal spaces,
and last non-spaces at columns 1, 2, 6, 7, 12, 13, 78, 79 and 80. The bootstrap
reference receives the same trimmed character stream.
The launcher expands tabs at eight-column stops and rejects source lines
longer than 80 columns and embedded Monitor control cards.

`zone1224.pop2` embeds programs as long multi-line quoted strings. Retaining
the card padding in the initial adapter made those strings exceed the original
POP-stack interval and caused **13000**. Removing the trailing spaces fixes
the complete card run without changing stack limits. All advertised examples
now execute through both cards and TELE. Numeric/result lines match the
bootstrap exactly. For the batch example transcript, the remaining text is
compared after removing whitespace and the example reader's `:` echo markers:
the terminal flushes input lines while the printer can continue on the same
line. The TELE transcript retains the full normalized-output comparison.

## Edition differences and status

The 1976 manual, *Программирование на языке Поплан*, printed pp. 62–64
(PDF pp. 31–32), starts batch-interactive compilation with cards and describes
terminal-to-printer transcript copies. The later Appendix 3 transcribed in
[`pop-2-opt.md`](../../pop-2-opt.md#приложение-3-запуск-поплан-системы-и-функция-служ)
explicitly changes batch-interactive startup to terminal input and prescribes
`[CI].POPMESS.COMPILE;` for cards. This reconstruction retains the available
image's terminal-first behavior. Its default TELE session produces no POP
terminal transcript on the printer; explicit LPO printing is verified. The
1976 startup gate, password dialogue and automatic transcript policy have
not been reconstructed.

| Area | Verified status |
|---|---|
| PROGRAM, PERSO and EXECUTE | Historical assembler, catalog, linker and actual execution; full loaded-body word audit |
| Batch cards | Trailing-space removal, blank/full cards, preserved interior spaces, EOF, Cyrillic, bindings, quine, primitive/language/standard-function fixtures |
| TELE passport | Terminal-first startup even with redirected stdin; cards remain separate |
| CI/TI and source switches | Distinct suppliers, constructors, CI compilation and EOF return; manual ONLINE/OFFLINE macros |
| Printer | Batch output and explicit LPO; separate terminal/printer capture with DISPAK E64 |
| Recovery | Batch, terminal and nested-CI diagnostics; SETPOP continues from the appropriate source |
| Job boundary | END FILE remains available to Monitor; normal STOP* return verified. The NAME guard is present but unexercised |
| zone1224 | Complete card and TELE runs; exact results and layout-normalized batch transcript |
| Other monitor builds | Explicitly rejected pending a new resident ABI audit |
| Lost PERSO details | Original object boundaries and 1976 startup/transcript behavior remain unestablished |

Focused results are recorded in `artifacts/dubna-tests/{batch,tele}/status.json`.
The reference C++ backends and their earlier coverage and operation counts
retain their existing meanings. This work changes no C++ implementation,
default bootstrap deck, source volume or original POPLAN image.

## Validation before the trailing-space correction, 2026-12-19

- `make dubna-test dubna-tele-test`: 16 batch checks and 13 TELE checks passed.
  Nine complete normalized program-output comparisons and one explicit
  first-error comparison used the original bootstrap image as reference.
- Both advertised launcher commands were also run with default session and
  printer settings, without supplying `--session-dir` or `--listing`.
- Regular CTest: 23/23 passed. `make test` passed its 32 Python tests and the
  existing historical/C++ smoke checks; `make cpp-quine cpp-zone1224` passed.
- Existing C++ suite with ASan/UBSan: 23/23 passed with
  `ASAN_OPTIONS=detect_leaks=0` (593.66 seconds).
- Loaded-body audit: 13,364 words verified with exactly the two documented
  differences. Source-image and source-volume hashes remained unchanged.
- `git diff --check` and Python syntax checks passed. New files were also
  checked for trailing whitespace.

## Trailing-space correction, 2026-12-20

- `make dubna-test dubna-tele-test`: 19 batch checks and 13 TELE checks passed.
  Twelve complete normalized-output comparisons and one result-exact,
  layout-normalized comparison used the original bootstrap as reference.
- `zone1224-cards` now executes every example without diagnostics. The former
  `zone1224-card-limit` probe was replaced by this successful full run.
- Added byte/length checks for trimmed quoted strings, all-blank cards,
  leading/internal spaces and packed-word/column boundaries, including column 80.
- `make test cpp-quine cpp-zone1224` passed, including all 23 regular CTests,
  32 Python tests and the existing smoke checks. The complete log is retained
  in `artifacts/dubna-trimming-regression.log`.
- The loader audit again verified 13,364 words; source-image and source-volume
  hashes remained unchanged. The added trimming logic costs 11 words, bringing
  the bridge to 181 words and the total added reservation to 553 words.
- Python syntax and whitespace checks passed. The C++ implementation was
  unchanged; the preceding ASan/UBSan result remains recorded above.

## Symbolic prefetched-card binding, 2026-12-20

The POPLAN object now declares `MONCARD*:,LC,25`. Both control-card probes
use `UTC MONCARD*`, so the linker supplies the common-array address shared
with READ*. The bridge contains no numeric prefetched-card address.

- Rebuilding the PERSO and the 13,364-word load audit passed. The allocation
  boundary and bridge size remained unchanged.
- All 19 batch and 13 TELE checks passed, including EOF recovery and the full
  zone1224 examples in both modes.
- `make test cpp-quine cpp-zone1224` passed, including 23 CTests, 32 Python
  tests and smoke checks. The log is `artifacts/dubna-moncard-regression.log`.
- Python syntax and whitespace checks passed; source volumes were unchanged.

## Experimental closures under Monitor Dubna

The opt-in library includes the [289-word closure patch](minimal-closure-patch.md)
and its larger hardware stack. It uses the reviewed
`poplan-stack-closures.bin` image (SHA-256
`ec362508fdedfb3ecc7ae1c7122359859075c3ee85fe8824a0dbb40a23ef1c07`).
The original Dubna library continues to use the unpatched interpreter.

```sh
make dubna-stack-closures-library
make dubna-stack-closures-test
tools/run-poplan-dubna.sh \
  --library build/dubna-stack-closures/poplan.perso.bin \
  tests/inputs/man-or-boy.pop2
```

The builder's explicit `--stack-closures` profile verifies that patched image,
includes its appended code through `33524`, then appends the Monitor bridge.
It selects a separate build directory by default. Its manifest identifies the
variant, patched input, original reference hash and resident boundary. All code
executes as BESM instructions loaded by Monitor's `*EXECUTE`.

| Property | Experimental Dubna build |
|---|---|
| Closure patch | `33064..33524`, 289 words |
| PLSTART / PLREAD / PLXEXIT | `33525` / `33546` / `33716` |
| Bridge plus Monitor imports | 553 words, unchanged from the original variant |
| First free word | `34576` |
| Total added reservation over original `33064` | 842 words |
| Heap limit / hardware-stack base | `44000` |
| Optimizer setting at `05202` | `0`, disabled as required by the closure patch |
| Heap interval below that limit | 3,714 words |
| POP-stack base / supervisor watchpoint | Original `70000` / `67000` |
| Audited loaded words | 13,653 at `01000..33524` |

The load audit compares the entire patched resident, including all 289 added
words, with its trusted input image. Only PROGRAM's entry jump and the farewell
transfer are changed during Monitor integration. The live loader's first-free
word reserves the complete patch, bridge and imported procedures automatically.

Man-or-Boy K=0..10 returned `1, 0, -2, 0, 1, 0, 1, -1, -10, -30, -67`
through batch cards. A subsequent inactive SETPOP and `42=>` also passed.
With TELE, `[CI].POPMESS.COMPILE;` evaluated K=10 from cards, returned to the
terminal and evaluated `99=>`. Original-library controls still failed with
13000 at K=4 and K=10. The focused target passed 17 checks, with results and
the library manifest saved in `artifacts/dubna-tests/closures/status.json`.

The existing patch restrictions apply: one active binding family, closures
called during the defining activation's lifetime, no GC, no active SETPOP and
no instance-attribute access. Unsupported paths retain the explicit
`STACK CLOSURE UNSUPPORTED` stop. This is an experimental Man-or-Boy-capable
variant; the default library and prior bootstrap measurements remain unchanged.

Validation on 2026-12-20: `make dubna-stack-closures-test dubna-test
dubna-tele-test` passed all 49 checks. Both library builds passed their load
audits, and the documented batch command printed `**-67` with normal Monitor
return. `make test cpp-quine cpp-zone1224` passed, including all 23 CTests and
32 Python tests. Logs are retained in `artifacts/dubna-closures-regression.log`
and `artifacts/dubna-closures-project-regression.log`. The C++ implementation
was unchanged; Python syntax and whitespace checks also passed.
