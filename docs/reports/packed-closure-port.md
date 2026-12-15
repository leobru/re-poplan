# Packed activations for a BESM-6 closure correction

The subsequent [experimental BESM image](packed-image.md) implements the ordinary
closure correction and passes K=0..10 in DISPAK. Collection and other limits are
explicitly guarded. The analysis-stage measurements below remain unchanged.

Investigation dated 2026-12-15. Addresses are octal; word counts and bit widths
are decimal. This is a tested representation model and a patch design, **not an
implemented BESM binary correction**. The reference and optimized images are
unchanged.

## Finding

Memory does not rule out correcting canonical Man-or-Boy K=10. A linked
environment/view design with full 48-bit values has a modeled peak of **8,191
words**, including conservative property snapshots and retaining every created
environment and closure until the end. Optional 16-bit value slots reduce this
to **6,658 words**. The raw original machine has **13,542 common free words**
immediately before its first A invocation for this input.

The allocator's size-specific free chains matter too: without GC, returned
three-word control blocks cannot fund nine-word environments. Charging those
retained control buckets raises the required arena budgets to **10,291 words**
with full values and **8,128 words** with compressed slots. Both still leave
room for a prototype, before the additional costs listed below.

The first prototype should retain full values, pack links and property bits,
and reconstruct binding owners from linked views. Value compression saves
another 1,533 peak words (2,163 in the retained-bucket arena budget), but adds
boxing and unboxing machinery. It is not
needed to establish a credible memory budget.

This is not a demonstrated 33-word fix. Runtime instance creation, binding
entry/return, roots and collector traversal all need changes. The assembled
instruction footprint remains unmeasured. The existing 33 reclaimed words can
provide hooks; a separately reserved patch area is a more practical first target.

## What must be ported

The [host experiment](../native-closure-experiment.md) creates fresh mutable
cells for each defining invocation and makes nested functions retain those
cells. A closure call installs the retained cells; return restores the previous
owners' **current values**. A copied value snapshot is insufficient.

In the reduced three-argument case, the third B call must re-enter the first
activation's K cell, whose value is still 1, and decrement it to 0. The required
sequence is `1, 0, 0`. The historical shared descriptor instead reads the inner
activation's zero and continues into negative values.

The host's maps and individual cell objects need not be copied literally to
BESM. Stable cell identity can be `(environment address, slot index)`. The
existing immutable binding table identifies each slot's dictionary value cell,
argument/result flags and declaration properties.

## Suggested representation

### Environment: nine words for canonical A

| Part | Full-value layout | Optional compressed layout |
|---|---:|---:|
| Header: prototype-reference address, lexical-parent address, slot count, flags | 1 | 1 |
| Seven values: K, X1..X5, B | 7 | 3 |
| Five property bits per binding | 1 | 1 |
| Total | **9** | **5** |

Three 15-bit fields plus three flags fit a 48-bit header. Keep one immutable,
collector-visible prototype-reference cell per compiled prototype; its contents
are the original full function value. Prototype/reference cells and global
backing cells are small additional fixed costs excluded from the model totals.

The full-value layout preserves every BESM number and object word directly.
For the alternative layout, a 16-bit slot contains either a signed 15-bit small
integer or a 15-bit handle to a full-value cell. Zero handle denotes UNDEF;
integer zero has a distinct encoding. Three slots fit a word. Larger integers,
reals and other values use the boxed path. Handles preserve function identity
and sharing; they cannot simply be truncated native object identifiers.

K reaches **-53** during the correct canonical run. A packing scheme justified
only by the initial range 0..10 would therefore be wrong. The signed small-integer
range -16,384..16,383 is sufficient for this run, with boxing required generally.

### Call/view: two control words plus packed property snapshots

The first word can hold the return link, previous dynamic-view pointer and
current lexical-environment pointer: three 15-bit fields plus flags. The second
holds the current full function descriptor. The caller's descriptor is available
through the previous view; it need not be copied again.

A word with nine five-bit slots preserves the old property classes for the seven
bindings changed by an A or B call. The conservative model charges this word
even when all saved classes are zero. Larger binding sets need more words.
Captured property mutation itself is not established by the trace replay.

Each view searches its own lexical environment chain first, then the previous
dynamic view for names absent from that chain. A plain helper with no captures
therefore sees the caller's installed bindings. A nested function's own formals
shadow captured cells. Capturing a function retains its lexical environment,
not its whole dynamic caller chain.

This reconstructs previous owners without saving a separate owner locator for
every overridden binding. The replay independently checks the linked search
against the host's explicit installed-cell identifiers.

### Closure identity: one metadata word with full-value slots

A unique allocated header can pack the prototype-reference address, defining
environment address and an optional attributes-record address, leaving three
flags. A full function value points to that header and a shared closure-entry
routine. A discriminator must distinguish this header from the original
five-word function metadata. No unused descriptor bit has yet been approved
for this purpose.

This retains unique identities even if the same declaration executes twice in
one activation. The compressed layout also needs a full-value cell for the
function handle. FNPROPS, UPDATER and other function-inspection operations need
explicit handling; optional mutable attributes cannot silently be shared among
instances. Man-or-Boy does not exercise those operations.

## Keeping existing generated variable accesses

Generated code currently reads and writes dictionary value cells directly.
Those accesses can remain unchanged:

1. Before changing a binding view, flush dictionary values into the backing
   cells selected by the current view.
2. Install the incoming environment's values in the corresponding dictionary
   cells, then install the callee's fresh formals and locals.
3. On return, flush outgoing dictionary values, restore the previous view,
   and reload its cells' current values. Restore the saved property bits.

The replay deliberately delays backing-cell updates until call/return boundaries.
It does not assume that BESM stores invoke the host's `bind` hook. The preferred
linked-view lookup also uses parent environment records, not copied host maps.

For Man-or-Boy each relevant environment covers the same seven words, so owner
lookup normally finds the cell immediately. A general implementation can walk
the affected binding lists and avoid repeatedly scanning the whole dictionary.
Lookup cost for other scope patterns still needs measurement.

## Fresh measurements

Guarded host execution for K=10 returns -67 and records 1,750 calls, 722 created
A environments/closures, maximum depth 1,024, and 512 simultaneous A invocations.
The replay checks 27,423 binding events, 19,471 reconstructed owners and 3,500
dictionary flush boundaries for that run.

| Modeled storage on the corrected K=10 call tree | Peak words |
|---|---:|
| Original retained binding/control layout, without a closure fix | 9,216 |
| Only pack original saved property bits; still no closure fix | 6,144 |
| Full values, separate saved-owner locators, retained closures | 12,283 |
| 16-bit slots, separate saved-owner locators, retained closures | 10,750 |
| Full values, reconstructed views, excluding property snapshots | 7,276 |
| Full values, reconstructed views, including property snapshots | **8,191** |
| 16-bit slots, reconstructed views, including property snapshots | **6,658** |

The 9,216/6,144 rows describe only retained call storage on the *corrected*
call tree. They do not assert that historical K=10 reaches that tree. The
host's existing historical-style accounting peak is 9,220 words; its four-word
increment is not a complete estimate of patched BESM scratch usage.

No environment/closure collection is credited. At the conservative full-value
peak, the components are 4,608 environment words, 2,048 control words, 1,023
property-snapshot words and 512 closure headers: **8,191** total. Later, all 722
allocated environments remain charged, but fewer active calls keep the combined
peak below this. This is a storage budget, not an allocator-placement proof.

For the original allocator's exact-size reuse policy, a further conservative
budget retains the high-water counts of each control-block size: **1,023 blocks
of three words and one block of two words**, or 3,071 words. All 722 nine-word
environments and 722 closure headers stay allocated. Thus the full-value arena
budget is `6498 + 722 + 3071 = 10291` words. The compressed counterpart is
`3610 + 1444 + 3 + 3071 = 8128`: five-word environments, boxed closure values
plus closure headers, three ordinary function boxes, and retained controls.
This includes unused control buckets without assuming collection or reuse of
three-word holes for another allocation size. Other fragmentation is unmodeled.

The original instruction-only checkpoint before A reports:

- Common free: 13,542 words; sized free chains: another 50 words.
- Allocated heap extents: 180 words, out of the initial 13,772-word arena.
- A has seven bindings; its metadata is at `65565`, code at `65525`.
- r17=`66004`, r6=`67772`; zero semantic dispatches.

The retained-bucket model leaves **3,251 common words** for additional costs.
These include prototype/global support cells, runtime patch code, allocator
fragmentation, argument/expression scratch and bookkeeping. Reserving the
previously identified 460-word candidate patch area would leave 2,791 words,
subject to the [loader/heap-boundary audit](original-bugs-patch-space.md).

## BESM patch boundaries and gates

1. **Entry/return prototype.** Replace retained binding saves at `03206..03234`
   and restoration at `03235..03260` with backing environments and linked views.
   Cover the metadata-free path `03261..03264` too. Put persistent records in
   managed storage, leaving r17 for machine scratch. Do not simply disable the
   programmed watchpoint at `67000`: r6, r17 and upper-core collector workspace
   have separate bounds. Measure both stack peaks before claiming K=10 fits.
2. **Runtime creation.** Change the nested-definition emission at `17160/17161`
   to instantiate a child at execution time. Use the existing IR/emitter at
   `04447`, `05007`, `05052`, `05124`; do not recognize finished instructions
   or turn every literal function load into closure creation.
3. **Closure dispatch and collection.** Extend `02750..02761` for the new
   instance representation. Extend root enumeration at `05554..05634` and
   traversal at `05722..06017`. Packed pointers are invisible to the original
   tagged-value scanner. Mark whole record extents and all pointer fields,
   retain prototype code and constants, and reclaim self-cycles through B.
4. **Prove the reduced correction in BESM.** Require `1,0,0`, result 1 and
   COUNT=3, plus sibling sharing, shadowing, dynamic helpers and escaped closures.
   Then run canonical K=0..10, forcing collection and checking actual peak
   heap/r6/r17 usage. Test function attributes and SETPOP separately.

Stages 1–3 describe a runtime extension with a small compiler hook. At the
analysis stage they had not been assembled or run as patched instructions;
the linked implementation above subsequently completed a bounded prototype.
The source evidence
and replay establish a practical representation, not a completed general patch.

## Reproduction and validation

```sh
make closure-packing-test
build/cpp/poplan --native --native-closures=experimental --native-binding-trace \
  < tests/inputs/man-or-boy.pop2 \
  > artifacts/packed-closures/man-or-boy.out \
  2> artifacts/packed-closures/man-or-boy.trace
python3 tools/closure-packing.py artifacts/packed-closures/man-or-boy.trace \
  --json artifacts/packed-closures/layout.json
```

The focused test uses the image-isolation guard and checks all eleven canonical
K values against the independent host reference, plus reduced, sibling, helper
and shadowing cases. **15 traces, 52,852 binding checks, 37,424 reconstructed
owners and 1,024 field-packing cases passed.** Scalar codec checks cover UNDEF
versus zero, both small-integer boundaries, boxed large integers and function
aliasing. Existing closure regression results are recorded in the validation log.

`make closure-packing-test` passed, followed by both existing
`poplan-native-closure-*` CTests (4.24 seconds). Python syntax, report links,
reported totals and whitespace checks passed. No runtime C++ changes were made;
this investigation does not replace the earlier complete sanitizer results.

Raw checkpoint harness source, outputs and JSON measurements are under
`artifacts/packed-closures/`; no runtime implementation or image was modified.
