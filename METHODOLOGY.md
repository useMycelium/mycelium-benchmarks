# SolanaBench v0.1.0

## What we measured

We compiled 48 bounded integer workloads for each of Rootbit, Rattlec and Rust. Each standalone sBPF program checks a specific account layout and writes a u64 result. We held the Rootbit and Rattlec binaries fixed and measured two Rust profiles. The primary Rust profile uses Anza platform-tools v1.57, Cargo release mode, the sbpfv3-solana-solana target, fat LTO, one codegen unit and optimization level 3. The older profile uses an experimental LLVM emitter. Each manifest records compiler identities, byte sizes, source digests and binary digests.

LiteSVM 1.6.4 simulates a single program instruction per transaction with signature verification disabled. The runner warms each VM once, rotates execution order across inputs, checks the resulting account value against a JavaScript BigInt reference, then records compute units. See [run.mjs](benchmarks/solana/run.mjs) for the exact inputs, transaction construction and assertions. A CSV row records the expected result and three CU counts. The runner aborts on a disagreement. CSV verification alone cannot independently prove what the VM returned.

Each workload uses the same 10 hand-picked valid inputs followed by 9,990 deterministic inputs from seed 20261221. The first three arguments range from 1 through 10,000 and the fourth from 0 through 10,000. Eight invalid numeric inputs and six malformed account or instruction cases per workload must produce an explicit program error. The ten-input smoke run repeats a subset of the larger Anza run.

The main comparison pools 480,000 valid simulations per implementation. Each workload has equal weight. Percentiles use nearest rank. Rejection costs and program sizes have separate denominators. We compare mean CU before display rounding. The dashboard marks ties. These costs include the checks and account handling of each implementation. They do not measure wall-clock speed, network latency, fees, production transaction performance or general language efficiency. Passing these samples provides no formal proof of correctness.

## Reproduce the published measurements

Download all release assets for v0.1.0 into release/ at the root of this checkout. The verifier uses only the Python standard library. From the repository root run

```bash
gh release download v0.1.0 --dir release
python3 verify.py
```

To restore the original replay inputs, use the following command. It writes hash-checked sBPF files under benchmarks/solana/out and leaves existing matching files in place.

```bash
python3 verify.py --restore
```

For a fresh run on Modal, use a Python 3.12 virtual environment with modal==1.7.1 and an authenticated Modal account. The commands below launch billable CPU jobs. Each workload runs in a fresh Node process. Successful workload checkpoints persist locally. Repeat the same command after an interruption.

```bash
cd benchmarks/solana
python3 -m modal run modal_resume.py --mode anza --samples 10
python3 -m modal run modal_resume.py --mode anza --samples 10000
python3 -m modal run modal_resume.py --mode replay --samples 10000
```

Anza mode downloads and checks the platform-tools archive on first use and recompiles Rust from the generated source. Compare build and vector hashes before comparing CSV digests. The runner tracks time spent in fresh child processes, excluding recovered blocks and job overhead. That time does not support cross-profile latency claims. The recorded runner hash covers the one-operation variant of run.mjs produced by isolated() in modal_resume.py. The included source generator and compiler adapters document how the original fixtures were built. Use a separate checkout for changes to the frozen corpus.

## Credits

- [Rootbit](https://github.com/SrMessiSOL/rootbit/tree/8092811ec5bd1f22700fc9d43f4455c65f3aeee0) and [RattleSolana/rattlec](https://github.com/RattleSolana/rattlec/tree/109dccc01e11351735b1d96b33fba8f4c6960118)
- The separate dashboard tab credits [Rootbit’s 14-workload study](https://github.com/SrMessiSOL/rootbit/blob/8092811ec5bd1f22700fc9d43f4455c65f3aeee0/compare/range35.json). Crust and Lean-Rattle appear only in that external study. See [attribution](benchmarks/solana/Rootbit-LICENSE.txt).
