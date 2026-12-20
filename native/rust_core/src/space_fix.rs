//! Neural cross-space fixer: fixes shifted spaces (знае тгде -> знает где,
//! знаетг де -> знает где, вса мом -> в самом) and accidental spaces inside a word
//! (дум аю -> думаю, се годня -> сегодня, не зна ю -> не знаю, мы по шли -> мы пошли).

use std::collections::HashSet;

use crate::fixer::{is_ru_letter, norm_ru, RuEngine};

fn is_ru_chars(s: &str) -> bool {
    !s.is_empty() && s.chars().all(is_ru_letter)
}

fn is_ru_disp(s: &str) -> bool {
    !s.is_empty() && s.chars().all(|c| is_ru_letter(c) || c == ' ')
}

fn is_func_1(ch: char) -> bool {
    matches!(ch, 'в' | 'с' | 'у' | 'к' | 'о' | 'я' | 'и' | 'а')
}

fn is_valid_tok(eng: &RuEngine, w: &str) -> bool {
    let mut it = w.chars();
    let Some(first) = it.next() else { return false; };
    if it.next().is_none() {
        return is_func_1(first);
    }
    eng.is_valid(w)
}

fn tok_freq(eng: &RuEngine, w: &str) -> u32 {
    let mut it = w.chars();
    let Some(first) = it.next() else { return 0; };
    if it.next().is_none() {
        return if is_func_1(first) { 50000 } else { 0 };
    }
    eng.raw_freq(w)
}

fn is_ambiguous_split_pair(a: &str, b: &str) -> bool {
    matches!(
        (a, b),
        ("за", "то") | ("по", "тому") | ("по", "этому") | ("от", "того")
        | ("при", "том") | ("при", "чем") | ("в", "место") | ("на", "счет")
        | ("в", "виду") | ("так", "же") | ("то", "же") | ("что", "бы")
        | ("и", "так") | ("в", "начале") | ("в", "конце") | ("на", "конец")
        | ("с", "начала") | ("по", "скольку") | ("на", "сколько") | ("в", "прочем")
        | ("на", "пример") | ("не", "много") | ("не", "чего") | ("не", "кого")
        | ("не", "куда") | ("не", "где") | ("не", "зачем") | ("ни", "чего")
        | ("ни", "кого") | ("ни", "где") | ("ни", "куда") | ("по", "прежнему")
        | ("во", "время") | ("в", "даль") | ("в", "высь") | ("в", "низ")
        | ("в", "верх") | ("на", "верх") | ("на", "встречу") | ("по", "верх")
        | ("с", "верху") | ("с", "низу") | ("до", "мой") | ("за", "чем")
        | ("по", "чему") | ("от", "чего") | ("по", "ка") | ("на", "до")
        | ("в", "се") | ("в", "сем") | ("в", "сех") | ("к", "то") | ("ч", "то")
        | ("не", "правда") | ("не", "знаю") | ("не", "могу") | ("не", "хочу")
        | ("не", "было") | ("не", "будет") | ("не", "надо") | ("не", "стоит")
        | ("с", "разу") | ("в", "месте") | ("в", "роде") | ("в", "нутри")
        | ("на", "зад") | ("в", "перед") | ("по", "том") | ("за", "тем")
    )
}

#[derive(Clone)]
struct SpaceCand {
    text: String,
    first_word: String,
    is_join: bool,
    from_raw: bool,
    raw_boost: f32,
    min_freq: u32,
}

fn push_unique(cands: &mut Vec<SpaceCand>, seen: &mut HashSet<String>, sc: SpaceCand) {
    if seen.insert(sc.text.clone()) {
        cands.push(sc);
    }
}

fn collect_from_joined(
    eng: &RuEngine,
    src: &str,
    k0: usize,
    orig_broken: bool,
    from_raw: bool,
    raw_boost: f32,
    orig_text: &str,
    cands: &mut Vec<SpaceCand>,
    seen: &mut HashSet<String>,
) {
    let chars: Vec<char> = src.chars().collect();
    let len = chars.len();
    if !(3..=28).contains(&len) { return; }

    // 1. Join into a single valid word (accidental space inside a word)
    if len >= 4 && eng.is_valid(src) {
        let fr = eng.raw_freq(src);
        if orig_broken || from_raw || fr >= 120 {
            push_unique(cands, seen, SpaceCand {
                text: src.to_string(),
                first_word: src.to_string(),
                is_join: true,
                from_raw,
                raw_boost: if from_raw { 2.0 } else { 0.0 },
                min_freq: fr,
            });
        }
    }

    // 2. Shift space left/right by 1..=2 characters
    let lo = k0.saturating_sub(2).max(1);
    let hi = (k0 + 2).min(len - 1);
    for k in lo..=hi {
        let a: String = chars[..k].iter().collect();
        let b: String = chars[k..].iter().collect();
        let cand_text = format!("{} {}", a, b);
        if cand_text == orig_text { continue; }
        if !is_valid_tok(eng, &a) || !is_valid_tok(eng, &b) { continue; }
        let fa = tok_freq(eng, &a);
        let fb = tok_freq(eng, &b);
        if a.chars().count() == 2 && fa < 150 { continue; }
        if b.chars().count() == 2 && fb < 150 { continue; }
        if a.chars().count() == 3 && fa < 35 { continue; }
        if b.chars().count() == 3 && fb < 35 { continue; }
        if fa == 0 && fb == 0 { continue; }
        let min_f = fa.min(fb);
        if !orig_broken && !from_raw && min_f < 100 { continue; }
        push_unique(cands, seen, SpaceCand {
            text: cand_text,
            first_word: a,
            is_join: false,
            from_raw,
            raw_boost,
            min_freq: min_f,
        });
    }
}

fn quick_fix_len3(eng: &RuEngine, w: &str) -> Option<String> {
    let chars: Vec<char> = w.chars().collect();
    if chars.len() != 3 { return None; }
    let mut best: Option<(String, u32)> = None;
    let mut consider = |cand: &str| {
        if eng.is_valid(cand) {
            let fr = eng.raw_freq(cand);
            if fr >= 1500 && best.as_ref().map_or(true, |b| fr > b.1) {
                best = Some((cand.to_string(), fr));
            }
        }
    };
    let mut buf = String::with_capacity(12);
    for i in 0..2 {
        if chars[i] != chars[i + 1] {
            buf.clear();
            for &c in &chars[..i] { buf.push(c); }
            buf.push(chars[i + 1]); buf.push(chars[i]);
            for &c in &chars[i + 2..] { buf.push(c); }
            consider(&buf);
        }
    }
    for i in 0..=3 {
        for &ch in &crate::fixer::RU_ALPHA {
            buf.clear();
            for &c in &chars[..i] { buf.push(c); }
            buf.push(ch);
            for &c in &chars[i..] { buf.push(c); }
            consider(&buf);
        }
    }
    best.map(|x| x.0)
}

pub fn fix_space_pair(
    eng: &mut RuEngine,
    prefix_before_prev: &str,
    prev_disp: &str,
    prev_raw: &str,
    cur: &str,
) -> Option<(String, i32)> {
    if eng.core.is_none() { return None; }
    let p = norm_ru(prev_disp);
    let c = norm_ru(cur);
    if !is_ru_disp(&p) || !is_ru_chars(&c) {
        return None;
    }
    let pr = norm_ru(prev_raw);
    let p_has_space = p.contains(' ');
    let prev_was_fixed = !pr.is_empty() && pr != p && is_ru_chars(&pr);
    let p_ok = if p_has_space { true } else { is_valid_tok(eng, &p) };
    let c_ok = is_valid_tok(eng, &c);
    let orig_broken = !p_ok || !c_ok;
    let both_broken = !p_ok && !c_ok;
    let orig_text = format!("{} {}", p, c);
    let p_len = p.chars().count();
    let c_len = c.chars().count();

    let mut cands: Vec<SpaceCand> = Vec::new();
    let mut seen: HashSet<String> = HashSet::new();

    // Candidate source 1: prev_disp + cur (only when prev_disp is a single word)
    if !p_has_space {
        let joined_disp = format!("{}{}", p, c);
        collect_from_joined(eng, &joined_disp, p_len, orig_broken, false, 0.0, &orig_text, &mut cands, &mut seen);
    }

    // Candidate source 2: prev_raw + cur (recovers early/late shift or split even after prev was auto-fixed!)
    if prev_was_fixed && (p_has_space || pr.chars().count().abs_diff(p_len) <= 2) {
        let joined_raw = format!("{}{}", pr, c);
        let boost = if p_has_space || pr.chars().count() > p_len { 2.2 } else { 0.0 };
        collect_from_joined(eng, &joined_raw, pr.chars().count(), true, true, boost, &orig_text, &mut cands, &mut seen);
    }

    // Filter out ambiguous valid split pairs (e.g. "за то" -> "зато") when both words are already valid
    if !orig_broken && !prev_was_fixed {
        let p_fr = tok_freq(eng, &p);
        let c_fr = tok_freq(eng, &c);
        cands.retain(|sc| {
            if sc.is_join {
                if is_ambiguous_split_pair(&p, &c) { return false; }
                return sc.min_freq >= 150;
            }
            (p_fr < 60 || c_fr < 60 || c_len == 1) && sc.min_freq >= 150
        });
    }
    if cands.is_empty() { return None; }

    // Compete fairly against single-word fixes on EITHER side (p_ok && !c_ok OR !p_ok && c_ok)
    let alt_single: Option<(String, String)> = if p_ok && !c_ok && !prev_was_fixed {
        let pref_c = format!("{}{} ", prefix_before_prev, p);
        let p_h = p.split_once(' ').map_or(p.as_str(), |x| x.0).to_string();
        eng.find_fix_stateless(&pref_c, &c).map(|(nw, _)| (format!("{} {}", p, nw), p_h))
    } else if !p_ok && c_ok && !prev_was_fixed {
        let p_fix = if p_len >= 4 {
            eng.find_fix_stateless(prefix_before_prev, &p).map(|(nw, _)| nw)
        } else if p_len == 3 {
            quick_fix_len3(eng, &p)
        } else {
            None
        };
        p_fix.map(|nw| {
            let h = nw.split_once(' ').map_or(nw.as_str(), |x| x.0).to_string();
            (format!("{} {}", nw, c), h)
        })
    } else {
        None
    };

    let mut eval_strs: Vec<String> = Vec::with_capacity(cands.len() + 3);
    eval_strs.push(orig_text.clone());
    eval_strs.push(p.clone());
    for sc in &cands { eval_strs.push(sc.text.clone()); }
    if let Some((ref alt, _)) = alt_single { eval_strs.push(alt.clone()); }

    let lm = eng.core_score_candidates(prefix_before_prev, &eval_strs);
    let orig_core = lm[0];
    let prev_core = lm[1];
    let c_cond_lp = orig_core - prev_core;

    let (orig_ph, cand_ph, alt_ph): (f32, Vec<f32>, f32) = if eng.use_pro && eng.phrase_pro.is_some() {
        let ps = eng.phrase_pro.as_mut().unwrap().score_candidates(prefix_before_prev, &eval_strs);
        let o_p = 0.35 * ps[0];
        let c_p: Vec<f32> = (0..cands.len()).map(|i| 0.35 * ps[2 + i]).collect();
        let a_p = if alt_single.is_some() { 0.35 * ps[2 + cands.len()] } else { 0.0 };
        (o_p, c_p, a_p)
    } else {
        let p_head = p.split_once(' ').map_or(p.as_str(), |x| x.0).to_string();
        let mut heads: Vec<String> = Vec::with_capacity(cands.len() + 2);
        heads.push(p_head.clone());
        for sc in &cands { heads.push(sc.first_word.clone()); }
        if let Some((_, ref ah)) = alt_single { heads.push(ah.clone()); }
        let (ph, ph_unk) = eng.phrase_score_words(prefix_before_prev, &heads);
        let ph_of = |w: &str| if ph.is_empty() { 0.0 } else { 0.35 * ph.get(w).copied().unwrap_or(ph_unk) };
        let o_p = ph_of(&p_head);
        let c_p: Vec<f32> = cands.iter().map(|sc| ph_of(&sc.first_word)).collect();
        let a_p = alt_single.as_ref().map_or(0.0, |(_, ah)| ph_of(ah));
        (o_p, c_p, a_p)
    };

    let orig_score = orig_core + orig_ph;
    let alt_score = alt_single.as_ref().map(|_| lm[2 + cands.len()] + alt_ph);

    let mut best_idx = 0usize;
    let mut best_score = f32::NEG_INFINITY;
    for (i, sc) in cands.iter().enumerate() {
        let len_comp = if sc.is_join { -1.8 } else { 0.0 };
        let fr_bonus = 0.06 * (1.0 + sc.min_freq as f32).ln();
        let s = lm[2 + i] + cand_ph[i] + len_comp + sc.raw_boost + fr_bonus;
        if s > best_score {
            best_score = s;
            best_idx = i;
        }
    }

    let best = &cands[best_idx];
    let margin_orig = best_score - orig_score;
    let margin_alt = alt_score.map_or(99.0, |a| best_score - a);

    let accept = if both_broken {
        margin_orig >= 0.5 && (best.min_freq >= 15 || (best.is_join && best.min_freq >= 5))
    } else if orig_broken {
        let min_m = if best.from_raw { 1.0 } else { 1.8 };
        margin_orig >= min_m && margin_alt >= 1.2
    } else if prev_was_fixed && best.from_raw {
        // Prev word was just auto-fixed (stripped letter, split space, or prematurely completed split word)
        let min_m = if best.is_join || p_has_space { 1.5 } else { 3.2 };
        let min_f = if best.is_join || p_has_space { 5 } else { 50 };
        margin_orig >= min_m && best.min_freq >= min_f
    } else {
        // Both words are valid and untouched: require overwhelming neural evidence
        margin_orig >= 6.0 && c_cond_lp <= -6.8 && best.min_freq >= 150
    };

    if !accept { return None; }
    let eff = margin_orig.min(margin_alt);
    let conf = (100.0f32 / (1.0 + (-eff).exp())).round().clamp(65.0, 99.0) as i32;
    Some((best.text.clone(), conf))
}
