"""Verify the v0.1.0 Anza release and all four languages before local replay."""

import hashlib, json, base64, zipfile, urllib.request, pathlib

P = pathlib.Path
REV = "f9087a724fdcc89e3e0cd7ee014b336be28b769a"
ARCHIVE = "b1399ae50ed9f5cf15ca4c4122dd085bb95ca50640f6168cbd3e35b003445e31"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def verify(b, want):
    if sha(b) != want:
        raise ValueError("SHA-256 mismatch, expected " + want)
    return b


def prepare():
    d = P("runs")
    d.mkdir(exist_ok=True)
    a = d / "anza.zip"
    if not a.exists():
        link = "https://github.com/useMycelium/mycelium-benchmarks/releases/download/v0.1.0/anza-10000-sbpf.zip"
        a.write_bytes(verify(urllib.request.urlopen(link, timeout=60).read(), ARCHIVE))
    verify(a.read_bytes(), ARCHIVE)
    manifest = json.loads(
        verify(
            P("reference.json").read_bytes(),
            "940160efccea3dc36a32a444ebec71b7db6c008dadcc5317df79db8aef77d5fe",
        )
    )
    if len(manifest["ops"]) != 48:
        raise ValueError("Expected 48 workloads")
    with zipfile.ZipFile(a) as z:
        for row in manifest["ops"]:
            name = row["name"]
            target = d / name
            target.mkdir(exist_ok=True)
            for k, meta in row["builds"].items():
                if k == "crust":
                    verify(P("crust", name + ".crust").read_bytes(), meta["source"])
                    b = base64.b64decode(
                        P("crust", name + ".b64").read_text().strip(), validate=True
                    )
                else:
                    b = z.read(name + "/" + k + ".so")
                (target / (k + ".so")).write_bytes(verify(b, meta["sha256"]))
    print("Verified 192 programs including 48 Crust fixtures.", flush=True)


if __name__ == "__main__":
    prepare()
