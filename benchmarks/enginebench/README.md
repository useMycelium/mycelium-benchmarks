# SolanaBench four-language extension and EngineBench

Two separate questions guide this experiment. What do compiled Solana programs cost in compute units? How quickly can a host replay pairs of programs and check their outputs?

## SolanaBench

The [recorded results](results/solanabench.json) cover 192 builds, 48 bounded workloads and 10,000 valid inputs per workload and implementation. Each program also handles eight invalid numeric inputs and six malformed instruction or account cases. All 1,920,000 valid simulations matched the integer reference. All 2,688 rejection probes returned explicit custom errors. The domain probes additionally check each observed error code.

| Implementation | Mean CU | P50 | P95 | Max | Mean ELF bytes | Lowest mean CU |
|---|---:|---:|---:|---:|---:|---:|
| Crust | 35.6982 | 36 | 38 | 42 | 553.83 | 47 |
| Rootbit | 38.8269 | 39 | 42 | 49 | 551.50 | 1 |
| Rust / Anza | 44.2760 | 44 | 49 | 51 | 596.17 | 0 |
| Rattlec | 63.5442 | 61 | 84 | 86 | 2,602.00 | 0 |

Crust used 8.06% fewer CU on average than Rootbit. Rootbit took residual at 37 CU against 38 and had the smallest average binary. The table covers successful calls with equal workload weights. The [JSON](results/solanabench.json) reports rejection costs separately. No mainnet latency, fees, general language ranking or formal equivalence follows from these measurements.

We kept the exact Rootbit 8092811, Rattlec 109dccc and Anza v1.57 artifacts from [the v0.1.0 release](https://github.com/useMycelium/mycelium-benchmarks/releases/tag/v0.1.0). [Crust f9087a7](https://github.com/Solizardking/Crust/tree/f9087a724fdcc89e3e0cd7ee014b336be28b769a) compiles the new standalone programs. These are frozen builds. No claim is made about newer compilers. See [the manifest](reference.json), [Crust sources](crust) and [original sources](../solana/out).

The runner generates the original seed 20261221 inputs, uses one signer and one 8-byte writable state account, four little-endian u64 arguments and a fixed fee payer. It sends the same compiled message to four independent LiteSVM 1.6.4 instances with signature verification off. It checks the result value, owner, lamports, length and executable flag against expectations. It counts CU in a fixed order and measures no language latency. The CSV with the Crust column removed and the original header restored must hash to the published raw Anza CSV. Input and original CU parity are checked across 480,672 rows. Two processes were killed during the initial parallel run. We retained complete workload blocks and reran the interrupted workloads from their first input. The packaged runner now uses a fresh process per workload.

## Run from this folder

Use Python 3.10+, Node 24 and npm. The first run verifies the 62 KB release archive at runs/anza.zip or downloads it from GitHub. Full replays save JSON and compressed observations in a fresh runs directory.

```bash
npm ci --ignore-scripts --no-audit --no-fund
python3 language.py --samples 10
python3 language.py --samples 10000
```

Use `python3 verify.py /path/to/observations.csv.gz` to recalculate the saved 10K results, including all original CU columns. To rebuild all Crust programs from trusted source, run `python3 -I crust_build.py --verify crust/*.crust`. The optional helper downloads a pinned compiler archive and verifies the compiler archive hash before loading it. No solver runs. The bundled fixtures permit offline replay after installing dependencies and obtaining the reference archive.

## EngineBench

The [speed report](results/enginebench.json) measures matched fee replays across all four implementations. Each pair runs a baseline and candidate from the same initial state, including when both builds are identical. A separate 512-pair probe changes only Crust to ceiling rounding. All engines must detect the 334-cent example at 30 basis points, from 1 to 2 cents. The first eight invalid cases per implementation must retain their custom error codes. The code independently checks return data and account metadata and compares a digest of every outcome code, result and CU against Python integer calculations and pinned CU readings. Any disagreement fails the run. This covers one fixed ABI, not the entire Core policy runner.

* JS uses the Solana Kit transaction-building path from Core in a dedicated benchmark harness.
* Template JS reuses the fixed message format, replacing 32 payload bytes. The probe checks every constructed probe transaction against the full builder.
* Native Rust uses the direct LiteSVM API, pinned to 0.18.4. The Node wrapper 1.6.4 and Rust crate are published from upstream revision a5b96c6. Build flags and transitive dependencies can differ.

The local reference uses Linux x86-64, Node 24.24.0 and rustc 1.101.0. One round per size on shared hardware is preliminary. Other tasks could contend for CPU. Replay seconds include VM construction, building transactions, both simulations, result extraction and digest updates. Wall seconds include process startup. CPU is user plus system time. Peak RSS is the maximum for a single child. The harness uses sequential batches of up to 40,000 pairs. Inputs, the Python oracle, dependency installation, GitHub and cloud queue time are outside these timings. Use repeated rounds on a dedicated host before making rollout decisions.

```bash
cargo build --manifest-path native/Cargo.toml --release --locked
python3 engine.py --sizes 10000 40000 100000 --rounds 3
python3 engine.py --sizes 1000000 --rounds 1
```

## Optional Modal run

These commands consume credits on your selected Modal account. Activate a Python environment with modal==1.7.1 and run from this directory. The worker receives benchmark sources and fixtures. No signing key, RPC, wallet or GitHub App secret is needed. The image build installs dependencies and downloads the verified public Anza archive. The runtime blocks outbound networking. The local entry point saves the returned JSON in runs. The remote language job returns the summary and workload data, not the large CSV.

```bash
python3 -m modal run modal_bench.py --kind engine --size 10000 --rounds 1
python3 -m modal run modal_bench.py --kind engine --size 100000 --rounds 3
python3 -m modal run modal_bench.py --kind engine --size 1000000 --rounds 1
python3 -m modal run modal_bench.py --kind language --size 10000
```

Pass an optional blended worker rate in USD per second with --usd-per-second for an estimate of the timed child processes. No provider price is assumed. Build, setup and idle time are excluded. Use the provider billing report for actual charges.

## Explore locally

Open [Mycelium-Benchmarks.html](Mycelium-Benchmarks.html) after downloading it or cloning the repository. The dashboard works offline. Use `python3 dashboard.py` to render it again from the two stored JSON reports. New runs are written under runs and leave published data alone.

### Recorded replay seconds

| Paired cases | JS full build | JS template | Native Rust |
|---:|---:|---:|---:|
| 10,000 | 3.67 | 2.00 | 0.26 |
| 40,000 | 13.37 | 7.07 | 0.89 |
| 100,000 | 31.87 | 18.60 | 2.49 |
| 1,000,000 | 326.74 | 182.23 | 24.15 |

### Modal CPU results

Each host engine ran the same fee workloads across Crust, Rootbit, Rust and Rattlec. Each pair simulates a baseline and a candidate from the same starting state. The timed workloads compare identical builds. The [100K report](results/modal-100k.json) uses median time and maximum process RSS across three rounds. The [1M report](results/modal-1m.json) uses one round with 25 batches per engine.

| Pairs | Host | Replay seconds | Wall seconds | Peak MiB | Pairs/s |
|---:|---|---:|---:|---:|---:|
| 100,000 | JavaScript | 58.707 | 63.906 | 917.0 | 1,703 |
| 100,000 | JS template | 34.967 | 40.606 | 913.4 | 2,860 |
| 100,000 | Native Rust | 4.001 | 4.038 | 74.6 | 24,992 |
| 1,000,000 | JavaScript | 536.205 | 586.718 | 918.8 | 1,865 |
| 1,000,000 | JS template | 311.896 | 364.597 | 916.4 | 3,206 |
| 1,000,000 | Native Rust | 35.860 | 36.130 | 74.6 | 27,886 |

Native Rust replayed the million pairs 14.95× as fast as full JavaScript and 8.70× as fast as templated JavaScript. Peak process RSS was 91.9% lower than full JS. A separate 512-pair regression test detected the Crust rounding change from 1 to 2 cents at 334 cents and 30 basis points.

These sampled LiteSVM runs used 2 CPU cores and 4 GiB of requested worker memory with signature checks off. Replay excludes process startup. Wall time sums the elapsed time for the individual engine processes. Both exclude container setup, GitHub delivery, and report publication. This experiment covers the fee program layout only. The runner checks expected digests and exits on mismatch. The reports contain reference digests and measured timings, with no independent per-input execution trace.

To repeat both runs using Modal credits, run these commands from this directory.

```bash
python3 -m modal run modal_bench.py --kind engine --size 100000 --rounds 3
python3 -m modal run modal_bench.py --kind engine --size 1000000 --rounds 1
```
