# Size-optimized POPLAN image

Built and tested on 2026-12-14 from the original volume-2148 image, SHA-256
`98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9`.
All addresses below are octal; counts are decimal.

The separate experimental image reclaims **33 whole words (198 bytes)** while
preserving the established entry addresses and the fixed 92,160-byte flat-image
format. The default `build/poplan.bin` and source disk are unchanged. These are
holes available for patches, not additional heap capacity or a shorter disk file.

## Build and run

```sh
make size-optimized
make size-optimized-test
POPLAN_INTERPRET_ONLY=1 build/cpp/poplan --image build/poplan-size.bin < quine.pop2
```

The Make targets produce `build/poplan-size.bin`, `build/poplan-size.map.json`
and `build/poplan-size.checks`. The map records every changed word, shared exit,
fusion, packed tail and reclaimed address, with input/output hashes. Removing
any of these three outputs causes Make to regenerate the group. The builder
refuses another source-image hash, inconsistent listing fields, or an output
path that would overwrite its input.

The test target also creates a private physical volume under
`artifacts/size-optimized/optimized-historical-home/.besm6/2148`, copies the
bootstrap and other zones from the source disk, and installs the optimized
image into zones `01201..01217`. It checks the installed bytes by dumping them
back and verifies the source-disk hash before and after the experiments.
Historical execution always uses `tools/run-dispak.sh`. To run another program
on that private disk after the tests:

```sh
POPLAN_DISPAK_HOME="$PWD/artifacts/size-optimized/optimized-historical-home" \
  tools/run-dispak.sh --bootstrap poplan.b6 < quine.pop2
```

Saved outputs and comparison records are under `artifacts/size-optimized/`;
this status report is outside the build directory.

## Transformations

| Transformation | Sites | Whole words reclaimed |
|---|---:|---:|
| Shared identical, call-free exit sequences | 27 | 30 |
| Stack fusions followed by local tail packing | 3 packed tails | 3 |

There are 45 applied stack fusions, including the three packed tails. The
others retain NOP padding and therefore do not reclaim whole words. Packing is
limited to tails with an unconditional exit; calls and their return words do
not move. Sharing adds a jump to an existing, identical exit. This is a size
tradeoff and does not establish a speed improvement.

The shared copies retain the original instructions' effects. In particular,
`21261` and `04341` share the three-instruction return at `01030`:
`сч (М17); уи М15; пб (М15)`. They still load the saved link into ACC and M15
and select logical ALU mode. The builder does not substitute
`мод (М17); пб`, which preserves the incoming ACC, M15 and ALU mode.

Packed tails begin at `11741`, `14542` and `14702`. Their one-word savings
combine with previously shared exits at the latter two locations.

Reclaimed words:

```text
04342 05173 05741 07745 10024 11342 11355 11356 11477
11626 11745 14363 14436 14544 14545 14703 14704 16333
17545 17613 20516 21013 21174 21262 21513 21622 25365
25501 25657 25717 26134 26135 26136
```

The largest contiguous hole is three words at `26134..26136`. The builder
protects symbol and listing entries, explicit branch targets and continuation
seeds, call return words, and words annotated as instruction data. It excludes
the rewritten/generated suffix starting at `32535`, the heap, and the packed
text corrected in the preceding [instruction review](peephole-review.md).
The tests cover observed execution; they cannot exclude every unobserved
computed entry into an unlabelled word.

Optimized-image SHA-256:
`ededadd8be3d977219ffe9d7d20a4d4a0fc9b4dd4a109db63f0b4595411bdb28`.

## Verification

- **17,920 machine-state comparisons** across 70 changed blocks, all 64 ALU
  modes and four seeded states per mode. Original and optimized instructions
  must reach the same continuation with matching ACC, RMR, ALU mode, all index
  registers and memory effects. Only the intentional, unchanged code-image
  differences are exempt. Semantic C++ dispatch is disabled.
- **75 complete inputs, 150 C++ image comparisons:** original versus optimized
  and original versus a second optimized image with STOP traps in all reclaimed
  words. Includes quine, all three recovered source zones, language and standard
  functions, nested bindings, diagnostic recovery, recursion probes, fixed-seed
  tic-tac-toe, EOF probes, POPLIB loading and POPMESS transfers. POPMESS disk
  contents also agree byte for byte. The unbounded two-argument Man-or-Boy
  fixture is excluded.
- **16 direct DISPAK comparisons** between original and optimized disks, all
  matching, including historical recursion exhaustion, Man-or-Boy K=3, K=4 and
  K=10, game play and library loading.
- Baseline **23/23 CTests**, `make test`, `make cpp-quine` and
  `make cpp-zone1224` passed. These validate the unchanged reference backend in
  addition to the separate optimized-image checks.

The complete 23-test CTest suite also passed under ASan/UBSan (568.91 seconds)
with `ASAN_OPTIONS=detect_leaks=0`. Disabling leak detection avoids the documented
ptrace conflict; address and undefined-behavior checks remain enabled. The
separate 17,920 optimized-block state comparisons also passed under ASan/UBSan.

## Existing C++ / historical disagreements

The direct optimized/original DISPAK comparisons agree even where the original
C++ runner already differs from DISPAK. Of the 16 cross-runner comparisons,
10 match exactly and six expose these existing differences:

| Input | Both C++ images | Both historical disks |
|---|---|---|
| Triangular, no locals, depth 125 | `7875` | Error 13000 |
| Triangular, one local, depth 83 | `3486` | Error 13000 |
| Triangular, five dummy formals, depth 35 | `630` | Error 13000 |
| Triangular, nested numeric dummies, depth 27 | `378` | Error 13000 |
| Man-or-Boy K=4 | Error 12010 | Error 13000 |
| Man-or-Boy K=10 | Error 12010 | Error 13000 |

The test records these separately in `comparisons.json`; it does not count them
as historical agreement. The optimized image preserves the original historical
outcomes. This experiment does not repair closure rebinding or change the
allocator, heap boundaries, dynamic binding rules or the standalone interpreter.
