# Original POPLAN defects and patch-space assessment

Inspected 2026-12-14. This concerns the historical BESM-6 interpreter, rather
than missing functionality or defects in its C++ ports. Addresses and word
values are octal; counts and byte sizes are decimal.

Subsequent implementation: the [289-word dynamic-extent closure patch](minimal-closure-patch.md)
now fits within the 460-word candidate area below. It passes K=0..10 under
DISPAK after moving one stack-partition boundary. The broader
[736-word packed-frame experiment](packed-image.md) also passes and keeps the
original partition. Both have explicit development limits; the original-image
findings and measurements below describe the earlier unpatched audit.

## Confirmed language defect

**Nested-function instances do not retain the appropriate defining activation.**
The reduced three-functional-argument Man-or-Boy test should decrement captured
K values `1, 0, 0` and return 1. Historical POPLAN instead decrements
`1, 0, -1, -2, ...`, eventually exhausting storage in the unbounded version.
The freshly rerun bounded fixture `tests/inputs/native-rebinding.pop2` prints
`1, 0, -1, -2, -3, -4`, invokes its explicit SETPOP guard, and reports COUNT=6.

The earlier instruction trace identifies the shared B descriptor
`6606562700065576`, entry `65576`, and K slot `65763`. The third call continues
with inner K=0 where it should reinstall outer K=1. Canonical five-argument
Man-or-Boy succeeds through K=3 and fails at K=4 with error 13000. Increasing
memory alone did not cure this erroneous recursion.

The native experiment fixes the scoped tests by creating distinct nested
instances with retained mutable cells. An equivalent BESM patch needs a
representation, environment installation/restoration, and garbage-collector
support. Its size has not been established. See
[the original traces](../original-structure.md#man-or-boy-failure) and
[the native correction experiment](../native-closure-experiment.md).

## Storage-management edge case

The recovered collector loses an unterminated free tail at the arena's upper
end: its sweep links a free run when a marked word terminates that run, and
stops before the bitmap word containing the exclusive limit. The compatibility
allocator reproduces this as unavailable storage. This is a documented
capacity-loss behavior, rather than evidence of corrupted live objects.
Its practical effect in normal sessions, and the value of patching it under
the default aligned limits, need a dedicated reproduction. See
[collector evidence](../native-allocation.md#runtime-and-collection-2026-10-02).

This is not an exhaustive original-interpreter bug list. In particular:

- ISLINK works in the fresh historical probe: `ISLINK([1]),ISLINK(NIL),`
  `ISLINK(CONSREF(1)),ISLIST([1])` prints `1, 0, 0, 1`. The original predicate
  is not shown to be defective by this probe. The broad historical-bug wording
  in the standalone status document should not be read as proof otherwise.
- The reported hybrid printer/callback disagreement belongs to the C++ port.
- Missing historical filesystem overlays, standalone coverage gaps, ordinary
  exhaustion, and documented permissive constructor arguments are not additional
  demonstrated original-interpreter bugs.

## Binary occupancy and candidate space

The 2148 extraction has SHA-256
`98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9`.
It is 15,360 words / 92,160 bytes at `00000–35777` and contains **1,831 zero
words**. Counting these as available patch space would be incorrect.

| Region | Words | Interpretation |
|---|---:|---|
| `33064–33777` | 460 | Contiguous zero-filled start of the heap, already within the normal startup load; potential patch area after explicitly reserving it from allocation and collection |
| `34000–35777` | 1,024 | Last extracted disk zone (`01217`); contains nonzero data, lies in the runtime heap range, and is beyond the default loader's final zone (`01216`) |
| `13577–14214` | 270 | Reserved storage with existing references; the 2248 version has three nonzero initial words here; no evidence that this is spare |
| `06143–06342` | 128 | Runtime table/root storage referenced by `01167`, the collector, and other routines |
| `20362–20455` | 60 | Input state/buffer area, including INPUT_AVAILABLE and INPUT_BUFFER |

No unconditionally unused resident code cave has been established. The **460
words (2,760 bytes, at most 920 instruction halves before alignment/data)** at
`33064–33777` are the clearest candidate for an initial patch reservation.
This is a proposal, not an already validated reservation.

Evidence for that proposal:

- `M[00017] = 0016760000033064`; `20660–20665` takes its low address as
  the initial common free-block head and calculates the extent from `M[17010]`.
- The initial heap is `33064–65777`: 13,772 words. The established two-word
  startup reservation leaves 13,770 words in the common free extent.
- Advancing the heap floor to `34000` would exclude 460 words, approximately
  3.34% of that free extent, and keep patch bytes within the presently loaded
  image. All consumers/copies of the boundary and collector behavior must be
  audited before applying such a patch.
- `76011–76017` derives the number of loaded zones from `M[00017]`. Extending
  patch code into `34000` and above therefore also requires checking the
  loader's rounded extent; the extracted file size alone does not prove that
  those bytes are loaded or preserved at runtime.

More patch space can be obtained by reserving additional heap storage and
arranging its loading, at the expense of language storage. The extracted tail
`33064–35777` spans 1,484 words in total, but only its first 460 words are zero
and currently loaded; the rest must not be treated as empty padding.

Small local corrections may fit in place or use a few reserved words. The
closure correction also needs per-activation/per-instance data; available
instruction space alone does not establish that canonical K=10 will fit.
The corrected native test has maximum call depth 1,024, so BESM storage costs
remain a separate design constraint.

## Verification and evidence

Fresh historical runs used `tools/run-dispak.sh --bootstrap poplan.b6`:
the bounded rebinding fixture, the predicate probe, and trivial `2+2=>`.
The predicate and trivial results also matched hybrid C++. Disk images and
interpreter sources were not modified.

One-off evidence is in `artifacts/bug-space-audit/`: historical outputs,
disassembly of the extracted loader, and a JSON census of zero-word runs.
The listing and C++ allocator differential fixtures establish storage ownership;
zero counts alone were used only as occupancy measurements. No patch or full
regression-suite validation is claimed by this investigation.
