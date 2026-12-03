// Bug-hunt property test (not for commit): random add_sample / take_profile_and_reset /
// StringTable::clear sequences mirroring signal_backend::ProfileBuffer, decoded with prost and
// compared against a model of complete root-to-leaf stacks and weights.
use prost::Message;
use pyroscope_pprof::proto::Profile;
use pyroscope_pprof::{FunctionMirror, PProfBuilder, PySpyProfile, StringTable, TimeRange};
use std::collections::{BTreeMap, HashSet};
use std::time::{Duration, UNIX_EPOCH};

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: u64) -> u64 {
        self.next() % n
    }
}

type Stack = Vec<(String, String, i64)>; // root-to-leaf

fn decode_and_check(bytes: &[u8]) -> BTreeMap<Stack, i64> {
    let p = Profile::decode(bytes).unwrap();
    assert_eq!(p.string_table.first().map(|s| s.as_str()), Some(""));
    let st = |i: i64| -> String {
        assert!(i >= 0 && (i as usize) < p.string_table.len(), "dangling string {i}");
        p.string_table[i as usize].clone()
    };
    let mut fids = HashSet::new();
    for f in &p.function {
        assert_ne!(f.id, 0);
        assert!(fids.insert(f.id), "dup function id");
        st(f.name);
        st(f.filename);
    }
    let mut fkeys = HashSet::new();
    for f in &p.function {
        assert!(fkeys.insert((f.name, f.filename)), "function not deduped");
    }
    let mut lids = HashSet::new();
    let mut lkeys = HashSet::new();
    for l in &p.location {
        assert_ne!(l.id, 0);
        assert!(lids.insert(l.id));
        assert_eq!(l.line.len(), 1);
        assert!(fids.contains(&l.line[0].function_id));
        assert!(lkeys.insert((l.line[0].function_id, l.line[0].line)), "location not deduped");
    }
    let mut out = BTreeMap::new();
    let mut seen = HashSet::new();
    for s in &p.sample {
        assert_eq!(s.value.len(), p.sample_type.len());
        assert!(seen.insert(s.location_id.clone()), "duplicate sample stack");
        let stack: Stack = s
            .location_id
            .iter()
            .rev()
            .map(|id| {
                let l = p.location.iter().find(|l| l.id == *id).expect("dangling loc");
                let f = p.function.iter().find(|f| f.id == l.line[0].function_id).unwrap();
                (st(f.name), st(f.filename), l.line[0].line)
            })
            .collect();
        *out.entry(stack).or_insert(0) += s.value[0];
    }
    // every function/location referenced? (not required by pprof, just info)
    assert_eq!(st(p.sample_type[0].r#type), "cpu");
    assert_eq!(st(p.sample_type[0].unit), "nanoseconds");
    out
}

#[test]
fn random_windows_roundtrip() {
    for seed in 1..400u64 {
        let mut rng = Rng(seed.wrapping_mul(0x9E3779B97F4A7C15) | 1);
        let mut builder = PProfBuilder::<PySpyProfile>::new();
        let mut strings = StringTable::new();
        let names: Vec<String> = (0..(1 + rng.below(30)))
            .map(|i| if i == 0 { String::new() } else { format!("f{i}") })
            .collect();
        let files: Vec<String> = (0..(1 + rng.below(5))).map(|i| format!("file{i}.py")).collect();
        for window in 0..(1 + rng.below(25)) {
            let mut model: BTreeMap<Stack, i64> = BTreeMap::new();
            let rate = [100u32, 7, 250, 1000][rng.below(4) as usize];
            let period = 1_000_000_000 / rate as i64;
            for _ in 0..rng.below(200) {
                let depth = rng.below(40) as usize;
                let mut leaf_first: Stack = (0..depth)
                    .map(|_| {
                        (
                            names[rng.below(names.len() as u64) as usize].clone(),
                            files[rng.below(files.len() as u64) as usize].clone(),
                            rng.below(5) as i64,
                        )
                    })
                    .collect();
                // intern some noise strings like failed resolutions would
                if rng.below(4) == 0 {
                    strings.add(&format!("noise{}", rng.below(100)));
                }
                let count = 1 + rng.below(3) as i64;
                let frames: Vec<_> = leaf_first
                    .iter()
                    .map(|(n, f, l)| {
                        (
                            FunctionMirror {
                                name: strings.add(n),
                                filename: strings.add(f),
                            },
                            *l,
                        )
                    })
                    .collect();
                builder.add_sample(frames, [count]);
                leaf_first.reverse();
                *model.entry(leaf_first).or_insert(0) += count * period;
            }
            builder.set_profile_type(&mut strings, rate);
            let tr = TimeRange::new(
                UNIX_EPOCH + Duration::from_secs(window * 10),
                UNIX_EPOCH + Duration::from_secs(window * 10 + 10),
            )
            .unwrap();
            let p = builder.take_profile_and_reset(&strings, &tr);
            if rng.below(2) == 0 {
                strings.clear();
            } else {
                strings = StringTable::new();
            }
            match p {
                None => assert!(model.is_empty(), "seed {seed} window {window}"),
                Some(mut p) => {
                    for s in &mut p.sample {
                        s.value[0] = s.value[0].saturating_mul(p.period);
                    }
                    assert_eq!(p.period, period);
                    assert_eq!(p.time_nanos, (window * 10) as i64 * 1_000_000_000);
                    assert_eq!(p.duration_nanos, 10_000_000_000);
                    let got = decode_and_check(&p.encode_to_vec());
                    assert_eq!(got, model, "seed {seed} window {window}");
                }
            }
        }
    }
}
