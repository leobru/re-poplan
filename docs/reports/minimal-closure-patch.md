# Smaller BESM closure correction for Man-or-Boy

Implemented and tested 2026-12-15. Addresses are octal; sizes and counts are
decimal. This is the smallest assembled and tested candidate found in this
investigation, **not a proof of the absolute minimum** or a complete POPLAN fix.

The candidate adds **289 words / 1,734 bytes** and corrects canonical K=0..10
under historical DISPAK and instruction-only C++. K=10 returns **-67**.
It retains the original binding-save and binding-restore loops. Its restriction
is dynamic-extent closures over one active binding family, which covers
Man-or-Boy. Escaping closures and other unsupported operations stop explicitly.

The preceding fixes and larger packed-activation experiment were committed as
`c13a19d` ("Implemented and validated experimental packed BESM closure
activations"). This smaller candidate is a separate image and investigation.

## Reproduction

```sh
make stack-closure-image
make stack-closure-test
POPLAN_INTERPRET_ONLY=1 build/cpp/poplan \
  --image build/poplan-stack-closures.bin < tests/inputs/man-or-boy.pop2
```

The Make targets generate the image, map and symbols. The test copies volume
2148 into `artifacts/minimal-closures/historical-home/.besm6/2148`, installs and
dumps back the image, and runs historical code through `tools/run-dispak.sh`.
It verifies that the original source volume and reference image are unchanged.
Logs, control images and comparisons remain under `artifacts/minimal-closures/`.
Use instruction-only C++ for the patched image: hybrid routines implement the
original image, whose instructions have deliberately changed here.

Source image SHA-256:
`98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9`.

Patched image SHA-256:
`ec362508fdedfb3ecc7ae1c7122359859075c3ee85fe8824a0dbb40a23ef1c07`.

## Essential changes and development guards

| Location | Change | Reason |
|---|---|---|
| `02750` | Jump to closure-aware dispatch | Select the defining activation, then invoke the original prototype through ordinary dispatch |
| `03210` | Jump to an entry hook, then resume at `03212` | Track recursive entries of the captured binding family; retain the original save loop |
| `03257` | Jump to a return hook | Retire the activation after the original restore loop, then perform the original header pops |
| `05107`, right half | Replace the capture-load template's call to `03301` with the constructor | Create a new closure when the generated declaration executes |
| `00017`, low address | Advance the heap floor from `33064` to `33525` | Reserve exactly the added 289 words |
| `05202` | Change optimizer switch from 1 to 0 | Keep capture loads from being rewritten into paths that bypass the constructor |
| `17010` | Change heap limit / hardware-stack base from `66000` to `44000` | Make the correct K=10 call tree fit |
| `05523`, `10666`, `13370` | Jumps to GC, attributes and SETPOP guards | Stop incomplete operations explicitly |

Thus there are **four essential execution/template locations, three data words
and three guard locations** outside the added block: ten modified existing
words in total. Only the right half of `05107` changes. The original source
compiler still generates and executes BESM instructions; no host closure hook
implements the result. Ordinary binding-load template `05100` stays unchanged.

The new block is `33064..33524`: 234 words of instructions, alignment and
diagnostic text, plus 55 words of constants and scratch state. It fits inside
the previously identified 460-word loaded reservation candidate
`33064..33777`, with 171 words left to the heap. No loader extension or
size-optimization pass is needed. The flat image remains 92,160 bytes.

## Reusing the original frames

The listing at `03206..03234` establishes this frame for n own bindings:

| Slot | Original contents | Added information |
|---|---|---|
| S | Previous full current-function descriptor | None |
| S+1 | 15-bit return link | Activation-record pointer in bits 15..29 |
| S+2 onward | Saved value/property pairs, two words per binding | None |

Bit positions here are zero-based. `STI M15` still takes only the low 15 bits
of the packed link. The hook preserves the original `ATX 03274` and resumes
the metadata load before `03212`; a pending WTC modifier must be consumed by
that load, rather than by a jump to `03211`.

One additional heap word per tracked invocation holds the previous visible
owner pointer in bits 0..14, its parked binding-row address in bits 15..29,
and an alive flag in bit 45. A zero parked address means that the owner's
values are currently installed in the dictionary. The first nested declaration
lazily promotes its parent frame; subsequent recursive entries create their
record before the original save loop parks the preceding values.

A new closure takes one more heap word: three 15-bit fields name its original
prototype literal cell, defining activation record, and binding-family metadata.
Its function value keeps the original code entry, replaces the metadata field
with this header address and sets unused bit 23. This is an instance identity,
not an altered shared prototype. The dispatcher resolves the header before
ordinary metadata access.

When the target owner is already visible, dispatch simply unwraps the
prototype. Otherwise it swaps the target's parked row with dictionary cells,
including the original five property bits per binding. It updates both
owners' row locations and pushes one context word containing the real return
link and previous owner pointer. The original child call and return proceed.
A continuation swaps back through the previous owner's **current** location.
Nested swaps can move a parked row, so remembering a fixed row address would
lose mutations or restore the wrong activation.

This uses the shared mutable-cell correction from the native experiment, while
keeping the historical shallow dictionary bindings and frame layouts. There is
no nine-slot limit: a ten-formal fixture passes. M14 serves as a private data
base inside each hook and is restored before original execution resumes.
Scratch helpers call no POP user code; allocation failure reaches the GC guard.
M13 needs no save because neither the helpers nor `05430/05447` alter it.

## Capacity is a separate change

For Man-or-Boy, A has seven own bindings, so its original frame is 16 words;
B has no own bindings, so its original frame is two words. The deepest correct
K=10 nesting has 512 A calls, 511 B calls and one leaf call: approximately
**9,216 frame words**, before outer/runtime frames and closure-switch contexts.
The original `66000..67000` hardware-stack interval provides only 512 words.
Correct closure selection alone cannot make that call tree fit there.

The experiment moves **only `17010`**, giving the hardware stack the interval
`44000..67000`. The original POP-stack base `70000` and supervisor read-watchpoint
`67000` are unchanged. This trades heap capacity for stack capacity, rather
than disabling exhaustion checks. The resulting common heap is 4,267 words.

Historical control runs restore just one word in the otherwise corrected image:

| Control | Result |
|---|---|
| Original `17010=66000`, K=5 | Correct result 0 |
| Original `17010=66000`, K=6 | Error 13000 at the original watchpoint; attempted recovery reaches the active-SETPOP guard |
| Optimizer `05202=1`, K=4, enlarged stack retained | Error 13000; this constructor/template arrangement requires the optimizer disabled |

The raw CPU does not enforce the historical supervisor watchpoint; the capacity
control therefore runs under DISPAK. An exploratory raw optimizer-on run also
fails (error 12010). Broken optimizer-on behavior is not claimed to conform
between emulators. The supported optimizer-off cases agree.

The actual K=10 raw probe measures:

| Measurement | Result |
|---|---:|
| Result | -67 |
| Added activation records / closure headers | 722 / 722 words |
| Physical binding-view switches | 610 |
| Common-heap used peak, including bucket-retained storage | 1,629 words |
| Common-heap space remaining at that peak | 2,638 words |
| Highest r17 | `66211` |
| Increase above configured hardware-stack base | 9,353 words |
| Hardware-stack margin below watchpoint | 375 words |
| Lowest r6 | `67770` |
| Visible owner after evaluation | 0 |
| Instruction-only C++ steps | 1,384,580 |
| Semantic dispatches | **0** |

The probe checks that code is unchanged, free-list accounting fits the heap,
and the two stacks stay on their respective sides of the watchpoint at the
runtime checkpoints. This is a new measurement; previous packed/native counts
are unchanged. The larger [736-word experiment](packed-image.md) provides
broader environment behavior and fits the original stack partition by changing
all ordinary frames. The smaller patch instead keeps those frames and moves
one partition boundary.

## Limits and remaining reductions

- One binding family may be active. A recursive A, its zero-local B and
  zero-local dynamic helpers are supported. An unrelated function with its own
  bindings while the family is active reports unsupported. Sequential families
  can be promoted when no owner is active.
- A closure may run only while its defining activation is alive. Calling it
  after that activation returns stops explicitly. Distinct executions of a
  declaration with a captured owner have distinct header identities, including
  repeated execution inside the same activation. Empty-parent declarations
  retain their original behavior.
- GC, active SETPOP and common function-attribute access through a new instance
  print `STACK CLOSURE UNSUPPORTED` and terminate. Records and headers are not
  freed; making them visible to the collector requires more work. Other
  historical inspection, callback and runtime-compilation paths remain unaudited.
- The builder disables the optimizer globally. The documented source calls
  `СЛУЖ(0,5,2)` and `СЛУЖ(1,5,2)` can instead bracket A's definition; this
  arrangement also passes K=10 with the closure patch and enlarged stack.
  Disabling optimization alone does not fix the original interpreter. See the
  [optimizer investigation](original-optimizer.md) for checkpoints and controls.
- This builder requires the exact original image hash and writes a separate
  output. It has not been combined with the size-optimized image.

No one-instruction correction has been established. The original descriptor
contains no defining-activation identity; the reduced failure needs both distinct
instances and retained mutable binding ownership. This experiment shows that
those can be added without replacing all frames. Further register allocation
and helper inlining may reduce its size; 289 words is a measured upper bound
for this restricted solution, not a lower bound for a general correction.

## Verification

The focused suite passes **24 complete cases** in raw C++ and DISPAK: trivial
arithmetic, the quine, K=0..10, reduced rebinding, ordinary restoration, live
mutation, dynamic helpers, full BESM numeric/NIL values, pair aliasing, swapped
values and pairs, APPLY, repeated declarations in one environment, and ten
formals. Five further cases verify
explicit stops for a retired owner, a foreign binding family, active SETPOP,
attributes and GC. Three historical controls isolate the stack and optimizer
requirements. The K=10 raw state probe additionally verifies the figures above.

All 23 regular CTests passed (93.55 seconds), as did `make test`, `make cpp-quine`
and `make cpp-zone1224`. All 23 ASan/UBSan CTests passed (563.42 seconds), with
leak detection disabled. The focused 24-case/five-limit suite and K=10 state
probe also pass with sanitized executables. The preceding packed-image suite
still passes its 24 cases, five limits and state probe after the probe was
generalized to read the partition words. Whitespace checks passed. Validation
logs are under `artifacts/minimal-closures/`.
