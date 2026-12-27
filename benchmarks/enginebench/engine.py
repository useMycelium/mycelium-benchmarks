"""EngineBench. Runs from this folder on macOS/Linux with Node 24 and Rust release binary."""

from prepare import prepare, sha, P
import json, subprocess, sys, os, struct, time, platform, hashlib, tempfile, argparse, statistics

BAD = [
    (0, 1, 1, 0),
    (1, 0, 1, 0),
    (1, 1, 0, 0),
    (10001, 1, 1, 0),
    (1, 10001, 1, 0),
    (1, 1, 10001, 0),
    (1, 1, 1, 10001),
    (2**64 - 1, 1, 1, 0),
]
REJECT = [
    [28, 30, 32, 29, 31, 33, 35, 29],
    [44, 46, 49, 45, 47, 51, 52, 45],
    [31, 35, 38, 31, 35, 38, 27, 31],
    [27, 29, 31, 28, 30, 32, 33, 28],
]


def payload(count, offset):
    def row(i):
        if i == 0:
            return (334, 30, 1, 0)
        if i <= 8:
            return BAD[i - 1]
        x, y, z, v = struct.unpack(
            "<4I", hashlib.sha256(f"engine-v1/{i}".encode()).digest()[:16]
        )
        return (1 + x % 10000, 1 + y % 10000, 1 + z % 10000, v % 10001)

    return b"".join(struct.pack("<4Q", *row(i)) for i in range(offset, offset + count))


def oracle(data, reg):
    # Check each row against a Python integer reference and pinned CU readings.
    h = hashlib.sha256()
    diff = reject = 0
    first = None
    for j, cu in enumerate((38, 62, 44, 35)):
        for i, words in enumerate(struct.iter_unpack("<4Q", data)):
            if words in BAD:
                k = BAD.index(words)
                code = [13, 2, 2, [6000, 6002, 6004, 6001, 6003, 6005, 6006, 6001][k]][
                    j
                ]
                h.update(struct.pack("<IQQ", code, 0, REJECT[j][k]) * 2)
                reject += 1
            else:
                amount = words[0] * words[1]
                left = amount // 10000
                right = (amount + 9999) // 10000 if reg and j == 3 else left
                if left != right:
                    diff += 1
                    if first is None:
                        first = ["crust", i, left, right]
                h.update(
                    struct.pack(
                        "<IQQIQQ", 0, left, cu, 0, right, cu + int(reg and j == 3)
                    )
                )
    return dict(
        pairs=len(data) // 8,
        digest=h.hexdigest(),
        over=0,
        rejected=reject,
        differences=diff,
        first=first,
    )


def run(mode, path, scenario, expected):
    cmd = (
        ["native/target/release/mycelium-replay", str(path), scenario]
        if mode == "rust"
        else ["node", "replay.mjs", str(path), scenario, mode]
    )
    with tempfile.TemporaryFile() as output:
        t = time.monotonic()
        proc = subprocess.Popen(cmd, stdout=output)
        _, status, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.monotonic() - t
        if proc.returncode:
            raise RuntimeError(f"{mode} exited {proc.returncode}")
        output.seek(0)
        r = json.load(output)
    ms = r.pop("ms")
    if r != expected:
        raise RuntimeError(f"Parity failure in {mode}: {r} expected {expected}")
    return dict(
        replay_s=ms / 1000,
        wall_s=elapsed,
        cpu_s=usage.ru_utime + usage.ru_stime,
        peak_rss_mib=usage.ru_maxrss / (1048576 if sys.platform == "darwin" else 1024),
    )


def suite(sizes, repeats, rate=None):
    if rate is not None and not 0 <= rate < float("inf"):
        raise ValueError("Rate must be finite and nonnegative")
    if len(set(sizes)) != len(sizes):
        raise ValueError("Duplicate size")
    prepare()
    folder = P(tempfile.mkdtemp(prefix="engine-", dir="runs"))
    modes = ["js", "template", "rust"]
    report = dict(
        system=platform.system(),
        arch=platform.machine(),
        node=subprocess.check_output(["node", "-v"], text=True).strip(),
        rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
        manifest=sha(P("reference.json").read_bytes()),
        node_litesvm=json.loads(P("node_modules/litesvm/package.json").read_text())[
            "version"
        ],
        rust_litesvm="0.18.4",
        rounds=[],
        summaries=[],
    )
    path = folder / "regression.bin"
    data = payload(128, 0)
    path.write_bytes(data)
    check = oracle(data, True)
    for name in modes + ["verify"]:
        run(name, path, "rounding", check)
    report["rounding"] = check
    print(
        "PASS · 512 paired regression probes · Crust 334 cents at 30 bps changed 1 → 2",
        flush=True,
    )
    for n in sizes:
        if n < 40 or n % 4 or n > 1000000:
            raise ValueError("Use 40..1000000 pairs in multiples of four")
        shards = []
        for start in range(0, n // 4, 10000):
            data = payload(min(n // 4 - start, 10000), start)
            p = folder / f"{n}-{start}.bin"
            p.write_bytes(data)
            shards.append((p, oracle(data, False)))
        report[str(n)] = [
            dict(input=sha(p.read_bytes()), expected=exp) for p, exp in shards
        ]
        for i in range(repeats):
            order = modes[i % 3 :] + modes[: i % 3]
            for mode in order:
                parts = []
                for index, (p, exp) in enumerate(shards):
                    parts.append(run(mode, p, "match", exp))
                    print(
                        mode,
                        n,
                        "batch",
                        index + 1,
                        "of",
                        len(shards),
                        "verified",
                        flush=True,
                    )
                a = {
                    k: (max if k == "peak_rss_mib" else sum)(z[k] for z in parts)
                    for k in parts[0]
                }
                a.update(
                    engine=mode, pairs=n, round=i + 1, pairs_per_s=n / a["replay_s"]
                )
                if rate is not None:
                    a["estimated_worker_usd"] = a["wall_s"] * rate
                report["rounds"].append(a)
                print(
                    n,
                    mode,
                    round(a["replay_s"], 3),
                    "s",
                    round(a["pairs_per_s"]),
                    "pairs/s",
                    flush=True,
                )
                (folder / "partial.json").write_text(json.dumps(report, indent=2))
        for mode in modes:
            rows = [
                r for r in report["rounds"] if r["engine"] == mode and r["pairs"] == n
            ]
            report["summaries"].append(
                dict(
                    pairs=n,
                    engine=mode,
                    median_s=statistics.median(r["replay_s"] for r in rows),
                    median_wall_s=statistics.median(r["wall_s"] for r in rows),
                    max_rss_mib=max(r["peak_rss_mib"] for r in rows),
                )
            )
    report["estimated_worker_usd_per_second"] = rate
    (folder / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Parity passed.", folder / "results.json")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sizes", type=int, nargs="+", default=[10000, 40000, 100000, 1000000]
    )
    parser.add_argument("--rounds", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--usd-per-second", type=float)
    args = parser.parse_args()
    suite(args.sizes, args.rounds, args.usd_per_second)
