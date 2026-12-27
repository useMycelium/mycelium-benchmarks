"""Recalculate the four-language results and check the original three columns."""

import gzip, json, sys, tempfile
from language import P, collect, HEADER


def main(path):
    expected = json.loads(P("results/solanabench.json").read_text())
    with tempfile.TemporaryDirectory() as temp:
        folder = P(temp)
        with gzip.open(path, "rb") as rows:
            header = rows.readline()
            if header.decode().strip() != HEADER:
                raise ValueError("Unexpected header")
            for i in range(48):
                with (folder / f"{i}.csv").open("xb") as out:
                    out.write(header)
                    for _ in range(10014):
                        line = rows.readline(512)
                        if not line or not line.endswith(b"\n"):
                            raise ValueError("Invalid row")
                        out.write(line)
            if rows.read(1):
                raise ValueError("Extra CSV rows")
        report = collect(folder, 10000)
        for key in (
            "manifest",
            "csvSha256",
            "oldProjectionSha256",
            "summary",
            "operations",
            "historicalMatch",
        ):
            if report[key] != expected[key]:
                raise ValueError("Different " + key)
    print(
        "PASS · 480,672 rows · 1,920,000 valid simulations · 2,688 expected rejections · original Anza columns matched"
    )


if __name__ == "__main__":
    main(sys.argv[1])
