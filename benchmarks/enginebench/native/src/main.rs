use litesvm::LiteSVM;
use sha2::{Digest, Sha256};
use solana_account::{Account, ReadableAccount};
use solana_address::Address;
use solana_instruction::{AccountMeta, Instruction};
use solana_instruction_error::InstructionError;
use solana_message::Message;
use solana_transaction::Transaction;
use solana_transaction_error::TransactionError;
use std::{fs, time::Instant};

const PAYER: Address = Address::new_from_array([81; 32]);
const STATE: Address = Address::new_from_array([42; 32]);
const PROGRAM: Address = Address::new_from_array([92; 32]);
fn vm(bytes: &[u8]) -> LiteSVM {
    let mut bank = LiteSVM::new()
        .with_sigverify(false)
        .with_transaction_history(0)
        .with_log_bytes_limit(Some(16384));
    bank.airdrop(&PAYER, 2_000_000_000).unwrap();
    bank.add_program(PROGRAM, bytes).unwrap();
    bank.set_account(
        STATE,
        Account {
            lamports: 2_000_000,
            owner: PROGRAM,
            data: vec![255; 8],
            executable: false,
            rent_epoch: 0,
        },
    )
    .unwrap();
    bank
}
fn observe(bank: &LiteSVM, tx: Transaction) -> (u32, u64, u64) {
    match bank.simulate_transaction(tx) {
        Ok(result) => {
            assert!(result.meta.return_data.data.is_empty());
            let accounts = result.post_accounts;
            let state = &accounts.iter().find(|(k, _)| *k == STATE).unwrap().1;
            assert_eq!(state.owner(), &PROGRAM);
            assert!(!state.executable());
            assert_eq!(state.lamports(), 2_000_000);
            let payer = &accounts.iter().find(|(k, _)| *k == PAYER).unwrap().1;
            assert_eq!(accounts.len(), 2);
            assert_eq!(payer.lamports(), 1_999_990_000);
            assert!(
                payer.data().is_empty()
                    && !payer.executable()
                    && payer.owner() == &Address::default()
            );
            (
                0,
                u64::from_le_bytes(state.data().try_into().unwrap()),
                result.meta.compute_units_consumed,
            )
        }
        Err(err) => match err.err {
            TransactionError::InstructionError(0, InstructionError::Custom(code)) if code > 0 => {
                (code, 0, err.meta.compute_units_consumed)
            }
            other => panic!("Unexpected rejection {other:?}"),
        },
    }
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let input = fs::read(&args[1]).unwrap();
    assert!(!input.is_empty() && input.len() % 32 == 0);
    let regression = match args[2].as_str() {
        "match" => false,
        "rounding" => true,
        _ => panic!("unknown scenario"),
    };
    let mut digest = Sha256::new();
    let mut differences = 0;
    let mut rejected = 0;
    let mut over = 0;
    let mut first = None;
    let start = Instant::now();
    for lang in ["root", "rt", "rs", "crust"] {
        let a = vm(&fs::read(format!("runs/fee_floor/{lang}.so")).unwrap());
        let candidate = if regression && lang == "crust" {
            "fee_ceil"
        } else {
            "fee_floor"
        };
        let b = vm(&fs::read(format!("runs/{candidate}/{lang}.so")).unwrap());
        assert_eq!(a.latest_blockhash(), b.latest_blockhash());
        for (i, chunk) in input.chunks_exact(32).enumerate() {
            let ix =
                Instruction::new_with_bytes(PROGRAM, chunk, vec![AccountMeta::new(STATE, true)]);
            let tx = Transaction::new_unsigned(Message::new_with_blockhash(
                &[ix],
                Some(&PAYER),
                &a.latest_blockhash(),
            ));
            let left = observe(&a, tx.clone());
            let right = observe(&b, tx);
            if (left.0, left.1) != (right.0, right.1) {
                differences += 1;
                first.get_or_insert((lang, i, left.1, right.1));
            } else if left.0 != 0 {
                rejected += 1;
            } else if 100 * right.2 > 105 * left.2 {
                over += 1;
            }
            for (code, value, cu) in [left, right] {
                assert!(cu > 0);
                digest.update(code.to_le_bytes());
                digest.update(value.to_le_bytes());
                digest.update(cu.to_le_bytes());
            }
        }
    }
    let ms = start.elapsed().as_secs_f64() * 1000.;
    println!(
        "{}",
        serde_json::json!({"ms":ms,"pairs":input.len()/8,"differences":differences,"first":first,"over":over,"rejected":rejected,"digest":format!("{:x}",digest.finalize())})
    );
}
