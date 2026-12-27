"""Four-language LiteSVM replay. A fresh Node process bounds memory for each workload."""

import argparse, hashlib, gzip, subprocess, json, math, tempfile
from collections import Counter
from prepare import sha, prepare, P

KEYS = ["root", "rt", "rs", "crust"]
HEADER = "workload,case,x,y,z,v,expected,root,rt,rs,crust"
LEGACY = b"workload,case,x,y,z,v,expected,rootbit_cu,rattlec_cu,rust_cu\n"
HISTORIC = "e6eb61a98c331be5e9d11793421cb6916db4299a898993a1e8727f46cf7d8069"


def stats(hist):
    n = sum(hist.values())

    def rank(p):
        total = 0
        for value in sorted(hist):
            total += hist[value]
            if total >= math.ceil(n * p):
                return value

    return dict(
        n=n,
        mean=round(sum(k * v for k, v in hist.items()) / n, 6),
        p50=rank(0.5),
        p95=rank(0.95),
        max=max(hist),
    )


def collect(folder, n):
    old = hashlib.sha256(LEGACY)
    raw = hashlib.sha256()
    manifest = json.loads(P("reference.json").read_text())
    totals = {k: [Counter(), Counter(), Counter()] for k in KEYS}
    rows = []
    with gzip.GzipFile(
        filename=str(folder / "observations.csv.gz"), mode="xb", mtime=0
    ) as gz:

        def emit(line):
            raw.update(line)
            gz.write(line)

        emit((HEADER + "\n").encode())
        for i, entry in enumerate(manifest["ops"]):
            name = entry["name"]
            hist = {k: [Counter(), Counter()] for k in KEYS}
            with (folder / f"{i}.csv").open("rb") as f:
                if f.readline().decode().strip() != HEADER:
                    raise ValueError("Wrong header")
                for idx in range(n + 14):
                    line = f.readline()
                    fields = line.decode("ascii").strip().split(",")
                    case = (
                        str(idx)
                        if idx < n
                        else (
                            ["domain"] * 8
                            + [
                                "short",
                                "missing",
                                "readonly",
                                "unsigned",
                                "wrongOwner",
                                "length",
                            ]
                        )[idx - n]
                    )
                    if (
                        len(fields) != 11
                        or fields[:2] != [name, case]
                        or (fields[6] == "reject") != (idx >= n)
                    ):
                        raise ValueError(f"Unexpected row {name} {idx}")
                    old.update((",".join(fields[:-1]) + "\n").encode())
                    emit(line)
                    for k, cost in zip(KEYS, map(int, fields[7:])):
                        if cost <= 0:
                            raise ValueError("Invalid CU")
                        hist[k][int(idx >= n)][cost] += 1
                if f.read(1):
                    raise ValueError("Extra rows")
            row = {"name": name, "group": entry["group"], "metrics": {}}
            for k in KEYS:
                size = entry["builds"][k]["bytes"]
                row["metrics"][k] = dict(
                    accepted=stats(hist[k][0]), rejected=stats(hist[k][1]), bytes=size
                )
                for j in [0, 1]:
                    totals[k][j].update(hist[k][j])
                totals[k][2][size] += 1
            low = min(r["accepted"]["mean"] for r in row["metrics"].values())
            row["lowest"] = [
                k for k, r in row["metrics"].items() if r["accepted"]["mean"] == low
            ]
            rows.append(row)
    if n == 10000 and old.hexdigest() != HISTORIC:
        raise RuntimeError("Original three-language rows changed")
    summary = {
        k: dict(
            accepted=stats(a),
            rejected=stats(b),
            elfBytes=stats(c),
            wins=sum(x["lowest"] == [k] for x in rows),
        )
        for k, (a, b, c) in totals.items()
    }
    result = dict(
        count=n,
        seed=20261221,
        manifest=sha(P("reference.json").read_bytes()),
        csvSha256=raw.hexdigest(),
        oldProjectionSha256=old.hexdigest(),
        historicalMatch=(True if n == 10000 else None),
        node=subprocess.check_output(["node", "-v"], text=True).strip(),
        litesvm=json.loads(P("node_modules/litesvm/package.json").read_text())[
            "version"
        ],
        summary=summary,
        operations=rows,
    )
    (folder / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(folder / "results.json")
    return result


def replay(n):
    if n < 10 or n > 10000:
        raise ValueError("Use 10 to 10000 samples")
    prepare()
    folder = P(tempfile.mkdtemp(prefix="language-", dir="runs"))
    for i in range(48):
        subprocess.run(
            [
                "node",
                "solana.mjs",
                str(n),
                str(i),
                str(i + 1),
                str(folder / f"{i}.csv"),
            ],
            check=True,
        )
    return collect(folder, n)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=10)
    replay(parser.parse_args().samples)
