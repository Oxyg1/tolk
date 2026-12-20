//! Conditional logit ranker trained by train/train_rank.py.
//! No words or contexts from the training set are stored in the coefficients.
use crate::fixer::RuEngine;

const N_FEAT: usize = 32;
const WEIGHTS: [f32; N_FEAT] = include!("rank_weights.in");
const WEIGHTS_PRO: [f32; N_FEAT] = include!("rank_weights_pro.in");

pub fn features(
    engine: &RuEngine,
    typed: &str,
    word: &str,
    edit: f32,
    core: f32,
    phrase: f32,
    phrase_is_unk: bool,
) -> [f32; N_FEAT] {
    let n = typed.chars().count();
    let m = word.chars().count();
    let split = word.split_once(' ');
    let (a, b) = split.unwrap_or((word, ""));
    let freq = |s: &str| {
        if s.len() == 2 {
            50000
        } else {
            engine.raw_freq(s)
        }
    };
    let f = freq(a);
    let g = if b.is_empty() { f } else { freq(b) };
    let flag = |v: bool| v as u8 as f32;
    let single = split.is_none();
    let dup = |s: &str| s.chars().zip(s.chars().skip(1)).any(|(x, y)| x == y);
    let sub = single && n == m && (edit - 1.7).abs() < 0.01;
    let inserted = single && n + 1 == m;
    let removed = single && n == m + 1;
    let trans = single && n == m && edit >= 2.35;
    let mut sub_pair: Option<(char, char)> = None;
    if single && n == m {
        let mut diffs = 0usize;
        let mut first = ('\0', '\0');
        for (ca, cb) in typed.chars().zip(word.chars()) {
            if ca != cb {
                diffs += 1;
                if diffs == 1 { first = (ca, cb); }
            }
        }
        if diffs == 1 { sub_pair = Some(first); }
    }
    let (kb_d, same_row_sub, phon_only) = if let Some((ca, cb)) = sub_pair {
        let d = crate::fixer::kb_dist(ca, cb).min(4.0);
        let sr = match (crate::fixer::jcuken_pos(ca), crate::fixer::jcuken_pos(cb)) {
            (Some((x1, y1)), Some((x2, y2))) => (y1 - y2).abs() < 0.1 && (x1 - x2).abs() <= 1.05,
            _ => false,
        };
        let ph = d > 1.55 && crate::fixer::is_phonetic_pair(ca, cb);
        (d, sr, ph)
    } else {
        (0.0, false, false)
    };
    let end_only = single && n >= 5 && m >= 5 && {
        let k = n.min(m).saturating_sub(2);
        typed.chars().take(k).eq(word.chars().take(k))
    };
    let two_del = single && m + 2 == n;
    let unk = flag(phrase_is_unk);
    [
        core,
        phrase,
        edit,
        (1.0 + f.min(g) as f32).ln(),
        flag(f.min(g) == 0),
        flag(!single),
        flag(!single && (a.len() == 2 || b.len() == 2)),
        flag(!single && b.len() == 2),
        flag(trans),
        flag(sub),
        flag(inserted),
        flag(removed),
        flag(removed && edit > 2.5),
        flag(removed && edit < 1.1 && edit >= 0.7),
        flag(single && edit < 0.7),
        flag(dup(typed) && !dup(word)),
        flag(typed.chars().next() != word.chars().next()),
        flag(single && m < 5),
        flag(single && m == n + 2),
        flag(single && inserted && edit < 0.7),
        flag(single && removed && edit < 0.7),
        flag(single && n == m && edit < 0.7),
        flag(typed.chars().last() != word.chars().last()),
        flag(
            single
                && n == m
                && edit < 0.7
                && typed
                    .chars()
                    .zip(word.chars())
                    .filter(|(a, b)| a != b)
                    .count()
                    == 1,
        ),
        kb_d,
        flag(same_row_sub),
        flag(phon_only),
        flag(two_del),
        unk,
        core * unk,
        flag(end_only),
        phrase * flag(end_only),
    ]
}

pub fn score(row: &[f32; N_FEAT]) -> f32 {
    row.iter().zip(WEIGHTS).map(|(x, w)| x * w).sum()
}

pub fn score_pro(row: &[f32; N_FEAT]) -> f32 {
    row.iter().zip(WEIGHTS_PRO).map(|(x, w)| x * w).sum()
}

pub struct Candidate {
    pub word: String,
    pub edit: f32,
    pub core: f32,
    pub phrase: f32,
    pub probability: f32,
}

pub fn normalize(rows: &mut [Candidate]) {
    rows.sort_by(|a, b| {
        b.probability
            .total_cmp(&a.probability)
            .then_with(|| a.word.cmp(&b.word))
    });
    let max = rows[0].probability;
    let mut sum = 0.0;
    for r in rows.iter_mut() {
        r.probability = (r.probability - max).max(-20.0).exp();
        sum += r.probability;
    }
    for r in rows {
        r.probability /= sum;
    }
}

pub fn choose(rows: &[Candidate]) -> Option<(String, i32)> {
    let best = rows.first()?;
    let p = best.probability;
    if let Some(second) = rows.get(1) {
        let confident = if best.edit < 0.35 {
            p >= 0.72
        } else {
            p >= 0.58
                || (p >= 0.45 && p >= 1.55 * second.probability)
                || (best.edit >= 1.35 && second.edit < 0.70 && p >= 0.46)
        };
        if !confident {
            return None;
        }
    }
    Some((best.word.clone(), (100.0 * p).round().min(99.0) as i32))
}

#[cfg(test)]
pub fn trace(word: &str, row: &[f32; N_FEAT]) {
    if std::env::var_os("TOLK_RANK_DATA").is_some() {
        println!("{}\t{:?}", word, row);
    }
}

#[test]
#[ignore = "training only, invoked by train/train_rank.py"]
fn rank_data() {
    let mut engine = RuEngine::load(std::path::Path::new("../../engine"));
    if std::env::var_os("TOLK_RANK_PRO").is_some() {
        assert!(engine.load_pro_file(std::path::Path::new("../../engine/ru_phrase_pro.bin")), "Missing ru_phrase_pro.bin");
        engine.use_pro = true;
    }
    let data = std::fs::read_to_string(std::env::var("TOLK_RANK_DATA").unwrap()).unwrap();
    for line in data.lines() {
        let mut fields = line.split('\t');
        let (ctx, typed, target) = (
            fields.next().unwrap(),
            fields.next().unwrap(),
            fields.next().unwrap(),
        );
        println!("@target\t{}", target);
        engine.find_fix(ctx, typed);
    }
}
