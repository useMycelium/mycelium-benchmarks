"""Optional billable CPU runner. Use python3 -m modal run modal_bench.py."""

import json
import os
from pathlib import Path
import tempfile
import modal

app = modal.App("mycelium-enginebench-v015")
root = Path(__file__).resolve().parent
image = modal.Image.from_registry("node:24.24.0-bookworm", add_python="3.12")
image = image.run_commands(
    "curl -fsSL https://static.rust-lang.org/rustup/archive/1.29.4/x86_64-unknown-linux-gnu/rustup-init -o /tmp/rustup-init && echo 'dd881cd289f588cae10e098b675fe77e2dc66cba7246a2ef2381f33a0f363c13  /tmp/rustup-init' | sha256sum -c - && chmod +x /tmp/rustup-init && /tmp/rustup-init -y --profile minimal --default-toolchain 1.101.0 --no-modify-path",
    "mkdir -p /bench/native/src /bench/runs",
)
image = image.env(
    {
        "PATH": "/root/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    }
)
for path in (
    "package.json",
    "package-lock.json",
    "native/Cargo.lock",
    "native/Cargo.toml",
    "native/src/main.rs",
):
    image = image.add_local_file(root / path, "/bench/" + path, copy=True)
image = image.run_commands(
    "cd /bench && npm ci --ignore-scripts --no-audit --no-fund && cargo build --locked --release --manifest-path native/Cargo.toml -j 2"
)
for path in (
    "engine.py",
    "language.py",
    "prepare.py",
    "solana.mjs",
    "replay.mjs",
    "reference.json",
    "modal_bench.py",
):
    image = image.add_local_file(
        root / path,
        "/root/modal_bench.py" if path == "modal_bench.py" else "/bench/" + path,
        copy=True,
    )
image = image.add_local_dir(
    root / "crust",
    "/bench/crust",
    copy=True,
    ignore=lambda p: p.suffix not in (".crust", ".b64"),
)
image = image.run_commands("cd /bench && python3 prepare.py")


@app.function(
    image=image,
    include_source=False,
    timeout=3600,
    cpu=2,
    memory=4096,
    block_network=True,
    restrict_modal_access=True,
    allow_pickle=False,
    max_containers=1,
)
def job(kind: str, size: int, rounds: int, rate: float) -> str:
    import sys

    os.chdir("/bench")
    sys.path.insert(0, "/bench")
    if kind == "language":
        from language import replay

        return json.dumps(replay(size))
    from engine import suite

    return json.dumps(suite([size], rounds, rate if rate > 0 else None))


@app.local_entrypoint()
def main(
    kind: str = "engine",
    size: int = 10000,
    rounds: int = 1,
    usd_per_second: float = 0.0,
):
    if kind not in ("engine", "language"):
        raise ValueError("Select engine or language")
    if kind == "engine" and size not in (10000, 40000, 100000, 1000000):
        raise ValueError("Choose 10K, 40K, 100K or 1M pairs")
    if kind == "language" and not 10 <= size <= 10000:
        raise ValueError("Choose 10..10000 samples per workload")
    if (
        not 1 <= rounds <= 3
        or (size == 1000000 and rounds != 1)
        or (kind == "language" and rounds != 1)
    ):
        raise ValueError("Use 1–3 rounds, or 1 for the language suite or 1M pairs")
    if usd_per_second < 0:
        raise ValueError("Use an optional nonnegative worker rate")
    (root / "runs").mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="modal-", dir=root / "runs")) / "results.json"
    result = json.loads(job.remote(kind, size, rounds, usd_per_second))
    dest.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result.get("summaries", result.get("summary")), indent=2))
    print(dest)
