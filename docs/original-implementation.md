# How the original POPLAN implementation fits together

Review dated 2026-12-14, based on `build/poplan.bin`, the annotated listing,
the address-preserving C++ translation, and fresh instruction-only checkpoints.
Addresses and encoded words are octal. Sizes and bit positions are decimal;
bit 0 is the least-significant bit. This describes historical BESM-6 POPLAN.

## The organizing structure

POPLAN has an incremental source compiler, an allocator/collector, and a callable
runtime. A complete source unit becomes a small BESM program and is then
executed. Runtime compilation, macro callbacks and readers re-enter the same
machinery. The code mixes manually structured helpers and machine-code bodies
using the compiled POP calling conventions; the binary alone does not establish
the original source language of every resident body.

```mermaid
flowchart TD
  C[Console / character supplier] --> T[Physical tokens and PROGLIST]
  T --> R[06343 reader and macro processing]
  R --> P[Compiler decisions / mutable dictionary properties]
  P --> I[Linked two-word intermediate nodes]
  I --> F[05007 finalization / 05052 selectors / 05124 stores]
  F --> G[BESM code plus function metadata]
  G --> D[02750 callable dispatch]
  D --> E[03206 binding setup]
  E --> X[Generated code / resident routines]
  X --> U[03235 result export and restoration]
  X --> R
  X --> A[05430 allocation / 05523 collection]
```

`02750` checks a function tag and transfers control. It does not parse an
expression or interpret an AST. `06343` is an item-reader wrapper with macro
handling, rather than the whole compiler. These distinctions explain why a
single high-level action crosses many routines formerly described simply as
"evaluator" or "compiler wrapper".

Useful subsystem anchors:

| Role | Established entries/storage |
|---|---|
| Entry, initialization and top-level orchestration | `01000`, `05230`, `01004` |
| Names and dictionary lookup | `01107..01166`; bucket table `01200..01377`; resident records `01400..02737` |
| Character/token suppliers and item reader | `20170`, `20245`, `25370`, `06526`, `06343` |
| Source compilation and intermediate operations | Clusters `03461..05213`, `17070..17774`, and their `25421..` continuations |
| Function metadata, sizing and instruction emission | `05007..05157`, `05160`, `11464`, `17624` |
| Callable dispatch, binding and return | `02750..03005`, `03206..03264` |
| POP stack and hardware-stack argument staging | `03275`, `03277`, `03303`, `20110`, `20124` |
| Work stacks | `17254..17342`; descriptors `17353`, `17355` |
| Heap allocation, sized release and collection | `05430`, `05447`, `03506`, `05523..06046` |
| Error reporting and reset | `03014..03152`, `13370..13411` |

These are working boundaries, not a claim that every word in each interval is
code or belongs to one routine.

## Dictionary, values, and compiled references

Each resident dictionary record has four words:

| Offset | Meaning |
|---|---|
| `+0` | Packed six-character name |
| `+1` | Word object's component, exposed by MEANING; initially UNDEF |
| `+2` | Identifier properties, with a collision-chain link in the low address field |
| `+3` | Current variable/function binding, exposed by VALOF |

The earlier "class word" description of `+1` is misleading: `650` is the
initial UNDEF value, not an immutable record class. Getter `10144..10151`
loads `word_address+1`; its updater stores through that same component. A fresh
historical/raw/hybrid probe sets X=77, observes MEANING("X") as UNDEF, then
sets MEANING("X")=99 and observes X=77 with component 99. Property word `+2`
is structured data, not just an operator priority.

`01107` derives the hash from the packed name; `01122` selects one of 256
bucket halves and follows collision links. A miss allocates four words through
`05430`. The alternate `01167` shares the hash-chain mechanism but allocates
two-word records for full-word values. The C++ shortcut for initial dictionary
names is a port implementation detail, not the historical lookup algorithm.

Compiled references can directly name a **binding cell**, rather than repeat
dictionary lookup on every use. For a dictionary record at `a`, that cell is
`a+3`, and its predecessor `a+2` is the property/link word. This distinction is
essential to understanding `03206`: its table addresses can point to dictionary
bindings, not only to newly generated capture slots.

POP values occupy full 48-bit words. The familiar `640`, `644`, `660`, `710`,
`714`, `720` and `724` classes distinguish integers, words, functions, strings,
pairs, lists and references. Numbers and compound values are manipulated using
the exact masks of their routines. NIL is the particular interned word
`6440000000002044`; it is neither raw zero nor integer zero. See [DATA.md](../DATA.md)
for the numeric and object encodings.

## What the function's environment field actually points to

A function value carries a callable family tag, special flag, metadata address
in bits 38..24, and code address in bits 14..0. The historical name
"environment" for the metadata field is convenient but does not imply a
retained lexical activation.

For **compiled ordinary functions**, `05021..05040` constructs this five-word
metadata block:

| Offset | Meaning | Evidence |
|---|---|---|
| `+0` | Code length in words | `05035` stores the finalized size before allocating code |
| `+1` | FNPROPS | Getter `10574..10576`, updater `10633..10636` |
| `+2` | UPDATER | Getter `10564..10566`, updater `10627..10632`; indirect updater dispatch `02770..03005` |
| `+3` | Tagged pointer to the counted binding table, or a tagged null pointer | `05026`; consumed by `03206` and `03235` |
| `+4` | Tagged pointer to a counted constant/captured-value table, or tagged null | `05030`; contains complete retained values, including nested function descriptors |

The table header's low field counts all words, including the header. A header
with low value 2 therefore precedes one payload, not two. Headers and table
pointers carry other bits which must be preserved.

This layout is not a universal interpretation of every function class. For
example, `FNPART` at `10604` uses a validated partial-function layout, and the
`664` special path at `15765` expands its own counted vector before dispatching
its underlying callable. The ordinary binding table and a partial application's
frozen arguments must not be conflated.

## Compilation has an intermediate representation

`04447` appends a two-word operation node. Its first word has a selector in
bits 47..39 and an operation-dependent payload; its second word supplies the
next-node address. `04463` holds the current chain head and `04464` the append
location. The list is sized, sometimes rewritten, and then lowered into a
separately allocated code extent.

`05045..05051` extracts the selector, selects a template, and branches through
`05052 + selector`. This is a compiler's instruction-selection table, not an
execution-time bytecode interpreter. Labels contribute no final code word;
most supported emission operations contribute one. `05124` stores an emitted
word through `Э75` and advances the destination. `05143` emits the final return,
and `05147` returns the temporary IR nodes to the size-two free chain through
`03531`. Constant and binding chains are copied into counted vectors through
`05160`; their lifetimes differ from those of the operation nodes.

An ordinary nested declaration uses `17160/17161` to append a load of the
already compiled child descriptor followed by a store to its name. Reaching
that declaration again loads the same descriptor. The native experiment's
creation of a distinct environment instance per defining activation is an
additional operation, not something already implied by the original descriptor.

## A fully decoded example: `FUNCTI F X; X+1; END;`

Fresh instruction-only execution used this prefix:

```text
VARS X;77->X;
FUNCTI F X;X+1;END;
F(5)=>
X=>
```

The function descriptor is `6606576300065715`: metadata at `65763`, code at
`65715`. The metadata's binding-table pointer is `7040000000065723`. At `65723`
the header is `0000000100000002`; its sole payload is `0000000200065773`.
The payload addresses X's current value cell `65773`, with the argument flag
at bit 25. Immediately before the call, X holds tagged decimal 77.

The intermediate nodes, in chain order, have selectors `014,017,017,021,015`:
argument transfer for zero staged arguments, load X into the hardware-stack
expression convention, load the literal 1 in the same convention, direct checked
addition, then rebuild one result onto the POP stack. The literal 1 is retained
in a full-word interned cell at `65737`. The final code is:

```text
65715   уиа 0(М16)       ; count = 0
        пв 20110(М15)   ; no staged arguments to transfer
65716   мода 65773
        счм             ; stage old ACC; load current X
65717   мода 65737
        счм             ; stage X; load literal 1
65720   пв 06733(М15)   ; checked numeric addition
        мода
65721   уиа 1(М16)
        пв 20124(М15)   ; rebuild one result on POP stack
65722   пб 03235        ; export results/restore bindings and caller
        мода
```

The right-half `мода` after the call at `65720` is skipped by the call/return
convention; it is layout padding. The final right half is also not reached
through the preceding unconditional transfer. Generalizing all padding as
freely removable would be unsafe for computed entries.

This is five two-word IR nodes lowered to six machine words, including the
return. At entry to `65715`, X is 5; immediately before return at `65722`, X is
still 5 and the result 6 is on the POP stack. After the restoration loop reaches
`03257`, X is 77 again. Historical, hybrid and instruction-only runs all print
6 followed by 77. Addresses belong to this exact input/session and are not
constants to recognize in the implementation.

The example also shows that POP's data stack is not the only expression store.
The compiler selects accumulator/hardware-stack arithmetic paths and later
converts their results to POP-stack values. A decompilation that replaces every
load with a generic POP push would miss this convention and its storage costs.

## Binding entry, result export, and restoration

The dispatcher's three scratch words are `03272` (pending full function value),
`03273` (pending metadata address), and `03274` (currently executing function).
The saved header on the hardware stack restores the previous current function
and caller link. Functions without metadata use the `03261` trampoline; compiled
functions use `03206` even if their binding table is empty.

`03206` visits binding-table payloads in **reverse** order. For each value-cell
address `v`, it:

1. Saves `M[v]` and the selected high property bits of `M[v-1]` on the hardware
   stack. The mask is `7600000000000000`, bits 47..43; the rest of the
   predecessor word is preserved.
2. Installs the binding entry's corresponding property bits and initializes
   `M[v]` to `6500000000000000` (UNDEF).
3. If bit 25 of the entry is set, consumes one actual value via `03277` and
   installs it in `M[v]`.

The callee's return link is `03235`. That routine visits the same table
**forward**, optionally pushes a result cell when bit 24 is set, and restores
the saved value and selected property bits. It finally restores the caller link
and preceding current-function descriptor at `03257..03260`.

The retained binding frame therefore costs `2 + 2*n` words for n binding cells,
before expression/argument staging and temporary entry/exit peaks. The example
F has one cell and retains four words. The old label `BIND_ENVIRONMENT` for
`03235` is retained, but "result export and binding restoration" is more precise
for this normal-return use. Neither entry nor exit scans the constant table to
install a defining activation's free-variable values.

This explains the closure failure structurally. OUTER's X and nested B name are
saved and restored during OUTER's ordinary call. The compiled child B itself
has no local/formal binding table if it declares none; it reads the same X cell
used by the currently active OUTER or an unrelated dynamic caller. A fresh probe
confirms that `OUTER(12)` and `OUTER(34)` return equal function values, and a
separately defined `USE X; G(); END` makes the escaped G see USE's X=23.

## Two additional segmented work stacks

The helpers formerly described as generic shared-table reads and writes implement
two LIFO stacks. Their exact higher-level role varies by caller, so the new
symbols identify their descriptor addresses rather than guessing "operator" or
"syntax" stacks:

| Pop entry | Push entry | Two-word descriptor |
|---|---|---|
| `17337` / STACK_17353_POP | `17340` / STACK_17353_PUSH | `17353..17354` |
| `17341` / STACK_17355_POP | `17342` / STACK_17355_PUSH | `17355..17356` |

The first descriptor word holds a segment base; the second holds the next-free
index. A 16-word segment has a backward link in word 0 and payloads in words
1..15. Empty means next=1; full means next=16.

- Shared push `17275` stores at `base+next` and increments next. A full segment
  calls `05430` for 16 words. `17306` tags the old base with `670`, writes that
  link at new word 0, installs the new base and first payload, and sets next=2.
- Shared pop `17254` decrements next and returns that payload. When next was 1,
  `17260` follows the segment header. A tagged link permits release of the old
  16-word segment through `03506`; the preceding segment resumes at next=15
  while its payload 15 is returned. An unlinked empty bottom selects error 12002.
- `17330` drains linked segments and resets the bottom segment's index. SETPOP
  invokes it separately for both descriptors at `13370/13375`.

Independent raw tests on a copy of the post-startup machine pushed 40 tagged
values through each public wrapper pair and popped all 40 in reverse order.
Both crossed allocations at pushes 16 and 31, returned to the original segment
with index 1, and restored the original hardware-stack pointer. Their translated
dispatch counts were zero. These are software data stacks in addition to r6 and
r17, not aliases of either register stack.

## Memory ownership and recovery

The initial heap starts at `33064`, taken from the low field of `M[00017]`, and
extends to `65777`; `M[17010]=66000` supplies its exclusive limit. The allocator
uses exact-size free chains below `021` and a common first-fit extent chain;
splitting allocates from an extent's high end. Generated code, binding vectors,
dictionary records and ordinary objects all compete for this storage.

r17 grows upward from the `66000` area for links, binding saves and temporary
values; r6 grows downward from `70000` for POP values. The programmed watchpoint
is `67000` (`M[17012]`), not a POP recursion counter. Separately, the collector
uses supervisor scratch/bitmap storage in the upper core. Zero-filled words
inside any of these tables or buffers are owned storage.

The heap starts **inside** the extracted file's `00000..35777` range.
Consequently, a low generated address such as `32535` cannot be classified by a
single threshold either: that particular region is rewritten by runtime paths.
Image extent, lifetime, and observed writes must be kept distinct. See
[the disk comparison](reports/poplan-volumes-2148-2248.md) and
[patch-space assessment](reports/original-bugs-patch-space.md).

Diagnostic `03014` packages context as POP arguments and dispatches ERRFUN;
reporting can execute POP callbacks. Normal returns use the binding restoration
described above. SETPOP instead resets runtime/compiler stacks and control state;
it does not perform a sequence of ordinary returns restoring every binding save.
This is why error recovery can leave the failed invocation's variable values
visible. The original disk message catalog and the C++ Unicode service at
`03106` are different implementations of the text supply; current host text
must not be mistaken for recovered original executable code.

## Evidence, limits, and next useful work

The subsequent [optimizer investigation](reports/original-optimizer.md) verifies
the documented source-level switch and a concrete stack/call rewrite. It also
checks that disabling optimization alone does not correct closure rebinding.
The complete optimizer rewrite catalogue remains open.

Fresh evidence is retained under `artifacts/structure-review/`:
`probe.pop2`, the three normalized-equivalent execution outputs, and
`checkpoints.txt` containing IR, metadata, generated words and execution states.
The observation harness is saved as `probe-source.txt`; it was compiled outside
the repository's implementation and run with translated routines disabled.
Both segmented-stack tests and the full 93,391-step source probe reported zero
translated dispatches. The harness's host-step count includes input retries and
is not a historical dispak instruction-count measurement.

The harness can be rebuilt and rerun without adding a project C++ source:

```sh
c++ -std=c++17 -Iinclude -x c++ artifacts/structure-review/probe-source.txt \
    -x none build/cpp/libpoplan_core.a -o /tmp/re-poplan-structure-probe
/tmp/re-poplan-structure-probe > artifacts/structure-review/checkpoints.txt
```

`word-components.pop2` and its three backend outputs separately verify the
MEANING layout. The first output is the original Russian rendering of UNDEF
(`НЕОПРЕДЕЛЕН`), not the English word used in the explanation above.

The layout and instruction behavior above are directly checked; the original
authoring language, full optimizer rewrite catalogue, exact semantic role of
every compiler-state offset, and a collector-compatible representation for
correct lexical closures remain open. The code has not been renamed into an
invented high-level parser, nor has the original closure behavior been changed.

The next productive decompilation targets are the selector/rewrite tables around
`17624`, source operator handling around `03724`, and the links between nested
definition construction (`17160/17161`), ordinary binding metadata, and collector
traversal. Those provide the missing connections needed to design a BESM closure
patch rather than merely rerun its failure.

Verification completed: both focused raw work-stack tests passed; historical,
hybrid and instruction-only source probes agreed; all 23 CTests passed
(85.99 seconds); `make test`, `make cpp-quine` and `make cpp-zone1224` passed.
`make listing dictionary` regenerated the artifacts with all six new symbol
names. Local guide links, whitespace checks and the unchanged image SHA-256
were checked. Logs are under `artifacts/structure-review/`. Changes are limited
to documentation and symbol annotations; no execution code was changed.
