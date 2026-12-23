# Faithful C++ POPLAN Port

## Recovered BEMSH modules (2026-12-22)

[The recovered source tree](../bemsh/README.md) now contains 118 BEMSH modules.
`make bemsh` assembles them with historical Monitor Dubna `*BEMSH`, writes
the native `*PERSO` library and verifies a byte-identical 15,360-word image.
`make bemsh-test` compares 16 executions against original bootstrap POPLAN;
its load audit verifies all 13,364 resident words at their original addresses.
The [report](reports/bemsh-rebuild.md) separates the live Monitor's fault-context
line from the identical POP diagnostics in the two exhaustion cases.
This independent historical source build leaves all C++ implementations,
reference images and earlier measurements unchanged.

The [Monitor BEMSH variant](../bemsh/dubna/README.md), built with
`make bemsh-dubna`, now supplies its startup, exit and card supplier directly
in `.be` files. Its native `*PERSO` requires no image/object patches and passes
the existing batch and TELE checks. Both BEMSH libraries include a zero-length
Madlen `PROGRAM` importing `PSTART`, so plain `*EXECUTE` selects the entry
without a `*MAIN` card. `PROGRAM` and `PSTART` both load at `01000`; the
separate Madlen bridge libraries keep their existing entry.
All inter-module code/data symbols now use native `ВНЕШН`/`ВХОДН` bindings.
The source groups were split to respect BEMSH's 19 explicit-entry limit.
`PSTART` queues the complete module order before symbol imports, preserving
the layout required by packed data. Compiled exports and all loaded words
are checked against the source manifest and reference image respectively.

The [static code audit](reports/bemsh-code-recovery.md) recovered 3,196 words
previously represented as `КОНД`, including function/updater bodies and resident
helpers with self-based procedure frames. `make bemsh-code-audit` checks both
source variants using independent entry disassembly. This corrects recovered
source classification; C++ semantic dispatch coverage and its earlier measured
counts are unchanged.

## Historical Monitor Dubna launcher (2026-12-19)

`make dubna-library` assembles actual `PROGRAM` and `POPLAN` object modules
into a private PERSO using the installed historical Madlen/Monitor toolchain.
`tools/run-poplan-dubna.sh` loads them through `*EXECUTE`; the new BESM bridge
uses the real Monitor `READ*` and detects TELE through the passport-dependent
console status. [The report](reports/dubna-launch.md) records the load audit,
card/terminal tests, edition differences and remaining historical uncertainty.
The card supplier trims trailing spaces before returning each line; the
complete zone1224 examples now run from cards as well as from the terminal.
The opt-in `dubna-stack-closures-library` also loads the established 289-word
closure experiment with the `44000` stack base. Man-or-Boy K=0..10 passes through
real Monitor batch execution; K=10 returns -67 and nested CI compilation returns
to TELE. Its original development restrictions remain in force.
This is a separate historical execution path. Existing C++ implementations,
reference images and earlier instruction/operation measurements are unchanged.

## Smaller BESM closure image (2026-12-15)

The [289-word dynamic-extent patch](reports/minimal-closure-patch.md) retains the
original binding-save/restore loops. K=0..10 passes under DISPAK and raw C++.
It moves only the hardware-stack base, retaining the original watchpoint and
POP-stack base. A control with the original partition passes K=5 and exhausts
at K=6. This bounded experiment supports one active binding family and rejects
retired closures, GC, active SETPOP and new-instance attributes explicitly.

## Experimental BESM closure image (2026-12-15)

The [packed-activation image](reports/packed-image.md) implements runtime closure
creation and shared environments as BESM instructions. Canonical K=0..10 passes
in DISPAK and instruction-only C++. This optional image preserves the reference
backends; GC, active SETPOP recovery and closure attributes remain explicit
experimental stops. Earlier native-operation and machine-step measurements are
unchanged.

## Original implementation review (2026-12-14)

[The implementation guide](original-implementation.md) records a fresh
instruction-only review of the original compiler and calling convention. It
distinguishes function metadata from defining-activation environments, decodes a
five-node/six-word arithmetic function, and identifies `17337..17342` as the
two segmented work-stack pop/push pairs. Symbol names were added at their
existing addresses; execution semantics and historical coverage counts are
unchanged. The example's outputs were compared with historical and hybrid
execution. Evidence is retained under `artifacts/structure-review/`.

## Independent modern interpreter (2026-10-13)

`standalone/` now builds its own `poplan-native` executable, with tagged int64 and
IEEE binary64 numbers, Unicode text, host objects, explicit frames and corrected
captured cells. Its link graph contains no machine implementation or image loader.
It has its own C++ sources and CMake project under the user-approved independent
subproject boundary. `make standalone-test` recreates its build and runs its tests.

This is an initial implementation, not a claim of complete POPLAN support.
See [standalone status and remaining work](../standalone/docs/status.md).
The address-preserving reference backend and compatibility-native backend below
retain their existing contracts and measurements.

The target is a C++ reproduction of the complete BESM-6 POPLAN system. It is
not an independently designed POP-2 parser or interpreter.

## Separate image-independent backend

The opt-in `--native` development path and its open implementation gates are
tracked in [native-runtime.md](native-runtime.md). It supports numeric expressions,
bindings, conditions, ordinary named/nested functions and recovery. Real literals
use the requested IEEE-double-first conversion before BESM encoding.

Native mode now also offers a [selectable closure-rebinding experiment](native-closure-experiment.md).
Its goal is to discover a correction, with historical native behavior retained
as the baseline and independently relaxed activation limits. The experiment
retains defining-activation cells and restores the appropriate binding view on
closure calls. It does not change the machine backend or establish a BESM patch.
The contract below continues to govern the independent machine reference backend.

## POPMESS console and mounted disks (2026-10-01)

The hybrid backend now translates argument-bearing constructors, descriptor
reuse, CLOSE, MI/MO transfers and their character-conversion variants, buffer
allocation/turnover, and the exercised diagnostic recovery paths. It retains
live command tables, generated code storage, original calls and continuations.
Explicit `--disk`/`--disk-rw` mounts provide bounded flat-image E70 transfers;
these are not historical DIMON filesystem emulation. This does not extend the
image-independent native backend.

[The status matrix](reports/popmess.md) records implementation boundaries and
verification. Full-state differential replay compares all memory and machine
state, with independent disk copies for each backend. Historical comparisons
check both output and complete written disk images. Unexercised branches and
record-oriented devices remain outside the completeness claim.

## Compatibility Contract

- Preserve original POPLAN routine boundaries and use their octal entry
  addresses in C++ names.
- A translated original `VJM ... (r15)` call may invoke a proven `r15` leaf
  directly in C++ and continue immediately in the translated routine at its
  known return address. Both the leaf and continuation retain their dispatcher
  entries for independent entry. Disabled addresses are checked only at machine
  dispatch, never during nested C++ calls. Plain jumps and inlined instruction
  sequences do not use this optimization.
- When that return continuation has no other semantic caller and no independent
  listing transfer, its body is inlined at the leaf-call site. The standalone
  entry remains available to semantic dispatch so interpreted returns and direct
  entry at the historical address keep working.
- Preserve 48-bit tagged values, dictionary records, function descriptors,
  generated objects, stack direction, and activation/environment layout.
- Derive compiler phases and calls from the original listing and traces.
- Establish behavior against the unmodified volume `2148` image.
- Reproduce known original failures before changing their semantics.

The initial C++ baseline must therefore reproduce the arity-3 closure-binding
failure: the third dynamic `B` call continues with the inner captured `K`
instead of restoring the older closure environment. A corrected mode will be
introduced only after that baseline is observable in a focused C++ test.

## Current Status

The address-preserving machine layer now translates:

- `01004..01027` startup/evaluator initialization and its retained call
  boundaries;
- `01107..01166` traced hash construction, native recognition of the 184
  initial four-word dictionary descriptors at `01400..02737`, live dynamic
  collision-chain lookup, allocation continuations, and register restoration
  for entry `01107`; the C++ snapshot identifies static names while mutable
  properties, values, and links remain in BESM memory;
- `01167..01170` alternate register setup for the shared `01122` body;
- `02750..02763` function validation and dispatch;
- `02764..02766` descriptor construction and function-entry transfer;
- `02767..03005` indirect evaluator selection and validation;
- `03014..03071` normal diagnostic packaging, unpacking, and first formatter
  call;
- `03072..03100` first formatter-call restoration and heading setup;
- `03106..03121` diagnostic-catalog selection, suppression, and explanatory
  text: a host service that prints the Unicode catalog in every execution
  mode, without the zone-`01200` read;
- `03206..03234` ordinary-call setup and captured-slot preparation;
- `03235..03260` environment binding and restoration;
- `03261..03264` function entry;
- `03275`, `03277`, `03301`, and `03303` POP value-stack operations;
- `03314` shared binding return and `03374..03402` two-value selection;
- `03330..03336` traced two-stage value classification;
- `03337..03342` generated two-value POP/allocate/push bracket;
- `03413..03423` traced numeric-update arithmetic;
- `03516..03520` addressed-word replacement;
- `03536..03541` computed-continuation frame construction;
- `03544..03630` trace-confirmed computed compiler paths and their preserved
  dependency boundaries;
- `03631..03635` continuation-word update and five-word frame restoration;
- `03716..03723` addressed cyclic update, computed transfer, and ordinary
  return;
- `03724..03735` table read, transform, allocation re-entry, and table write;
- `03736..03761` compiler selection, nested classification, and saved-frame
  restoration continuations;
- `04074..04110` repeated shared-table writes and two-word frame cleanup;
- `04214..04311` generated compiler frame, selection paths, record updates,
  and frame restoration;
- `04322..04355` classification, record update, and nested dispatch
  continuations;
- `04426..04434` two-marker record-field selection and replacement;
- `04447..04455` allocator wrapper and generated-store continuation;
- `04467..04504` compiler/evaluator wrapper and record-result continuation;
- `04665..04674` compiler repeat wrapper, record-field comparison,
  `04467` re-entry, and saved-state restoration;
- `04675..04756` second compiler-chain wrapper, marker branches, shared scan,
  record update, nested allocation, and saved-frame continuations;
- `05045..05051` generated-continuation selection shared with `05040`;
- executable selector words `05052..05076`, generated-word assembly at
  `05124..05137`, and the empty-word cleanup bracket `05143..05157`;
- `05207` and `05211` indirect object-word loads;
- `05215..05225` tagged two-word allocation and initialization;
- `05230..05346` cold-start frame, initialization loops, dependency
  continuations, and saved-register restoration;
- `05430..05447` allocation wrapper, common-list allocator, and return
  continuations;
- `06343..06561` trace-confirmed compiler/evaluator entry cluster and its
  translated continuations;
- `06623..06647` four generated comparison templates, including their
  alternating `A-X`/`X-A` operations and result branches;
- `06650..06661` shared generated comparison and diagnostic continuations;
- `06712..06754` arithmetic normalization and add, subtract, multiply, and
  divide entry paths;
- `07472..07474` shared character-extractor call and binding continuation;
- `07475..07504` traced `CUCHIN` argument paths;
- `07533..07541` output-descriptor cleanup and caller-frame restoration;
- `07673..07745` compiler frame, classification branches, recursive helper
  continuations, six-pass bit loop, and five-word restoration;
- `07773` native packed-string output for dictionary primitive `PRSTRI`,
  retaining `21275` table conversion and falling back to instruction
  interpretation whenever the character callback at `01567` is rebound;
- `10232..10234` hardware-stack comparison and descriptor selection;
- `11464..11477` address-based allocation wrapper, `05430` continuation,
  transformed-word store, and three-word frame restoration;
- `11500..11502` frame-relative indexed load;
- `11524..11530` generated two-value validation and indexed-load bracket;
- `11536..11545` tagged-value precheck, frame-field match, and diagnostic
  exits;
- `11673..11745` generated quine update/binding cluster, including its unique
  `r14` linkage;
- `11755..11757` runtime-installed binding and rebinding templates;
- `12674` native fixed-point text formation for dictionary primitive
  `PRREAL`, retaining the packed-output and `07742` restoration boundaries;
- `15667..15704` native local-date and jiffy formation for dictionary
  primitive `POPDAT`, retaining the original string allocation and `03235`
  return boundaries;
- `13207..13215` generated multiply/add/subtract and masked return leaf;
- `13362..13431` diagnostic formatter initialization, runtime-table
  installation, counted clearing loop, and character-sequence handoff;
- `15765..16003` special-function argument expansion and evaluator
  redispatch;
- `16005..16027` descriptor-chain scan, allocation, record initialization,
  and computed return;
- `16076..16113` packed-update setup, descriptor update, table compaction,
  and saved-frame restoration;
- `16254..16303` trace-confirmed arithmetic table search, including its
  multiply/RMR offset path and two-value narrowing loop;
- `16313..16333` packed-character sequence entry, dispatch, and restoration;
- `16341..16350` trace-confirmed compiler dispatch frame and restoration;
- executable lookup-result selectors `16351..16370`, their shared
  continuations, and record setup through `16405`;
- `16376..16401` six-register frame restoration and environment bind;
- `16406..16416` record-word mask, comparison, and computed continuations;
- `16417..16420` hash call and POP-value forwarding continuations;
- `16421..16434` tagged-low-byte validation and packed-table lookup;
- `16457..16462` three-word record shift and continuation selection;
- `16511..16512` shifted record-word save and relocated continuation;
- `16463..16466` evaluator/store bridge and saved-state restoration;
- `16467..16476` descriptor-advance bracket and record-field update;
- `16477..16504` record-word presence check, evaluator call, and result store;
- `16505..16510` record-shift call wrapper and caller restoration;
- `16531..16552` record comparison, evaluator continuations, and `r7` loop;
- `16643..16664` trace-confirmed generated record paths and loop
  continuations;
- `16742..16744` record-byte lookup wrapper, result adjustment, and indirect
  `r7` return;
- `17013..17052` trace-confirmed evaluator wrapper paths;
- `17242..17253` shared long/short table-scan entries;
- `17254..17266` shared table read and its allocation continuation;
- `17275..17306` shared table write and its allocation continuation;
- `17330..17336` shared descriptor probe, default installation, and
  stack-selected return;
- `17337..17342` descriptor-selecting wrappers for those shared table bodies;
- `17417..17461` object/compiler classification, nested call continuations,
  generated transfer, and saved-frame restoration;
- `17624..17761` generated descriptor scan, record update loop, nested
  allocation continuations, and four-word frame restoration;
- `17762..17773` two-word object allocation, tagged-link installation, and
  shared counter update;
- `17774..20007` record-chain classification, counter stamping, link
  traversal, and ordinary counter update;
- `20077..20106` generated return selection and restoration;
- `20667` generated entry into the `16341` compiler frame;
- `20110..20123` activation argument transfer;
- `20124..20140` activation construction;
- `20144..20162` supervisor setup, extracode-register setup, and diagnostic
  continuation;
- `20170..20223` traced primary-input readiness and transfer continuations;
- `20245..20260` continuation-state selection, `Э71` readiness/output
  transfers, and post-extracode status/completion entries;
- `20263..20320` console capability probing, descriptor construction, and I/O
  state initialization;
- `20456` native startup clock and time-of-day greeting construction, with
  the original `20526` GOST descriptor and `20674` output boundary;
- `20475` native exit/session/CPU clock and farewell construction, with the
  original `20536`/`20550` GOST descriptors and `20674` output boundaries;
- `20660..20665` memory-bound arithmetic and indirect store;
- `20673` trivial register return;
- `20674..20706` console message output and status handling;
- `21075..21106` packed two-address field update and balanced return;
- `21107..21117` descriptor-mask and record-word update;
- `21141..21174` generated two-arm allocation/update loop and frame
  restoration;
- `21255..21257` character-input wrapper entry;
- `21251..21254` character extraction and conversion return;
- `21260..21275` table-driven character forwarding, return, decode, and
  encode entries;
- `21431..21440` packed-text character extraction and cursor advance;
- `21443..21454` packed-byte insertion and descriptor advance;
- `21464..21522` trace-confirmed evaluator classification and return paths;
- `25223..25230` stack-driven retry and unwind loop around `16151`/`16145`;
- `25346..25365` converted-character output, counting, continuation resume,
  and return entries;
- `25356` and `25370..25405` end-character and packed token-source paths;
- `25421..25426` descriptor advance wrapper around the preserved `06424`
  boundary.
- `32535..32566` low generated compiler wrapper, including its table calls,
  comparison arms, allocation path, diagnostic exit, and frame restoration.

The C++ tests compare the one-argument `20124` transition at generated entry
`65576` with the BESM trace, exercise a three-argument activation round trip,
and reproduce the reduced arity-3 failure. Descriptor
`6606562700065576` repeatedly dispatches to `65576` through environment
`65627`; because the record at `65632` has a zero address, the third call
continues with shared slot `65763` at `K=0` instead of restoring outer `K=1`.

The individually translated entries remain an evaluator/activation milestone,
not yet a source-level translation of the complete compiler. The primitive
runtime is entered through the syntax-diagnostic output path, including the
table-driven character converter. Entry `21260` continues through the `Э71`
operations at `20252` and `20256`, using the original indexed control words
and packed GOST buffers. The alternate `Э64`/`Э74` paths and continuations
`20261` and `20715` remain untranslated boundaries.

Separately, the `poplan` executable can now load the extracted 036000-word
image. Before fetching a BESM instruction, the machine dispatches a recognized
left-half `pXXXXX` entry to its address-preserving semantic implementation;
untranslated addresses fall back to the instruction interpreter. Its Э71
adapter supplies prompts, line input, record output, and GOST-10859 UTF-8
conversion in both directions, including Unicode Cyrillic input. Each Э71
output transfer retains its own physical-record boundary, including an empty
record; embedded GOST newlines therefore remain additional line advances and
match the historical redirected-console layout. Э75 stores
generated instruction words into memory, so the
historical compiler and evaluator run unchanged inside this machine layer.
Generated routine entries at `036000` and above now use a memory-driven
semantic dispatcher for the six dynamically observed opcodes: `stx`, `xts`,
`utc`, `vtm`, `uj`, and `vjm`. It preflights each straight-line body before
changing state, executes through stack/modifier setup, and returns the first
jump or call target as its semantic continuation. Other generated opcodes
retain instruction fallback.
`make cpp-quine` matches the existing normalized quine fixture through the
final host-EOF input request. This raw-image route is a whole-system
conformance path, not a substitute for continuing the address-preserving
routine translations. Semantic dispatch can be disabled for differential
testing with `POPLAN_INTERPRET_ONLY=1`; the long-term target is to make the
fallback unnecessary by expanding the translated-entry set.
`zone1224.pop2` now completes identically in hybrid and instruction-only
modes; that run also exercises captured-slot paths through translated `03206`.
The latest profile executes 228,943 semantic routine steps and 109,768 raw
instructions. Regions `03337..03342`, `03544..03630`, `04001..04116`,
`04214..04311`, `16643..16664`, `21141..21174`, and `25421..25426` contribute
no remaining raw instructions in that session.
The startup and session-end owners at `20456` and `20475` now construct their
complete GOST text natively. Their former `25641`/`25660` digit-building calls
are bypassed, while semantic `20674` still performs the actual `Э71` transfer.

The real-literal scanner occupies `16672..16735` and publishes its result
through `16645`. That exit now parses the retained packed spelling natively in
`src/poplan.cpp`. It reads the decimal constants from the image and reuses the
BESM arithmetic helpers, retaining results such as `3.14` =
`4114436560507533` and `3.14$-3` = `3414671035247465` rather than accepting the
one-or-two-bit differences produced by direct host binary64 conversion. The
fractional and `$`-exponent scanner continuations in `16672..16735` are also
semantic entries; the record-shift and tagged-byte helpers remain explicit
call boundaries.

The final quine-static pass converts `01000..01002`, `03461..03475`,
`07761..07772`, `11514`, `11746..11747`, `16145..16150`, `16513..16521`,
`16530`, `16616..16623`, `16745..16747`, `17120..17121`, `17131`, the primary
input `Э71` sites at `20200`/`20205`/`20207`, and `20564..20570`. A fresh run
with the low generated wrapper translated records 11,437 semantic dispatches
and zero raw instruction steps.

The `zone1222.pop2` macro/debug definitions exposed one additional computed
trampoline at `03474` and the call-separated body `17122..17127`. They now
dispatch through entries `03474`, `17122`, `17124`, and `17126`, preserving
the original calls to `17571` and `04447` and the final `25532` boundary. A
fresh combined CPU/routine trace makes 66,970 semantic dispatches and zero raw
instruction steps.

The subsequent `zone1224.pop2` static sweep converts every remaining traced
immutable-image entry, including the hot `13454`, `04142`, `06757..07043`,
`12125`, `12246`, `15322`, and `21631..25753` clusters and their left-half
continuations. A fresh combined CPU/routine trace contains no instruction
fallback in immutable code. With high generated-routine dispatch, a fresh run
makes 265,316 semantic dispatches and zero raw instruction steps. The former
low generated fallback at `32535..32566` is fully covered by semantic entries.

The following full-game sweep converts the remaining immutable templates
reached by fixed-seed `ttt.pop2`: `03310..03315`, `03371..03373`,
`03442..03446`, `03542..03543`, `04227`, `04437..04444`, the dictionary
`LOGAND` body at `12036..12054`, `16320`, `17054..17062`, `20073..20104`,
the session exit at `20715..20723`, and `25640`. The scripted session answers
both opening questions, plays `0 0 0` and `1 1 1`, resigns, declines another
game, and exits. With high generated-routine dispatch, its fresh trace contains
789,885 semantic dispatches and zero raw instructions. The broader game trace
exercises the translated low generated family without exposing another raw
path.

The reference standard-function fixture later exercised the shared logical
validator through `LOGOR` as well as `LOGAND`. Entry `12043` now stops at the
operation-specific continuation selected through `r1` (`12052` for `LOGAND`,
`12057` for `LOGOR`) instead of absorbing the `LOGAND` tail into the shared
translation. Both operation tails and their shared return at `12053` are now
translated boundaries with full-state differential fixtures.

A subsequent audit of every host-side CTest workload converted the remaining
static paths exposed by the language and standard-function fixtures and by
native `LIBRARY.COMPILE`. The added entries cover `01030..01065`, executable
templates at `03315..03410`, `07134..07276`, `10152..12041`, record callbacks
at `16610..16640`, the restoration loop `17077..17112`, and the native-library
frame and name-copy path `14651..14721`. Fresh combined CPU/routine traces for
quine, language coverage, standard-function coverage, and native-library
loading each contain zero raw instruction steps. This is a corpus result;
untranslated fallback remains available for other inputs and generated code.

A follow-up audit used words ending in the padded right-half `UTC 0` encoding
as code-discovery clues. New standard-function probes execute the resident
entries and continuations at `03325..03326`, `06611`, `07372`, `07445`,
`10350..10351`, `10420`, `10435`, `10606`, and `15713..15762`. Historical
`[POPLIB FOURS].LIBRARY.COMPILE;` execution through `tools/run-dispak.sh`
additionally reaches the original raw library path rooted at `22366`,
`23773`, and `26126`, including computed entries in `24010..24243`. Those
trace-established roots and padded instruction words are code seeds in
`poplan.sym`. Other matching words remain data until a control-flow path or
trace establishes that their static addresses are executable; many are
instruction templates copied elsewhere and must not be promoted solely by
their bit pattern. The expanded standard-function fixture deliberately opens
the next semantic-port frontier. Its initial hybrid profile had 362 raw steps
at 113 immutable-image words, concentrated in these newly exercised routines.
The first predicate conversion set adds `ISLIST` at `03325..03327`, `ISWORD`
at `06611..06613`, `SAMEDATA` at `07367..07376`, and `ISLINK` at
`10350..10352`, while retaining the established evaluator, stack, classifier,
and environment boundaries. A fresh profile has 305 raw steps at 96
immutable-image words, with no fallback remaining in those four regions. The
next conversion adds `BOUNDSLIST` at `07433..07464`, `COREUSED` at
`10402..10415`, the adjacent evaluator wrappers at `10416..10420`, and
`FNCOMP` at `10421..10443`. It preserves both `05215` list allocations, the
`05430` and `11464` descriptor allocations, every POP/evaluator call, and the
invalid-tag continuations. The expanded fixture now has 191 raw steps at 39
immutable-image words, with no fallback in either converted cluster. The
next conversion implements the complete packed-string and scalar character
conversion family at `15712..15762`, retaining the `21431`, `21274`, `21275`,
and `21443` boundaries and both restoration paths. The same fixture now has
five raw steps at three immutable-image words, all at `10604..10606`, and no
fallback in `15712..15762`. Translating the `FNPART` getter at
`10604..10606`, while retaining its `10672` validation and `03275` result
boundaries, removes those final five steps. The expanded standard-function
fixture now has zero immutable-image fallback. The earlier zero-fallback
statement applies to the pre-expansion fixture.

The next resident-primitive expansion translates `IDENTPROPS`
(`10161..10203`), the `UPDATER` getter (`10564..10566`), `STACKLENGTH`
(`13451..13453`), `LISTREAD` (`15314..15321`), and `NUMBERREAD`
(`15354..15375`). Their original stack, identifier validator, item-reader,
negation, and diagnostic transfers remain intact. Known stack-leaf calls
run directly without disable checks; ordinary tail jumps still
dispatch separately. Original branch and call-return entries remain available
to the instruction interpreter and semantic dispatcher.

The newly expanded standard-function fixture agrees with historical POPLAN
and instruction-only C++. Its CPU/routine trace has zero fallback steps in
these five regions. Invalid-token and EOF reader probes are tested separately;
this measurement does not claim that diagnostic machinery is fully translated.
Focused tests compare complete architectural state for 25 entries across 16
input variants, plus dispatcher-only disabling of stack leaves. Earlier profile counts
above describe their original fixtures, not this expansion.

## Port Order

Local shadow accumulators now replace temporary hardware-stack reloads in
`21075`, `21107`, `11665`, `17150`, the arithmetic paths of `11647`/`11651`,
and the `06727` arithmetic-finishing helper. Balanced temporary r17 updates
are removed where safe, but the original spill writes remain in order:
aliased operands and popped memory cells are observable. The divisor paths
retain r17 updates around potentially throwing arithmetic, and the range-check
helper still decrements r17 only on success. Cross-call saves, continuation
entries, arithmetic/RMR/mode behavior and dispatch accounting are unchanged.
This is a local operand-handling refactor, not replacement of the hardware stack
or a measured speedup.

The r6 POP value stack now has a private, value-oriented C++ interface:
address/peek, push/pop, drop, and reset. Its backing store remains BESM memory,
and r6 remains the sole stack pointer; no host container or cached view needs
synchronization when machines are cloned or execution returns to the interpreter.
These helpers have no ACC, RMR, ALU-mode, link-register, or dispatch effects.
Address-named routines retain those architectural effects explicitly. Popped
cells are not cleared, addresses wrap at 15 bits, and there are no new bounds
checks. Hardware-stack spills and overlapping activation copies retain their
original ordering. This is an interface refactor, not a measured speedup or a
change to historical instruction/dispatch counts.

The [coverage-expansion harness](coverage-expansion.md) now probes the
argument-bearing POPMESS paths and reader/error recovery before further
conversion. Run `make coverage-expansion` for fresh baseline deltas and ranked
fallback regions. Known raw/native diagnostic-text differences are retained as
experiments, not hidden by output normalization.

The next coverage-led batch adds elapsed-time `POPTIM` at `06476..06502`,
the `CARRYON` token loop at `10235..10251`, and the observed `POPMESS` no-argument
constructor paths at `12304..12323`, `12417..12425`, `12433..12444`, and
`12512..12516`, including the `12377..12403` validation path. Constructors
continue to use the original live table at `12547`, not a host-side command map.
Argument-bearing device paths at `12324` and `12404` remain interpreter fallbacks.

`POPMESS([LPO])` supplies the function at `07514`. Its character handling and
descriptor/counter updates through `07532`, its `07534` flush continuation, and
`07542` error handoff are native, reusing the existing `07533`/`07536` flush code.
The full-buffer jump to `07533` stays an independent boundary. Other known-return
leaf continuations run within their caller without nested disable checks.

The expanded standard-function fixture includes `POPTIM()>=0`, `CARRYON(CHARIN)`
through `END`, `[TO]`/`[CI]` function construction, and LPO ordinary/flush
characters. Full-state tests replay their actual frames and validation errors
against instruction-only execution, plus controlled missing-END and full-buffer
fixtures. Timer arithmetic is compared using the oracle's sampled jiffy value
at `06500`, avoiding clock-boundary races. CPU/routine trace checks require no
fallback in the successful target clusters; they do not assert complete device
I/O coverage. Earlier corpus measurements remain historical.

`POPLAN_DISABLE_TRANSLATED_ROUTINES` applies only when the machine dispatcher
reaches a listed address. Nested semantic calls execute unconditionally and
continue within their caller's step, even if the callee's address is disabled.
To interpret a nested call, disable its caller as well, or use
`POPLAN_INTERPRET_ONLY=1`. Standalone, computed, and ordinary jump entries still
honor address disabling. Removing the 418 nested checks does not change enabled
execution, routine tracing, or dispatch counts.

The local ALU-mode cleanup removes 874 redundant group selections from the
semantic implementations (863 in `machine.cpp`, 11 in `poplan.cpp`). It removes
repeated selections across mode-preserving assignments, selections already
established by verified stack/shift helpers, and selections overwritten before
use. For example, `16672` and `16677` retain their full `006` mode assignment,
and `16722` retains its shift and final `006` assignment without intermediate
group selections that no operation reads. Arithmetic helpers and the raw
interpreter are unchanged; full-mode assignments, uncertain call boundaries,
and control-flow joins remain intact. These edits do not fuse dispatches or
change routine tracing. Focused full-state differentials cover all 64 incoming
six-bit mode values across seven representative entries.

The diagnostic-path expansion translates `03101..03152`, `07622..07645`,
and `10002..10017` around the message catalog at `03106`. `03106` is a host
service like `Э71`: `Machine::step()` runs it even when translated routines
are disabled, so instruction-only execution prints the same Unicode text.
The guarded `07773` fast path remains unchanged.
The extraction loop at `07633..07640` stays in C++ across enabled `03275`
calls; stack setup calls and known-return continuations are similarly fused.
Evaluator, character-sequence, computed, and error transfers remain independent
boundaries. Original call-return and branch entries remain dispatchable,
including returns from independently interpreted `03275`, `03303`, or `16254`.

For the probe `NUMBERREAD()=>` followed by `ABC`, this expansion reduces raw
steps from 712 to 14: zero in the three converted clusters, ten in the guarded
`07773..07777` prologue, and four at `03041..03042`. These are measurements of
this diagnostic probe, not replacements for the historical corpus counts.
Nested-diagnostic handling remains outside this expansion. Full-state fixtures
exercise the continuations and nested calls with disabled leaf addresses; the standard-function
test also checks diagnostic output and the absence of raw target-cluster steps.

### 1. Tagged Machine State

Keep the current `Word48`, 32K-word core, accumulator, and BESM index
registers. Add object decoders only when their tag tests are confirmed in the
original routines.

Initial address-preserving entries:

- `02750`: function validation and dispatch;
- `03206..03264`: ordinary function call/environment selection;
- `03275`, `03277`: POP value-stack push and pop;
- `20110..20123`: activation entry and argument transfer;
- `20124..20140`: activation construction and value-stack transfer.

### 2. Evaluator and Activation Semantics

Transliterate the routines above instruction block by instruction block.
Tests must compare:

- register and memory transitions from short BESM traces;
- function descriptor, environment, and entry fields;
- activation stack and POP value-stack positions;
- nested closure rebinding at each dynamic call.

The arity-3 debug sequence is the first closure conformance gate. Correct
source semantics require decremented `K` values `1, 0, 0`; original POPLAN
produces `1, 0, -1, -2, ...`.

### 3. Primitive Runtime

Port public routines using dictionary-derived entry points and original
control flow. Arithmetic, predicates, list access, assignment, printing, and
console input are sufficient for the first source-level corpus, but their
implementation remains address matched rather than replaced with a new
runtime API.

### 4. Original Compiler

Recover and transliterate the compiler in its observed call structure.
Confirmed public anchors include:

- `10217`: dictionary fragment `COMPIL`;
- `10421`: dictionary fragment `FNCOMP`;
- `03461..05213`: source compiler paths reached by top-level functions;
- `03566..03571`: additional path for captured lexical values;
- `04001..04116`: additional nested-function compiler paths.

The C++ compiler must emit the same POPLAN object and environment formats
consumed by the translated evaluator. It must not be replaced by a separately
designed grammar or AST evaluator.

### 5. Whole-System Conformance

Run the same POP-2 inputs through the historical and C++ systems:

- primitive arithmetic, strings, lists, and conditionals;
- the quine;
- recursive triangular-number variants;
- nested closure and argument-rotation probes;
- the 4x4x4 tic-tac-toe program;
- canonical and reduced Man-or-Boy tests.

Diagnostics, output values, generated object tags, and relevant activation
transitions are comparison points. Host I/O wrapping and the historical batch
greeting are not required to match.

### 6. Closure Fix

After the faithful baseline reproduces the bug, add one isolated correction
to closure-environment selection or restoration. Keep the original behavior
available as a conformance mode.

Validation proceeds in this order:

1. arity 3, `K=2`, returns `1` with dynamic `B` sequence `B0,B1,B0`;
2. arity 4, `K=3`, returns `1`;
3. canonical arity 5, `K=4`, returns `1`;
4. canonical Man-or-Boy at `K=10` returns `-67`.

The fix is acceptable only if the existing quine, primitive, recursion, and
larger-program conformance tests remain unchanged.


### Native storage milestone (2026-10-02)

The opt-in POP-level runtime now owns its allocator, dictionary, values, programs
and stable reference/pair payloads. Its collector/retry follows recovered
`05523..06046` semantics without machine execution. The reference backend retains
its address-preserving interfaces and independent instruction oracle. Native
fidelity here concerns logical identities, roots, free lists and allocation
outcomes, not emulated registers or bitmap memory. Compiler/activation costs and
recursive exhaustion remain open; see [native-allocation.md](native-allocation.md)
and [the next steps](../PLAN.md).


### Native compiler/activation accounting (2026-10-03)

The step 1 storage foundation is complete: native compiler storage and explicit
activation cost primitives now pass instruction-only differentials, including
all 19 emitter cases and separate entry/exit peaks. See
[native-accounting.md](native-accounting.md). Ordinary closure binding evidence
is at `03206..03260`; `11726..11757` is packed record access/update. The native
reader and actual function semantics remain subsequent steps. Neither hybrid
PC dispatch nor historical profile measurements changed in this milestone.


### Native reader and binding milestone (2026-10-05)

The opt-in native shell now has incremental reader/compiler state, variable
bindings, statement execution and top-level recovery. Source boundaries and
historical/raw comparisons are recorded in [native-reader.md](native-reader.md).
Character tables are bootstrap data, and operation provenance is not execution
PC dispatch. No generated BESM instructions or machine fallback enter this path.
No new hybrid dispatch entry is introduced, and earlier profile counts remain
unchanged. Whole-session allocation and recursion conformance remain open.


### Native conditional milestone and comparison correction (2026-10-06)

Native comparisons and conditional execution now lower to typed POP operations;
see [control evidence](native-control.md). Named functions and call frames remain open.
Nonnumeric comparison probes exposed incorrect zero tests in hybrid `06650`
and a missing `06656` operand reload. The corrected multiplicative sign checks
and diagnostic state pass full-state instruction-only differentials. No dispatch
entries or saved corpus measurements change.


### Native named functions and frames (2026-10-06)

Ordinary named functions now use explicit POP activation frames, reverse argument
binding and forward normal restoration of values/classes. Historical SETPOP
abandons the saves and retains active bindings. Stable function objects own their
compiled storage and are collected through native roots. See [function evidence](native-functions.md)
for verification and remaining syntax/diagnostic/accounting limits. No hybrid
dispatch entries or historical profile counts change.


### Native nested functions and rebinding (2026-10-07)

Ordinary nested definitions now retain shared child descriptors and lower
capture-load/store emissions directly to native operations. Explicit compiler
contexts preserve suspension; ordinary dynamic frames reproduce the historical
reduced Man-or-Boy decrement sequence. Canonical K=0..3 outputs match the
reference. See [nested-function evidence](native-nested-functions.md) for collection, identity,
mutation, recovery and verification coverage. Exact exhaustion remains open;
no hybrid dispatch entries or historical profile counts change.


### Native recursion boundary accounting (2026-10-10)

Native execution now charges its top-level context and the access extent of
ordinary argument rebuilding on the established two-load comparison path. The
triangular boundaries match historical probes; exhaustion rendering/recovery and
complete scheduling remain open. See [recursion status](native-recursion.md). No hybrid
dispatch or saved historical instruction counts change.


### Native Boolean conditions (2026-10-10)

AND/OR condition separators now lower the `04231..04240` decisions to typed
false/true branches. Direct NOT calls implement `03371` tagged-zero semantics.
See [Boolean evidence](native-booleans.md) for historical behavior, side effects,
suspension and recovery coverage. No hybrid dispatch entry or historical
instruction measurement changes.


## Native numeric primitives — 2026-10-11

Image-independent direct INTOF/SIGN calls now lower to typed native operations.
INTOF follows `03442..03450`; SIGN follows `10365..10401`. Exact-bit primitive
and historical fixture comparisons are documented in
[native numeric status](native-numeric-functions.md). No reference-backend dispatch
entry or historical profile count changes in this milestone.


## Native type predicates — 2026-10-11

Direct ISINTE (`03403`), ISREAL (`06605`) and ISFUNC (`06600`) now have
image-independent native operations, with historical fixtures and 126 raw
primitive comparisons. See [predicate evidence](native-type-predicates.md). No hybrid
dispatch entry or earlier historical profile count changed. First-class resident
aliases and general special-function execution remain unsupported.


## Native exhaustion phases — 2026-10-12

Native rebuilding follows read-watchpoint phases at `20132..20136`; ordered
comparisons rebuild their result, while simple calls rebuild their arguments.
Partial binding installation at `03217..03231` preserves pre-failure mutations.
Eight failure-state checkpoints and three exact recovery cases are documented
in [exhaustion evidence](native-exhaustion.md). No hybrid dispatch change.
Exact address-bearing diagnostics and full session accounting remain open.
