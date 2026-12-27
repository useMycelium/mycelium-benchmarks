// Same fixed fee layout as SolanaBench. This is a microbenchmark, not Core's generic CLI.
import { LiteSVM, FailedTransactionMetadata } from "litesvm";
import {
  AccountRole,
  createTransactionMessage,
  setTransactionMessageFeePayer,
  setTransactionMessageLifetimeUsingBlockhash,
  appendTransactionMessageInstructions,
  compileTransaction,
  getAddressCodec,
  lamports,
  pipe,
} from "@solana/kit";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
const address = (i) => getAddressCodec().decode(new Uint8Array(32).fill(i));
const program = address(92),
  state = address(42),
  payer = address(81),
  system = address(0);
function bank(bytes) {
  const vm = new LiteSVM()
    .withSigverify(false)
    .withTransactionHistory(0n)
    .withLogBytesLimit(16384n);
  assert(
    !(
      vm.airdrop(payer, lamports(2000000000n)) instanceof
      FailedTransactionMetadata
    ),
  );
  vm.addProgram(program, bytes);
  vm.setAccount({
    address: state,
    programAddress: program,
    data: new Uint8Array(8).fill(255),
    executable: false,
    lamports: lamports(2000000n),
    space: 8n,
  });
  return vm;
}
function build(blockhash, data) {
  return pipe(
    createTransactionMessage({ version: "legacy" }),
    (m) => setTransactionMessageFeePayer(payer, m),
    (m) =>
      setTransactionMessageLifetimeUsingBlockhash(
        { blockhash, lastValidBlockHeight: 100n },
        m,
      ),
    (m) =>
      appendTransactionMessageInstructions(
        [
          {
            programAddress: program,
            accounts: [{ address: state, role: AccountRole.WRITABLE_SIGNER }],
            data,
          },
        ],
        m,
      ),
    compileTransaction,
  );
}
function observe(vm, tx) {
  const r = vm.simulateTransaction(tx),
    m = r.meta(),
    cu = m.computeUnitsConsumed();
  assert(cu > 0n);
  if (r instanceof FailedTransactionMetadata) {
    const e = r.err(),
      code = e.err?.()?.code;
    assert(e.index === 0 && Number.isInteger(code) && code > 0);
    return [code, 0n, cu];
  }
  assert.equal(m.returnData().data().length, 0);
  const posts = r.postAccounts();
  assert.equal(posts.length, 2);
  const s = posts.find((a) => a.address === state),
    p = posts.find((a) => a.address === payer);
  assert(
    s.programAddress === program &&
      !s.executable &&
      s.data.length === 8 &&
      s.lamports === 2000000n,
  );
  assert(
    p.programAddress === system &&
      !p.executable &&
      !p.data.length &&
      p.lamports === 1999990000n,
  );
  return [0, Buffer.from(s.data).readBigUInt64LE(), cu];
}
const [path, scenario, mode] = process.argv.slice(2);
assert(
  ["match", "rounding"].includes(scenario) &&
    ["js", "template", "verify"].includes(mode),
);
const input = readFileSync(path);
assert(input.length > 0 && input.length % 32 === 0);
const hash = createHash("sha256"),
  row = Buffer.alloc(20);
let differences = 0,
  rejected = 0,
  over = 0,
  first = null;
const start = performance.now();
for (const lang of ["root", "rt", "rs", "crust"]) {
  const a = bank(readFileSync("runs/fee_floor/" + lang + ".so"));
  const candidate =
    scenario === "rounding" && lang === "crust" ? "fee_ceil" : "fee_floor";
  const b = bank(readFileSync("runs/" + candidate + "/" + lang + ".so"));
  const blockhash = a.latestBlockhash();
  assert.equal(blockhash, b.latestBlockhash());
  // Only for one legacy instruction of a fixed size. Verify offsets with independent encodings.
  let template, offset;
  if (mode !== "js") {
    template = build(blockhash, Buffer.alloc(32));
    offset = template.messageBytes.length - 32;
    const marker = build(blockhash, Buffer.alloc(32, 255));
    assert.deepEqual(
      template.messageBytes.slice(0, offset),
      marker.messageBytes.slice(0, offset),
    );
    assert(
      Buffer.from(marker.messageBytes.slice(offset)).equals(
        Buffer.alloc(32, 255),
      ),
    );
  }
  for (let i = 0; i < input.length; i += 32) {
    const data = input.subarray(i, i + 32);
    let tx;
    if (mode === "js") tx = build(blockhash, data);
    else {
      const messageBytes = new Uint8Array(template.messageBytes);
      messageBytes.set(data, offset);
      tx = { ...template, messageBytes };
      if (mode === "verify") assert.deepEqual(tx, build(blockhash, data));
    }
    const left = observe(a, tx),
      right = observe(b, tx);
    if (left[0] !== right[0] || left[1] !== right[1]) {
      differences++;
      first ??= [lang, i / 32, Number(left[1]), Number(right[1])];
    } else if (left[0] !== 0) rejected++;
    else if (100n * right[2] > 105n * left[2]) over++;
    for (const [code, value, cu] of [left, right]) {
      row.writeUInt32LE(code);
      row.writeBigUInt64LE(value, 4);
      row.writeBigUInt64LE(cu, 12);
      hash.update(row);
    }
  }
}
console.log(
  JSON.stringify({
    ms: performance.now() - start,
    pairs: input.length / 8,
    differences,
    first,
    over,
    rejected,
    digest: hash.digest("hex"),
  }),
);
