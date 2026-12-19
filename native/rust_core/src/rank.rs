//! Conditional logit ranker trained by train/train_rank.py.
//! No words or contexts from the training set are stored in the coefficients.
use crate::fixer::RuEngine;

const WEIGHTS: [f32; 24] = include!("rank_weights.in");

pub fn features(
    engine: &RuEngine,
    typed: &str,
    word: &str,
    edit: f32,
    core: f32,
    phrase: f32,
) -> [f32; 24] {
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
    ]
}

pub fn score(row: &[f32; 24]) -> f32 {
    row.iter().zip(WEIGHTS).map(|(x, w)| x * w).sum()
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
pub fn trace(word: &str, row: &[f32; 24]) {
    if std::env::var_os("TOLK_RANK_DATA").is_some() {
        println!("{}\t{:?}", word, row);
    }
}

#[test]
#[ignore = "training only, invoked by train/train_rank.py"]
fn rank_data() {
    let mut engine = RuEngine::load(std::path::Path::new("../../engine"));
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
