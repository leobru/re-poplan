# Original POPLAN local optimizer and its switch

Verified 2026-12-15 against the original image, the manual, instruction-only
checkpoints and historical DISPAK. Addresses are octal; word counts are decimal.

## Source-level control

Appendix 3 of [the manual](../../pop-2-opt.md) explicitly documents:

```pop2
СЛУЖ(0,5,2);
FUNCTI F X Y; X+Y; END;
СЛУЖ(1,5,2);
FUNCTI G X Y; X+Y; END;
F(2,3)=>
G(2,3)=>
```

The first call disables local optimization; the second enables it, the default.
They affect subsequent compilation, including later runtime compilation. They
do not rewrite existing function bodies. In the raw checkpoint trace, each call
writes untagged 0 or 1 to `05202`, at `15453`. Both functions above return 5
in DISPAK and raw C++.

Thus the switch can bracket particular definitions. Executing it inside an
already compiled function changes later compiler activity, not that function's
existing instructions.

## What the pass does

Compiler finalization `05014` checks both `03504` and `05202`; if either is zero
it skips the call to `17624`. Otherwise `17624..20007` scans and rewrites the
linked intermediate operations before BESM instruction emission. It uses
operation descriptors and recognized-function information to track stack
effects and replace general POP-stack/evaluator paths with hardware-stack and
accumulator operations. It inserts argument/result transfers around suitable
regions and can emit direct calls to recognized functions. The complete rewrite
catalogue has not been established.

For the example above, the checkpoints establish:

| Compilation | Intermediate selectors after the pass | Body words, including return |
|---|---|---:|
| Disabled, F | `001, 001, 012` | 4 |
| Enabled, G | `014, 017, 017, 021, 015` | 6 |

The disabled body calls `03301` for each binding load, then `02767` through
the dictionary word for addition. The enabled body uses `20110` for argument
staging, direct `XTS` loads, a direct `VJM 06733` addition call, and `20124`
for result transfer. Both end through `03235`. Optimization increases body
size in this example while removing general runtime dispatch; it is not a
guarantee of smaller code.

The [address-preserving translation](../../src/machine.cpp) retains the
`p05014`, `p17624`, and continuation boundaries. The observations above were
collected with translated dispatch disabled, rather than inferred from output
equality alone.

## Relation to the closure correction

Disabling optimization alone does **not** repair Man-or-Boy. Fresh runs of the
unmodified image with `СЛУЖ(0,5,2)` before all definitions give:

| Input | Historical DISPAK | Raw C++ |
|---|---|---|
| Reduced rebinding fixture | K values `1,0,-1,-2,-3,-4`; guard invokes SETPOP; COUNT=6 | Same |
| Canonical K=4 | Error 13000 | Error 12010 |
| Canonical K=10 | Error 13000 | Error 12010 |

The reduced fixture should instead print K values `1,0,0`, result 1 and COUNT=3.
Its continuing decrement directly demonstrates the incorrect defining-activation
selection. The canonical error paths differ between the engines; no equality
claim is made for those diagnostics. Both fail to produce a correct result.

With the [289-word closure correction](minimal-closure-patch.md) installed,
the documented switch offers an alternative to globally disabling optimization
in the image: initialize `05202` to its original 1, disable optimization before
defining A, and enable it again before defining ONE/MINUS/ZERO and calling A.
That arrangement returns -67 at K=10 under both DISPAK and raw C++. The closure
patch and enlarged hardware-stack partition are still required. The published
builder continues to initialize the switch to zero for its default test setup.

## Evidence

Saved one-off evidence is outside build/, under `artifacts/optimizer-review/`:
`switch.pop2`, `checkpoints.txt`, the temporary `probe-source.txt`, original-image
outputs, and `switched-man-or-boy.pop2` with its raw/historical outputs.
`switch-only/comparisons.json` records the six unmodified-image runs above.
The historical control installs the exact original image in a private physical
volume, dumps it back for equality, and checks that the source volume hash is
unchanged. All historical launches use `tools/run-dispak.sh`.
