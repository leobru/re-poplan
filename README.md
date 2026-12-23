# re-poplan

Tools and notes for disassembling the BESM-6 POPLAN 2.1 (POP-2)
interpreter by Andrei Borisovich Khodulev.

## Requirements

- `dispak`, `besmtool`, and `disbesm6` from
  [besm6/dispak](https://github.com/besm6/dispak)
- volume `2148` installed where the BESM-6 tools can find it
- Python 3
- `expect` only for the legacy `poplan.expect` driver

The BESM-6 instruction notation used in the listings is documented in the
[instruction-set reference](https://raw.githubusercontent.com/besm6/c-compiler/refs/heads/main/docs/Besm6_Instruction_Set.md).

## Quick Start

Run the regression tests:

```sh
make test
```

Reproduce the binary image, a quine trace, an annotated listing, and the
dynamic call inventory:

```sh
make
```

Generated files are written under `build/`:

| File | Contents |
|---|---|
| `poplan.bin` | Zones `01201` through `01217` from volume `2148` |
| `trace.quine` | Instruction trace for `quine.pop2` |
| `quine.cov` | Emulator coverage map for the quine |
| `poplan.lst` | Trace-guided `disbesm6` listing using `poplan.sym` |
| `calls.md` | Direct-call counts, callers, link registers, and observed nesting |
| `dictionary.md` | Static dictionary words, tags, environments, and entry points |

Individual targets are available as `make image`, `make trace`,
`make listing`, `make calls`, and `make dictionary`.

The recovered [BEMSH sources](bemsh/README.md) are split into 140 modules and
assemble under historical Monitor Dubna, producing a native `*PERSO` library
and a byte-identical reconstruction of the full 92,160-byte image:

```sh
make bemsh
make bemsh-test
python3 tools/bemsh-poplan.py run quine.pop2
```

Both BEMSH libraries include a zero-length Madlen
[PROGRAM](src/bemsh-program.madlen) importing `PSTART`; `*EXECUTE` loads
them directly without a `*MAIN` card.

This requires the installed Monitor volumes `2048`, `2148` and the system macro package on `2099`.
The [verification report](docs/reports/bemsh-rebuild.md) records the assembly,
load audit and historical execution comparisons. `make bemsh-code-audit` checks
that established executable words are written as instructions in both source
variants; see the [code recovery report](docs/reports/bemsh-code-recovery.md).

For card input, TELE and a normal return to Monitor, the
[Dubna BEMSH source variant](bemsh/dubna/README.md) includes its own startup,
exit and card supplier. It assembles directly into a ready-to-run library:

```sh
make bemsh-dubna-test
tools/run-poplan-dubna.sh --library build/bemsh-dubna/poplan.perso.bin \
  tests/inputs/primitives.pop2
```

No image or object patches are applied. Add `--tele` for terminal interaction.

Build the separate size-optimized BESM image with `make size-optimized` and
validate it with `make size-optimized-test`. It reclaims 33 words for patches
while preserving the fixed image format and entry addresses. See the
[optimized-image report](docs/reports/size-optimized.md) for execution commands,
the reclaimed addresses and original-versus-optimized DISPAK comparisons.

The separate closure experiment builds with `make packed-image` and runs its
historical comparisons with `make packed-image-test`. It corrects Man-or-Boy
K=0..10 using packed BESM activations. See the [implementation and limits](docs/reports/packed-image.md)
before using it: collection, active SETPOP recovery and closure attributes are
explicitly unsupported in this prototype.

A smaller dynamic-extent experiment builds with `make stack-closure-image`;
`make stack-closure-test` checks it under DISPAK and raw C++. It uses 289 added
words, retains the original binding frames and moves one stack-partition
boundary. See the [measured patch and restrictions](docs/reports/minimal-closure-patch.md).

Run POPLAN through historical Monitor Dubna using the reconstructed
`PROGRAM`/`*PERSO` library (requires the verified MONITOR-80 3.7 volume `2048`):

```sh
make dubna-library
tools/run-poplan-dubna.sh tests/inputs/primitives.pop2
tools/run-poplan-dubna.sh --tele tests/inputs/primitives.pop2
make dubna-test dubna-tele-test
```

Batch mode reads the source as cards and prints on the АЦПУ. With `--tele`,
compilation starts at the terminal; enter `[CI].POPMESS.COMPILE;` to compile
the cards, then `^` to leave. The card adapter removes trailing spaces and
returns one newline for each card, including blank cards.
`--listing FILE` saves the printer output;
TELE sessions save it separately by default. Session decks and logs are kept
in `artifacts/`. See [the monitor adapter report](docs/reports/dubna-launch.md)
for the reconstructed ABI, edition differences and card-input rules.

The separate experimental Dubna library includes the closure correction and
enlarged stack for Man-or-Boy (`K=10` returns `-67`):

```sh
make dubna-stack-closures-test
tools/run-poplan-dubna.sh \
  --library build/dubna-stack-closures/poplan.perso.bin \
  tests/inputs/man-or-boy.pop2
```

It supports closures used while their defining activation is alive, with one
active binding family. GC, active SETPOP and closure-attribute access retain
the experiment's explicit unsupported stop. See the
[Dubna experiment details](docs/reports/dubna-launch.md#experimental-closures-under-monitor-dubna).

Run the historical `zone*.pop2` sources and combine their coverage with the
quine map:

```sh
make coverage-corpus
```

The report is written to `docs/reports/coverage-corpus.md`. The zone sources are kept
as conformance inputs. Lowercase Latin KOI-7 characters and the `` `{|}~``
positions in `zone1224.pop2` have been converted to UTF-8 Cyrillic with
`tools/convert-koi7-lower.py`; uppercase POP-2 syntax and other punctuation
remain unchanged.

Build and test the address-preserving C++ evaluator/activation translation:

```sh
make cpp-test
```

Run the extracted POPLAN image on the C++ execution layer:

```sh
make cpp-run
```

No-argument `poplan` locates `poplan.bin` next to the C++ build directory or
at `build/poplan.bin`, boots the historical interpreter, and evaluates POP-2
from standard input. For example:

```sh
echo '2+2=>' | build/cpp/poplan
```

prints `** 4`. The focused Э71 loopback demonstration remains available as
`build/cpp/poplan --io-demo`.

The image-independent `--native` development mode accepts numeric arithmetic
expressions with precedence and parentheses:

```sh
printf '%s\n' '2+3*4=>' '(2+3)*4=>' | build/cpp/poplan --native
```

This prints `14` and `20`. Native functions, variables, closures and Man-or-Boy
are not implemented yet; see [native runtime status](docs/native-runtime.md).

An explicit image path is also supported:

```sh
make image cpp
build/cpp/poplan --image build/poplan.bin
```

This mode boots the historical interpreter, prints its `ПОПЛАН 2.1` greeting,
prompts with `:`, reads POP-2 source from standard input, compiles it into
generated BESM instructions through Э75, and evaluates it. A reproducible
quine check is available as:

```sh
make cpp-quine
```

The executable's GOST-10859 output conversion preserves the historical mixed
Cyrillic/Latin glyphs used by the existing regression fixtures. Input is
decoded as UTF-8; uppercase and lowercase Russian letters are mapped to the
uppercase-only GOST alphabet, including its noncontiguous `Ъ` code.

Image execution is hybrid: whenever the PC reaches the left-half entry of an
implemented `pXXXXX` routine, that semantic C++ routine runs as one machine
step and returns its continuation address. Generated routines starting at
`036000` or above are decoded from memory and execute their observed straight-
line `stx`, `xts`, `utc`, and `vtm` operations as one semantic unit, returning
at the first `uj` or `vjm`. An unfamiliar generated opcode retains ordinary
instruction fallback. `POPLAN_ROUTINE_TRACE=1` prints each such dispatch;
`POPLAN_INTERPRET_ONLY=1` disables semantic dispatch for differential trace
comparisons. `POPLAN_DISABLE_TRANSLATED_ROUTINES=03235,03261` disables selected
octal entries when isolating a semantic mismatch.

All immutable-image code reached by the quine now has semantic dispatch,
including its 98 direct `vjm` targets, computed continuations, short
trampolines, and blocking `20205` console-input operation. Generated quine code
occurs at `32535..32566` and `65556..65765`; the high block is handled by
generated-routine semantic dispatch, and the low family now has explicit
semantic entries. A fresh quine trace makes 11,437 semantic dispatches and has
zero raw instruction steps.

All code reached by `zone1224.pop2` now has semantic dispatch, including the
low generated family at `32535..32566`. A fresh trace makes 265,316 semantic
dispatches and has zero raw instruction steps.

All code reached while loading `zone1222.pop2` likewise has semantic dispatch.
The former `03474` and `17122..17127` instruction path is represented by four
call-preserving semantic entries; a fresh trace makes 66,970 semantic
dispatches and zero raw instruction steps.

The complete fixed-seed `ttt.pop2` session through moves `0 0 0` and `1 1 1`
likewise has semantic dispatch for every executed instruction path. The
scripted session makes 789,885 semantic dispatches and has zero raw steps.

Extracode `050` implements the BESM-6 floating-point square root (`000`), sine
(`001`), cosine (`002`), arctangent (`003`), arcsine (`004`), natural logarithm
(`005`), and exponential (`006`) operations and clears the remainder register.
Extracode `053` with address `010` returns local time since midnight in
1/50-second jiffies, including the current 20 ms fraction.
Dictionary primitive `POPDAT` dispatches semantically at `15667` and `15672`.
It uses the host local calendar to fill the original eight-character POP
string as `DD.MM.YY` and returns the same current-time jiffy value as its
second result.
Extracode `063` with address `004` returns elapsed image-execution time in the
same 1/50-second units.
Extracode `070` reads logical disk `057` from the flat `poplib.bin` in the
current directory. The control word may be in memory or, for effective address
zero, in ACC; each selected zone is decoded as `02000` big-endian six-byte BESM
words and transferred to the requested memory page. Explicit mounts override
this default, including POPLIB reads on unit `057`:

```sh
build/cpp/poplan --disk 57=library.bin --disk-rw 56=scratch.bin < input.pop2
```

Unit numbers are octal `00..77`; options may repeat for distinct units.
Images must already exist and contain whole 6144-byte zones. Read-only mounts
reject writes; writable mounts persist changes without creating or extending
files. Mounts cannot be combined with `--native` or `--io-demo`.

Hybrid POPMESS semantically handles `MI`, `MO`, their `MIП`/`MOП` character
conversion variants (Cyrillic П), console `TI`/`CI`/`TO`/`LPO`, and `CLOSE`.
Constructors retain historical permissive arguments and descriptor reuse.
Unmounted transfers and seek operations fail explicitly. Diagnostic text
(historically the catalog in zone `01200` of volume `2148`) is a Unicode table
in `src/poplan.cpp`. The host prints it at `03106` in hybrid and
instruction-only execution alike; nothing reads `42/01200`.
DIMON files, other historical devices, and record-oriented `MIR`/`MOR`
are not covered by this semantic port. See
[POPMESS verification](docs/reports/popmess.md).
`tools/run-dispak.sh` imports the same flat file into physical volume `2157`
with `besmtool write 2157 --start=0 --from-file=poplib.bin` before running
dispak.
`LIBRARY` dispatches semantically after its two identifiers have been decoded,
at `14662`. An emulator-native POPLIB directory supplies source text through
existing `CHARIN` interface; an absent, malformed, or unmatched native
directory takes the original `NTR 3; VJM 14723(16)` path. Build a FOURS image
from the recovered source zone and run it with:

```sh
tools/make-poplib.py poplib.bin \
    --entry POPLIB FOURS zone1220.bin 9172 \
    --entry POPLIB DEBUG zone1222.pop2 - \
    --entry POPLIB MEMOFNS zone1223.pop2 - \
    --entry POPLIB EXAMPL zone1224.pop2 -
printf '%s\n' '[POPLIB FOURS].LIBRARY.COMPILE;' | build/cpp/poplan
```

The explicit length excludes the non-source marker and patterned fill after
byte 9172. The native directory layout is documented in
[`docs/poplib-format.md`](docs/poplib-format.md).
Extracode `064` formatted output is accepted as a no-op; POPLAN's emulated
console path uses `Э71` for observable terminal I/O.
Extracode `074` with address `000` terminates image execution normally.

Set `POPLAN_E70_TRACE=1` to print decoded disk controls and
`POPLAN_CPU_DETAIL_TRACE=1` to print decoded raw instructions with their
effective addresses and register state.

The historical UTF-8 Cyrillic example corpus can be checked in both hybrid
and instruction-only modes with:

```sh
make cpp-zone1224
```

## Running POPLAN

Interactive session:

```sh
tools/run-dispak.sh --bootstrap poplan.b6
```

Run a source file from standard input:

```sh
tools/run-dispak.sh --bootstrap poplan.b6 < file.pop2
```

Generate a trace:

```sh
tools/run-dispak.sh --bootstrap -t -t poplan.b6 < file.pop2 > output 2> trace
```

The wrapper gives `dispak` a private HOME under `/tmp` and links volume
`2148` from the real `$HOME/.besm6`. This keeps emulator state out of the
user's HOME and makes repeated sandboxed runs noninteractive. Override the
binary, source disk directory, or state directory with `DISPAK`,
`BESM6_DISK_DIR`, or `POPLAN_DISPAK_HOME`.

POPLAN has no terminal EOF convention of its own. Type `^` to leave an
interactive session. A redirected `dispak` process also terminates when its
host input reaches EOF.

The messages and diagnostics are in Russian UTF-8. POPLAN output mixes Latin
and Cyrillic glyphs according to the BESM-6 character encoding, so apparently
identical letters must not be normalized in regression fixtures.

## Image Extraction

`tools/extract-image.sh` performs the canonical extraction:

```sh
besmtool dump 2148 --start=01201 --length=017 --to-file=build/poplan.bin
```

The extracted image is 92,160 bytes, or 15,360 BESM-6 words. See
[ANALYSIS.md](ANALYSIS.md) for the disk-to-memory mapping and known entry
points.

## Inputs

- `quine.pop2` is the source-level quine used by the smoke test and trace.
- `tests/expected/quine.out` is its current normalized output.
- `quine2.pop2` records an older character-rendering variant.
- `quine3.pop2` is a complete historical transcript with volatile timestamps.
- `ttt.pop2` is a 4x4x4 tic-tac-toe program used as a larger compiler and
  startup probe.
- `tests/inputs/primitives.pop2` isolates arithmetic, string output, list
  access, and conditional execution.
- `tests/inputs/language-coverage.pop2` exercises the supported surface of the
  [POP-2 reference language](docs/language-coverage.md) under historical,
  hybrid, and instruction-only execution.
- `tests/inputs/standard-functions-coverage.pop2` exercises the deterministic
  intersection of the [reference standard functions](docs/standard-functions-coverage.md)
  and POPLAN's resident dictionary in the same three execution modes.
- `zone1222.pop2`, `zone1223.pop2`, and `zone1224.pop2` are historical library
  and example sources used as compiler/runtime coverage inputs.
- `poplan.expect` is a legacy interactive driver for the copy of the game
  stored on the historical disk.

## Loader Task

`poplan.b6` is a Dubna batch-language loader:

```text
USER 419900^
DISK 42(2148)^
TELE^
BEG 75777^
E
B 75777
K 00 170 6000
C 0010 3700 0042 1200
E
FINISH
```

The instruction at `75777` invokes extracode `070` using the control word at
`76000`, reading zone `01200` from handle `42`. The zone contains the POPLAN
loader, which reads the main image and transfers to `01000`.

## Repository Map

- [ANALYSIS.md](ANALYSIS.md): memory layout, bootstrap flow, known semantics,
  and prioritized reverse-engineering work.
- [Original implementation guide](docs/original-implementation.md): compiler
  pipeline, decoded generated function, metadata and binding tables, segmented
  work stacks, memory ownership, and the closure-rebinding mechanism.
- [subroutines-from-trace.md](subroutines-from-trace.md): semantic routine
  catalog grounded in interactive traces.
- [docs/original-structure.md](docs/original-structure.md): tagged objects,
  compiler coverage regions, and the Man-or-Boy storage diagnosis.
- [docs/diagnostic-path.md](docs/diagnostic-path.md): traced syntax-error
  reporting and its address-preserving C++ translation.
- [docs/language-coverage.md](docs/language-coverage.md): POP-2 reference
  syntax and executable language coverage.
- [docs/standard-functions-coverage.md](docs/standard-functions-coverage.md):
  reference standard functions compared with POPLAN's resident dictionary.
- [docs/cpp-port-plan.md](docs/cpp-port-plan.md): address-preserving C++ port
  order, conformance gates, and baseline/fixed closure semantics.
- [poplan.sym](poplan.sym): labels and code entries consumed by `disbesm6`.
- [docs/artifacts.md](docs/artifacts.md): generated-artifact policy and
  provenance.
- [tools](tools): extraction, tracing, disassembly, normalization, and trace
  analysis.
- [tests](tests): smoke tests and tool unit tests.
