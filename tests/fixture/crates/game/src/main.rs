//! The fixture's binary: `shot`, `replay` and `bench`, as the kit's contracts ask. It "draws" with std alone.

use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let flag = |name: &str| {
        args.iter()
            .position(|a| a == name)
            .and_then(|i| args.get(i + 1))
            .cloned()
    };
    match args.first().map(String::as_str) {
        Some("--version") => println!("game {}", env!("CARGO_PKG_VERSION")),
        Some("shot") => {
            let size = flag("--size").unwrap_or_else(|| "320x180".into());
            let Some((w, h)) = size
                .split_once('x')
                .and_then(|(w, h)| Some((w.parse().ok()?, h.parse().ok()?)))
            else {
                eprintln!("bad --size");
                return ExitCode::FAILURE;
            };
            let camera = flag("--camera")
                .or_else(|| flag("--view"))
                .unwrap_or_default();
            let Some(out) = flag("--out") else {
                eprintln!("no --out");
                return ExitCode::FAILURE;
            };
            if let Err(e) = std::fs::write(out, png(w, h, &camera)) {
                eprintln!("{e}");
                return ExitCode::FAILURE;
            }
            println!("ADAPTER fixture (no GPU)");
        }
        Some("replay") => {
            let Some(text) = flag("--replay").and_then(|p| std::fs::read_to_string(p).ok()) else {
                eprintln!("no replay");
                return ExitCode::FAILURE;
            };
            let mut state = 0xcbf2_9ce4_8422_2325_u64;
            for (tick, input) in text
                .split_whitespace()
                .filter_map(|w| w.parse().ok())
                .enumerate()
            {
                state = sim::step(state, input);
                println!("STATE_HASH {tick} {state:016x}");
            }
        }
        Some("bench") => println!("BENCH step_ns 12.5 ns\nBENCH frames_fps 60"),
        _ => println!("cash {:?}", sim::buy(10, 3)),
    }
    ExitCode::SUCCESS
}

/// An RGB PNG with stored (uncompressed) deflate blocks: a gradient that depends on the camera, or one flat colour for a
/// camera named "wall" (the shot tool must refuse that).
fn png(w: u32, h: u32, camera: &str) -> Vec<u8> {
    let shift = camera
        .bytes()
        .fold(0u32, |a, b| a.wrapping_mul(31).wrapping_add(u32::from(b)));
    let mut raw = Vec::new();
    for y in 0..h {
        raw.push(0);
        for x in 0..w {
            if camera == "wall" {
                raw.extend([40, 40, 40]);
            } else {
                raw.extend([
                    (x * 255 / w.max(1)) as u8,
                    (y * 255 / h.max(1)) as u8,
                    ((x / 16 + y / 16 + shift) % 2 * 200) as u8,
                ]);
            }
        }
    }
    let mut z = vec![0x78, 0x01];
    let blocks = raw.chunks(65535).count();
    for (i, block) in raw.chunks(65535).enumerate() {
        let n = block.len() as u16;
        z.push(u8::from(i + 1 == blocks));
        z.extend(n.to_le_bytes());
        z.extend((!n).to_le_bytes());
        z.extend(block);
    }
    let (mut a, mut b) = (1u32, 0u32);
    for &byte in &raw {
        a = (a + u32::from(byte)) % 65521;
        b = (b + a) % 65521;
    }
    z.extend(((b << 16) | a).to_be_bytes());
    let mut head = Vec::new();
    head.extend(w.to_be_bytes());
    head.extend(h.to_be_bytes());
    head.extend([8, 2, 0, 0, 0]);
    let mut out = vec![0x89, b'P', b'N', b'G', 13, 10, 26, 10];
    for (name, data) in [(b"IHDR", head), (b"IDAT", z), (b"IEND", Vec::new())] {
        out.extend((data.len() as u32).to_be_bytes());
        let body: Vec<u8> = name.iter().copied().chain(data).collect();
        out.extend(&body);
        out.extend(crc(&body).to_be_bytes());
    }
    out
}

fn crc(data: &[u8]) -> u32 {
    !data.iter().fold(!0u32, |mut c, &byte| {
        c ^= u32::from(byte);
        for _ in 0..8 {
            c = if c & 1 == 1 {
                0xedb8_8320 ^ (c >> 1)
            } else {
                c >> 1
            };
        }
        c
    })
}
