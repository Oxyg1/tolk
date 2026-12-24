//! A conservative backoff for Pro. The edit values come from collect_candidates
//! (larger means stronger physical evidence). Never consulted for accepted fixes.
use crate::fixer::{fnv64, RuEngine, RU_ALPHA};

// Verify an extra key plus a swap or neighbouring-key substitution.
// The extra key can have been hit before or after the second error.
fn extra_key_path(input: &[char], word: &str) -> f32 {
    let want: Vec<_> = word.chars().collect();
    if input.len() != want.len() + 1 {
        return 0.0;
    }
    let near = |a, b| crate::fixer::kb_dist(a, b) <= 1.85;
    let mut support = 0.0_f32;
    for i in 1..input.len() {
        let mut shorter = input.to_vec();
        let extra = shorter.remove(i);
        let mut diff = shorter
            .iter()
            .zip(&want)
            .enumerate()
            .filter(|(_, (a, b))| a != b)
            .map(|(i, _)| i);
        let Some(j) = diff.next() else { continue };
        let swap = match diff.next() {
            None if near(shorter[j], want[j]) => false,
            Some(k)
                if k == j + 1
                    && shorter[j] == want[k]
                    && shorter[k] == want[j]
                    && diff.next().is_none() =>
            {
                true
            }
            _ => continue,
        };
        let prev = shorter[i - 1];
        let before = want[i - 1];
        if extra == prev || extra == before {
            support = support.max(if swap { 3.0 } else { 2.0 });
        } else if near(extra, prev) || near(extra, before) {
            support = support.max(if swap { 1.5 } else { 1.0 });
        }
    }
    support
}

impl RuEngine {
    // Second pass only after the normal ranker abstains. Preserve its priors
    // if the new evidence is weak, so the next word can still break a tie.
    pub(crate) fn resolve_abstention(
        &mut self,
        prefix: &str,
        low: &str,
        ranked: &mut Vec<crate::rank::Candidate>,
    ) -> Option<(String, i32)> {
        use crate::rank::Candidate;
        let mut chars: Vec<char> = low.chars().collect();
        let n = chars.len();
        if !(4..=24).contains(&n) {
            return None;
        }
        let first = ranked.first();
        // Preserve the possibility of a literal swap. A repeated key and
        // a transposition can produce exactly the same observed spelling.
        if let Some(top) = first {
            if top.edit != 2.4 && ranked.iter().any(|r| r.edit == 2.4 && r.probability > 0.30) {
                return None;
            }
            if top.edit == 1.6
                && top.word.ends_with("ть")
                && ranked.iter().any(|r| {
                    r.word != top.word
                        && r.edit == 1.6
                        && r.word.ends_with("ть")
                        && r.probability > 0.35
                        && (top.phrase - r.phrase).abs() < 0.2
                })
            {
                return None;
            }
        }
        // Keep ambiguous word boundaries for the existing right-context pass.
        if ranked.iter().any(|r| {
            r.word.contains(' ')
                && r.probability >= 0.1
                && !(n >= 9
                    && ranked.iter().any(|single| {
                        single.edit == 0.95
                            && low.starts_with(&single.word)
                            && single.core + single.phrase > r.core + r.phrase + 10.0
                    }))
        }) {
            return None;
        }
        let repeat = chars.windows(2).any(|p| p[0] == p[1]);
        let mut extra = Vec::new();
        // Direct neighbours sometimes suppress a plausible swap + omission.
        if n >= 5 {
            for i in 0..n - 1 {
                if chars[i] == chars[i + 1] {
                    continue;
                }
                chars.swap(i, i + 1);
                let key: String = chars.iter().collect();
                if let Some(hits) = self.del1.get(&fnv64(&key)) {
                    for &id in hits {
                        let w = &self.words[id as usize];
                        if self.raw_freq(w) >= 40
                            && self.is_valid(w)
                            && !ranked.iter().any(|r| r.word == *w)
                        {
                            extra.push(w.to_string());
                        }
                    }
                }
                chars.swap(i, i + 1);
            }
        }
        // Rare inflections need not occur in the frequency table. Require
        // a real dictionary hit and a long input before widening the search.
        if n >= 7 && (ranked.is_empty() || ranked.iter().all(|r| r.edit < 0.35)) {
            for i in 0..n - 1 {
                if chars[i] == chars[i + 1] {
                    continue;
                }
                chars.swap(i, i + 1);
                for j in 0..=n {
                    if n >= 9 && j < n && j != i && j != i + 1 {
                        let w: String = chars[..j].iter().chain(&chars[j + 1..]).collect();
                        if self.is_valid(&w) {
                            extra.push(w);
                        }
                    }
                    if n <= 12 {
                        for ch in RU_ALPHA {
                            let w: String =
                                chars[..j].iter().chain([&ch]).chain(&chars[j..]).collect();
                            if self.is_valid(&w) {
                                extra.push(w);
                            }
                        }
                    }
                }
                chars.swap(i, i + 1);
            }
        }
        extra.sort();
        extra.dedup();
        extra.retain(|w| !ranked.iter().any(|r| r.word == *w));
        if ranked.is_empty() && extra.is_empty() {
            return None;
        }
        let mut rows = Vec::new();
        let plural_subject = prefix
            .split_whitespace()
            .next_back()
            .is_some_and(|s| matches!(s, "мы" | "вы" | "они" | "которые" | "все" | "обе" | "оба"));
        let weak_pool = ranked.iter().all(|r| r.edit < 0.35);
        let mut physical = Vec::new();
        for r in ranked.iter().take(6) {
            if r.probability < 0.03 {
                continue;
            }
            let freq = self.raw_freq(&r.word) as f32;
            let mut score = r.probability.ln() + 0.32 * (1.0 + freq).ln() + 0.22 * r.core;
            if r.edit >= 2.55 && n >= 6 {
                score += 2.9;
            }
            // Preserve a typed reflexive ending and avoid inventing a soft sign.
            if low.ends_with("ся") && r.word.ends_with("ся") {
                if r.edit >= 1.7 || (0.45..0.55).contains(&r.edit) {
                    score += 0.55;
                }
            }
            // Prefer keeping a complete inflection over changing its final letter.
            if (1.6..1.7).contains(&r.edit)
                && r.word.chars().count() > n
                && [
                    "ми", "ть", "ого", "ему", "ыми", "ых", "ая", "ий", "ое", "ые",
                ]
                .iter()
                .any(|end| low.ends_with(end) && r.word.ends_with(end))
            {
                score += 0.75;
            }
            // Removing a repeated key plus a substitution or swap.
            if repeat && n == r.word.chars().count() + 1 && (0.35..0.70).contains(&r.edit) {
                score += 0.85;
            }
            if (r.edit - 0.55).abs() < 0.01 && r.word.chars().count() == n + 1 {
                score += 1.55;
            }
            if r.edit < 0.35 {
                score -= 1.4;
            }
            if r.edit >= 1.7
                && r.edit < 2.0
                && r.core > ranked[0].core
                && r.phrase > ranked[0].phrase
            {
                score += 0.35;
            }
            if r.edit >= 0.9 && r.edit < 1.0 && n >= 9 {
                score += 2.3;
            }
            if r.word.contains(' ') {
                score -= 0.6;
            }
            if low.ends_with("ь") && r.word.ends_with("ть") {
                score += 1.25;
            }
            if r.word.chars().count() == n + 1 && r.word.ends_with(low) {
                score -= 0.55;
            }
            let path = if r.edit < 0.7 {
                extra_key_path(&chars, &r.word)
            } else {
                0.0
            };
            if path > 0.0 {
                score += path;
                physical.push(r.word.clone());
            }
            if r.edit == 0.95 && n >= 9 && low.starts_with(&r.word) {
                score += 3.0;
            }
            if plural_subject && (r.word.ends_with("лись") || r.word.ends_with("ли")) {
                score += 2.0;
            }
            if r.edit == 1.6
                && n >= 6
                && ranked.iter().any(|s| s.edit == 0.38 && s.probability > 0.3)
            {
                score += 3.0;
            }
            rows.push(Candidate {
                word: r.word.clone(),
                core: r.core,
                phrase: r.phrase,
                edit: r.edit,
                probability: score,
            });
        }
        if !extra.is_empty() && extra.len() <= 6 {
            let mut probes = extra.clone();
            probes.push(low.to_owned());
            let core = self.core_score_candidates(prefix, &probes);
            let phrase = self.phrase_pro.as_mut()?.score_candidates(prefix, &probes);
            let reference = rows
                .iter()
                .map(|r| r.core + r.phrase)
                .fold(core[extra.len()] + phrase[extra.len()], f32::max);
            let prior = rows
                .iter()
                .map(|r| r.probability)
                .fold(f32::NEG_INFINITY, f32::max);
            for (i, word) in extra.into_iter().enumerate() {
                let gain = core[i] + phrase[i] - reference;
                if gain < 3.0 && !(weak_pool && core[i] + phrase[i] > -36.0 && probes.len() == 2) {
                    continue;
                }
                rows.push(Candidate {
                    word,
                    core: core[i],
                    phrase: phrase[i],
                    edit: 0.50,
                    probability: if prior.is_finite() {
                        prior + if weak_pool { 2.0 } else { 0.5 * (gain - 3.0) }
                    } else {
                        0.5 * gain
                    },
                });
            }
        }
        // Never promote an originally weak singleton by dropping all its competitors.
        if rows.is_empty() || (rows.len() == 1 && !ranked.is_empty()) {
            return None;
        }
        crate::rank::normalize(&mut rows);
        let best = &rows[0];
        if best.edit < 0.35 || best.word.contains(' ') || best.probability < 0.55 {
            return None;
        }
        let m = best.word.chars().count();
        if (best.edit - 0.40).abs() < 0.001 || (n == 4 && m != n + 1) {
            return None;
        }
        if n <= 5 && m <= n {
            return None;
        }
        if n == m + 2 && best.edit > 2.5 {
            return None;
        }
        // Avoid overriding a strong one-edit reading with a more frequent
        // unrelated word. Repeated keys supply independent evidence.
        let rescue = best.edit == 0.50 && !ranked.iter().any(|r| r.word == best.word);
        let verified = physical.len() == 1 && physical[0] == best.word && n >= 7;
        if !rescue
            && !verified
            && best.edit < 0.70
            && ranked.iter().any(|r| {
                r.edit >= 1.2 && r.probability > 0.12 && (!repeat || r.core > best.core - 4.0)
            })
        {
            return None;
        }
        if best.edit == 1.7
            && ranked.first()?.edit == 1.7
            && best.word != ranked[0].word
            && best.phrase < ranked[0].phrase + 0.5
        {
            return None;
        }
        if !verified
            && best.edit < 0.70
            && best.edit != 0.50
            && best.edit != 0.55
            && ranked.iter().any(|r| {
                r.word != best.word && r.edit < 0.35 && r.probability > 0.40 && r.core > best.core
            })
        {
            return None;
        }
        if m < 4 || self.raw_freq(&best.word) == 0 && best.edit != 0.50 {
            return None;
        }
        if n < 9
            && n == m + 1
            && low.starts_with(&best.word)
            && "ивскуоая".contains(low.chars().last()?)
        {
            return None;
        }

        if n == 4 && !best.word.starts_with(low) && ranked.first()?.word != best.word {
            return None;
        }
        if !rescue
            && n <= 5
            && ranked.first()?.word != best.word
            && best.core < ranked.first()?.core + 0.05
        {
            return None;
        }
        // Two missing letters and mixed edits often leave several equally
        // plausible inflections. Require stronger evidence than for a repeated key.
        if best.edit < 0.7 && !rescue && !verified {
            let swap_insert = best.edit == 0.55 && m == n + 1 && n >= 6;
            let threshold = if repeat || swap_insert { 0.65 } else { 0.80 };
            if best.probability < threshold
                || (best.core < -14.0 && best.phrase < -14.0 && !swap_insert)
            {
                return None;
            }
        } else if !rescue
            && !verified
            && !(best.edit == 0.95 && n >= 9 && low.starts_with(&best.word))
        {
            let first = ranked.first()?;
            // A word shortened by deleting a character can also be a more
            // common neighbour. Avoid switching solely on corpus frequency.
            if m < n
                && best.word != first.word
                && (best.edit < 2.5 || best.core + best.phrase + 2.0 < first.core + first.phrase)
            {
                return None;
            }
            let ending = (best.edit == 1.7
                && n >= 6
                && first.word == best.word
                && !repeat
                && ranked.iter().skip(1).any(|s| {
                    s.edit == 1.7
                        && s.probability > 0.2
                        && best.core > s.core
                        && best.phrase > s.phrase
                }))
                || low.ends_with('ь') && best.word.ends_with("ть")
                || low.ends_with("ми") && best.word.ends_with("ми")
                || best.word.starts_with(low)
                || (m == n + 1
                    && best
                        .word
                        .chars()
                        .zip(low.chars())
                        .take_while(|(a, b)| a == b)
                        .count()
                        == n - 1);
            if best.probability < 0.65 && !ending && best.core.min(best.phrase) < -7.0 {
                return None;
            }
        }
        let answer = (
            best.word.clone(),
            (100.0 * best.probability).round().min(90.0) as i32,
        );
        *ranked = rows;
        Some(answer)
    }
}
