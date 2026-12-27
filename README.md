# Mycelium Benchmarks

## Four-language SolanaBench and EngineBench

[See the replay results, raw workload statistics and reproduction commands](benchmarks/enginebench/README.md).

Crust, Rootbit, Rust and Rattlec ran on the same 48 workloads. Among these builds, Crust used the fewest mean CU on 47 workloads. Rootbit won the remaining workload and had the smallest mean ELF size. A separate replay benchmark compares host-side JavaScript, transaction templates and native Rust.

## SolanaBench · v0.1.0

How many Solana compute units does each implementation consume on the same inputs?

**48 workloads · 144 programs · 10,000 valid inputs per workload**

LiteSVM checked 1,440,000 successful simulations against the reference calculations and 2,016 expected rejections in the primary run. Each program handles a single bounded calculation. Lower CU means less metered compute.

| Implementation | Mean CU | Median | P95 | Max | Mean rejection CU | Mean program bytes |
|---|---:|---:|---:|---:|---:|---:|
| Rootbit | 38.8269 | 39 | 42 | 49 | 21.69 | 551.5 |
| Rust (Anza v1.57) | 44.2760 | 44 | 49 | 51 | 22.89 | 596.2 |
| Rattlec | 63.5442 | 61 | 84 | 86 | 32.41 | 2,602.0 |

Anza Rust used **4.43% fewer mean CU** than the experimental LLVM Rust build (46.3280 CU). Both 10K runs have identical inputs, expected answers and per-case Rootbit and Rattlec CU values.

[Download the offline dashboard](https://github.com/useMycelium/mycelium-benchmarks/releases/download/v0.1.0/Mycelium-SolanaBench.html) · [Raw data and programs](https://github.com/useMycelium/mycelium-benchmarks/releases/tag/v0.1.0) · [Method and reproduction](METHODOLOGY.md)

These results describe the tested artifacts in LiteSVM with signature verification disabled. They do not establish which language is fastest on mainnet.

## Reports

- [Anza 10K](results/v0.1.0/anza-10000/results.json) is the primary report.
- [LLVM replay 10K](results/v0.1.0/llvm-10000/results.json) records the experimental baseline. It includes 16 recovered workloads verified against the original reference.
- [Anza smoke test](results/v0.1.0/anza-10/results.json) covers the first ten cases and rejection tests.

## Mean CU by workload

| Group | Workload | Rootbit | Rust (Anza) | Rattlec | Lowest mean CU |
|---|---|---:|---:|---:|---|
| Arithmetic | sum | 37 | 41 | 57 | Rootbit |
| Arithmetic | multiply | 37 | 41 | 60 | Rootbit |
| Arithmetic | divide | 37 | 43 | 58 | Rootbit |
| Arithmetic | remainder | 37 | 43 | 58 | Rootbit |
| Arithmetic | distance | 38 | 42.9996 | 59.5002 | Rootbit |
| Arithmetic | ceil_div | 39 | 45 | 63 | Rootbit |
| Bits | and_mask | 37 | 41 | 59 | Rootbit |
| Bits | or_mask | 37 | 41 | 59 | Rootbit |
| Bits | toggle | 37 | 41 | 59 | Rootbit |
| Bits | select_bits | 41 | 44 | 67 | Rootbit |
| Bits | update_mask | 39 | 44 | 60 | Rootbit |
| Bits | low12 | 37 | 40 | 59 | Rootbit |
| Ordering | minimum | 37 | 41.5006 | 58 | Rootbit |
| Ordering | maximum | 37 | 41.4998 | 58 | Rootbit |
| Ordering | cap_sum | 39.1749 | 43.8251 | 60.5247 | Rootbit |
| Ordering | floor_sub | 38 | 45.9914 | 57.9816 | Rootbit |
| Ordering | above_limit | 40 | 44.1751 | 60.8249 | Rootbit |
| Ordering | equal | 38 | 42.9996 | 56.0004 | Rootbit |
| Trading | amm_out | 39 | 48 | 68 | Rootbit |
| Trading | fee_floor | 38 | 44 | 62 | Rootbit |
| Trading | fee_ceil | 39 | 45 | 64 | Rootbit |
| Trading | after_fee | 45 | 45 | 66 | Rootbit / Rust |
| Trading | impact_bps | 39 | 47 | 68 | Rootbit |
| Trading | gross_up | 40 | 49 | 69 | Rootbit |
| Allocation | share_floor | 38 | 47 | 65 | Rootbit |
| Allocation | share_ceil | 40 | 50 | 71 | Rootbit |
| Allocation | vesting | 38.0102 | 45.5357 | 62.051 | Rootbit |
| Allocation | residual | 37 | 43 | 66.5018 | Rootbit |
| Allocation | credit | 37 | 40 | 57 | Rootbit |
| Allocation | interest | 39 | 45 | 66.9988 | Rootbit |
| Statistics | mean3 | 39 | 45 | 61 | Rootbit |
| Statistics | weighted_mean | 42 | 51 | 83.9988 | Rootbit |
| Statistics | norm2 | 41 | 46 | 84 | Rootbit |
| Statistics | moving_average | 39 | 42 | 63.9988 | Rootbit |
| Statistics | midpoint | 38 | 42 | 58 | Rootbit |
| Statistics | squared_difference | 49 | 47 | 86 | Rust |
| Risk | utilization | 39 | 48 | 69 | Rootbit |
| Risk | healthy | 40 | 45.743 | 70.257 | Rootbit |
| Risk | shortfall | 40 | 48.6602 | 66.81 | Rootbit |
| Risk | haircut | 40 | 46 | 66 | Rootbit |
| Risk | coverage_bps | 38 | 45 | 63.9988 | Rootbit |
| Risk | escrow | 37.5043 | 41.4957 | 59.5043 | Rootbit |
| Runtime math | priority_fee | 39 | 45 | 64 | Rootbit |
| Runtime math | cu_headroom | 38 | 46.9996 | 57.9976 | Rootbit |
| Runtime math | fits_budget | 40 | 44.8249 | 60.1751 | Rootbit |
| Runtime math | epoch_index | 37 | 42 | 58 | Rootbit |
| Runtime math | slot_in_epoch | 37 | 42 | 58 | Rootbit |
| Runtime math | padded_bytes | 39 | 41 | 64 | Rootbit |
