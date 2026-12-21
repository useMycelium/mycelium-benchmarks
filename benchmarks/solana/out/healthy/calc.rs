#![no_std]
#[cfg(target_os="solana")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {loop {}}
#[no_mangle]
pub unsafe extern "C" fn entrypoint(p: *mut u8) -> u64 {
    if *p.add(0).cast::<u64>() != 1 { return 1; }
    if *p.add(9).cast::<u8>() != 1 { return 1; }
    if *p.add(10).cast::<u8>() != 1 { return 1; }
    if *p.add(88).cast::<u64>() != 8 { return 1; }
    if *p.add(10352).cast::<u64>() != 32 { return 1; }
    if *p.add(48).cast::<u64>() != *p.add(10392).cast::<u64>() { return 1; }
    if *p.add(56).cast::<u64>() != *p.add(10400).cast::<u64>() { return 1; }
    if *p.add(64).cast::<u64>() != *p.add(10408).cast::<u64>() { return 1; }
    if *p.add(72).cast::<u64>() != *p.add(10416).cast::<u64>() { return 1; }
    let x = *p.add(10360).cast::<u64>();
    let y = *p.add(10368).cast::<u64>();
    let z = *p.add(10376).cast::<u64>();
    let v = *p.add(10384).cast::<u64>();
    if x == 0 { return 2; }
    if x > 10000 { return 2; }
    if y == 0 { return 2; }
    if y > 10000 { return 2; }
    if z == 0 { return 2; }
    if z > 10000 { return 2; }
    if v > 10000 { return 2; }
    if x*y>=z*10000 { *p.add(96).cast::<u64>() = 1; } else { *p.add(96).cast::<u64>() = 0; }
    0
}
