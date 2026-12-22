//! Retrospective right-context re-scorer (Bayesian posterior update).
//! When word #1 is an ambiguous typo (either fixed with p1 < 0.98 and p2 >= 0.015,
//! or skipped due to a close tie like борода/борьба, каждый/каждой, красивые/красивое),
//! we remember its top candidates and re-score them as soon as word #2 completes,
//! using conditional right-context evidence log P(w2 | prefix + cand_i).

use crate::fixer::{is_ru_word, norm_ru, RuEngine};

#[derive(Clone)]
pub struct PendingAmbig {
    pub prefix_before: String,
    pub shown_word: String,
    pub was_fixed: bool,
    pub cands: Vec<(String, f32, f32)>, // (word, prior_prob, base_core)
}

pub fn build_pending(
    prefix_before: &str,
    low: &str,
    ranked: &[crate::rank::Candidate],
    chosen: &Option<(String, i32)>,
) -> Option<PendingAmbig> {
    if ranked.len() < 2 {
        return None;
    }
    let cands: Vec<(String, f32, f32)> = ranked
        .iter()
        .filter(|c| c.probability >= 0.01)
        .take(5)
        .map(|c| (c.word.clone(), c.probability, c.core))
        .collect();
    if cands.len() < 2 {
        return None;
    }
    let (shown_word, was_fixed) = match chosen {
        Some((w, _)) => {
            if cands[0].1 >= 0.99 || cands[1].1 < 0.01 {
                return None;
            }
            (norm_ru(w), true)
        }
        None => (low.to_string(), false),
    };
    Some(PendingAmbig {
        prefix_before: norm_ru(prefix_before),
        shown_word,
        was_fixed,
        cands,
    })
}

pub fn recheck_prev(
    eng: &mut RuEngine,
    prefix_before_prev: &str,
    prev_disp: &str,
    cur_word: &str,
) -> Option<(String, i32)> {
    let amb = eng.prev_ambig.clone()?;
    if eng.core.is_none() {
        return None;
    }
    let pd = norm_ru(prev_disp);
    let cw = norm_ru(cur_word);
    if pd != amb.shown_word || norm_ru(prefix_before_prev) != amb.prefix_before {
        return None;
    }
    let cw_len = cw.chars().count();
    let valid_cw = if cw_len == 1 {
        !amb.was_fixed && matches!(cw.chars().next(), Some('в' | 'с' | 'у' | 'к' | 'о' | 'и' | 'а' | 'я'))
    } else {
        is_ru_word(&cw) && eng.is_valid(&cw)
    };
    if !valid_cw {
        return None;
    }

    let k = amb.cands.len();
    let pairs: Vec<String> = amb.cands.iter().map(|(w, _, _)| format!("{} {}", w, cw)).collect();
    let pair_core = eng.core_score_candidates(&amb.prefix_before, &pairs);

    let pro_on = eng.use_pro && eng.phrase_pro.is_some();
    let mut rc = vec![0.0f32; k];
    let mut post = vec![0.0f32; k];
    for i in 0..k {
        let dc = pair_core[i] - amb.cands[i].2;
        let ctx_i = format!("{}{} ", amb.prefix_before, amb.cands[i].0);
        rc[i] = match eng.phrase_score_single_next(&ctx_i, &cw) {
            Some(dp) if pro_on => 0.55 * dc + 0.65 * dp,
            Some(dp) => 0.70 * dc + 0.38 * dp,
            None => 0.90 * dc,
        };
        post[i] = amb.cands[i].1.max(1e-4).ln() + rc[i];
    }

    let max_p = post.iter().copied().fold(f32::NEG_INFINITY, f32::max);
    let exps: Vec<f32> = post.iter().map(|&v| (v - max_p).max(-20.0).exp()).collect();
    let sum_e: f32 = exps.iter().sum();
    let probs: Vec<f32> = exps.iter().map(|&e| e / sum_e).collect();

    let mut order: Vec<usize> = (0..k).collect();
    order.sort_by(|&a, &b| post[b].total_cmp(&post[a]));
    let bi = order[0];
    let si = order[1];
    let margin = post[bi] - post[si];
    let winner = &amb.cands[bi].0;

    let accept = if amb.was_fixed {
        if *winner == amb.shown_word {
            return None;
        }
        let shown_idx = amb.cands.iter().position(|(w, _, _)| *w == amb.shown_word).unwrap_or(0);
        let rc_gain = rc[bi] - rc[shown_idx];
        probs[bi] >= 0.78 && margin >= 1.25 && rc_gain >= 1.65
    } else {
        let rc_gain = rc[bi] - rc[si];
        if cw_len == 1 {
            probs[bi] >= 0.78 && margin >= 1.35 && rc_gain >= 1.20
        } else {
            probs[bi] >= 0.72 && margin >= 1.05 && rc_gain >= 0.35
        }
    };

    if !accept {
        return None;
    }
    eng.prev_ambig = None;
    let conf = (100.0 * probs[bi]).round().clamp(70.0, 99.0) as i32;
    Some((winner.clone(), conf))
}
