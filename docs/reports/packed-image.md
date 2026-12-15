# Experimental BESM-6 closure image

Implemented 2026-12-15. Addresses are octal; counts are decimal.

The separate image **executes the closure correction as BESM instructions**.
Canonical Man-or-Boy K=0..10 and the reduced rebinding case pass under both
DISPAK and instruction-only C++. No C++ closure hook or translated-routine
dispatch implements this experiment. The original `build/poplan.bin`, original
disk and default backends are unchanged.

This is a bounded prototype. Collection, active SETPOP recovery and attributes
of new closure instances stop with explicit experimental diagnostics. It is
not a complete historical-language replacement.

## Build and run

```sh
make packed-image
make packed-image-test
POPLAN_INTERPRET_ONLY=1 build/cpp/poplan --image build/poplan-packed.bin \
  < tests/inputs/man-or-boy.pop2
```

The builder produces `build/poplan-packed.bin`, `.map.json` and `.symbols`.
These are a grouped Make target. The map records the source/output hashes,
heap boundary and every runtime label. Use instruction-only mode with this
image: the unchanged hybrid semantic routines describe the original code.

The test creates a private physical volume at
`artifacts/packed-experiment/historical-home/.besm6/2148`, installs the patched
payload, dumps it back for comparison, and invokes DISPAK exclusively through
`tools/run-dispak.sh`. The installed source volume's hash is checked unchanged.
After running the test:

```sh
POPLAN_DISPAK_HOME="$PWD/artifacts/packed-experiment/historical-home" \
  BESM6_PATH="$PWD/artifacts/packed-experiment/historical-home/.besm6:${BESM6_PATH:-$HOME/.besm6:/usr/local/share/besm6}" \
  tools/run-dispak.sh --bootstrap poplan.b6 < tests/inputs/man-or-boy.pop2
```

Outputs, state measurements and validation logs are outside build/, under
`artifacts/packed-experiment/`.

## Size and measured storage

The assembled patch occupies **736 words**: 619 words of code/alignment/message
text and 117 words of constants, registry and scratch storage. It starts at
`33064`. Moving the heap floor to `35000` reserves **972 words** including spare
space. The flat image remains 92,160 bytes. DISPAK tests verify that the bootstrap
loads the added code, including the part beyond the old loaded boundary.

Seven entry words are replaced by jumps: `03206`, `03235`, `03301`, `05523`,
`10666`, `13370`, `17160`. Two data words change: the initial heap boundary at
`00017` and the optimizer switch at `05202`.

Image SHA-256:
`84fd930a292e7100e20344b030be0d12889a1ec1eb6c25956dbdb644cf0355c0`.

The actual K=10 probe reports:

| Measurement | Result |
|---|---:|
| Result | -67 |
| Raw C++ execution steps, including input handling | 16,577,404 |
| Semantic dispatches | **0** |
| Created A environments / B instances | 722 / 722 |
| Allocated environment words | 6,498 |
| Packed call-depth peak, including the top-level compiled unit | 1,025 |
| Common-heap used peak, including allocated and bucket-retained storage | **10,486 words** |
| Common free space remaining at that peak | **2,314 words** |
| Highest r17 | `66133` |
| Lowest r6 | `67770` |
| Programmed stack watchpoint | `67000` |

The heap after reservation is 12,800 words. The common-used count deliberately
includes storage retained in exact-size buckets; it is not just live objects.
The interpreter-step measurement is not a historical DISPAK instruction count
and does not replace the earlier 15,543 native-operation measurement.

These measurements establish that the corrected K=10 run fits without relaxing
the historical watchpoint. The state probe also verifies that the runtime code
is not overwritten and that the packed view/depth return to zero.

## Runtime layout and binding protocol

For a function with n own bindings, a nonempty environment uses n+2 words:

| Offset | Contents |
|---|---|
| 0 | Original metadata address, captured-parent address and n, packed into three 15-bit fields |
| 1..n | Full 48-bit values, in original binding-table order |
| n+1 | Nine five-bit property slots in one word |

A uses seven slots and nine words. A call with no own bindings reuses its
captured environment instead of allocating an empty environment.

Each call/view occupies three words:

| Offset | Contents |
|---|---|
| 0 | Return link, previous view and visible environment: three 15-bit fields |
| 1 | Previous full function descriptor |
| 2 | Saved property bits for the registry's bindings |

Saving the previous descriptor explicitly preserves resident-function
interposition. For example, APPLIST can call a new closure and resume its own
original activation afterwards. The call block returns to the size-three free
chain through the original `03506` release routine.

Owner lookup walks the visible environment's lexical parents, then previous
dynamic views. The registry holds a global backing cell for each registered
word. Before a view changes, dictionary values and property bits are flushed
into their current owners. Entry initializes fresh formals/locals; return
reloads the previous owners' latest values and restores saved property bits.
Generated loads/stores continue to access ordinary dictionary cells. Result
bindings are exported using their original binding-table flags.

A fresh closure has a unique one-word header containing its prototype literal
cell address and defining environment address. Its full function value retains
the original code entry, points its metadata field to this header and sets
previously unused bit 23 (zero-based). Dispatch resolves the prototype before
reading ordinary five-word metadata. Different executions of one declaration
therefore have different identities, including executions in the same parent.

The patch has its own non-reentrant scratch cells. Its allocation/stack helpers
do not call POP user code; failed allocation reaches the explicit GC stop.
The reference allocator and BESM arithmetic remain in use.

## Compiler change

`17160` first emits the original captured prototype load, then appends an IR
selector `021` with the constructor address as its operand. Existing finalization
emits a direct BESM call to MAKE_CLOSURE, adding one code word per declaration.
The constructor changes the top POP value to a new instance when its defining
activation has an environment. Global declarations retain their original values.
The original literal interning records are not modified.

The historical optimizer interprets selector `021` as a known-call annotation;
its rewrite loses this constructor's intended calling convention. Consequently
`05202` is zero in the experimental image, disabling that optimizer pass. A
complete integration must give the constructor an optimizer-supported annotation
or a distinct operation. The ordinary reader/compiler still emits all user code.

## Explicit limitations

- At most nine own slots per function and nine distinct registered binding names
  per session. The fixed registry and one-word property arrays enforce this.
- GC entry prints `PACKED EXPERIMENT GC UNSUPPORTED` and terminates. Environments
  and closure headers are retained; pointer fields are not yet collector-visible.
  This includes cycles and prototype lifetime handling that a complete collector
  must support.
- SETPOP while a packed call is active reports its limitation and terminates.
  Startup/reset without a packed view retains the original path.
- FNPROPS/UPDATER access through the common accessor to a new instance reports
  unsupported attributes. Broader function-object inspection remains unaudited.
- Resident functions keep their original call frames; heap-generated ordinary
  functions use the new frames. Callback paths through APPLY and APPLIST pass,
  but general resident-local overlap and runtime compilation remain unaudited.
- The old optimizer pass is disabled. This is not a performance optimization.

Unsupported diagnostics terminate via the normal BESM termination extracode,
so the emulator may return process status zero. The test explicitly recognizes
the diagnostic and rejects it for every successful case.

## Validation

The focused suite passes **24 complete cases** under both raw C++ and DISPAK:
canonical K=0..10, trivial arithmetic, reduced rebinding, normal restoration,
siblings, escaping instances, a dynamic helper, shadowing, three levels of
capture, full numeric/NIL values, pair alias mutation, repeated declarations in
one environment, APPLY and APPLIST callbacks. Five additional cases verify
explicit limits for SETPOP, attributes, excessive locals, registry growth and
allocation/GC.

The raw-state probe runs K=10 separately, compares the assembled code region
with its initial contents, checks zero semantic dispatch and balanced packed
state, and measures common-heap use and both stack boundaries.

All 23 baseline CTests passed (94.38 seconds), as did `make test`,
`make cpp-quine`, `make cpp-zone1224` and whitespace checks. All 23 baseline
ASan/UBSan CTests passed (554.71 seconds) with `ASAN_OPTIONS=detect_leaks=0`.
The separate patched-image ASan/UBSan run also passed all 24 programs, five
unsupported-path diagnostics and the raw state probe. No sanitizer error was
reported. Input/output hashes, installed-image equality and source-volume
preservation were checked.

The earlier [packing model](packed-closure-port.md) remains a design/measurement
record. This image uses full values and a fixed small registry; it does not
implement the optional 16-bit value slots or the proposed complete collector.
