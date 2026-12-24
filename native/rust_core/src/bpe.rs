//! Zero-dependency Trailing-▁ (</w>) BPE Phrase Transformer (Tolk Pro, NRP2 format).
//! Bit-identical to pro/train_bpe_pro.py: 0% <UNK> on all Russian inflections, native 'ё',
//! shared-stem KV-cache scoring for candidate words & right-context pairs, and Tab completion.
use std::collections::HashMap;

use crate::fixer::{fnv64, is_ru_letter, norm_keep_yo, norm_ru};
use crate::transformer::{log_softmax, Transformer};

const EOW: char = '\u{2581}'; // ▁
const BOS_ID: usize = 0;
const UNK_ID: usize = 2;
const NUM_ID: usize = 3;

pub struct BpePhrase {
    pub model: Transformer,
    pub vocab: Vec<String>,
    pub tok2id: HashMap<String, usize>,
    pub merges: HashMap<(String, String), usize>,
    pub punct_ids: HashMap<char, usize>,
    pub prefix_words: HashMap<u64, Vec<u16>>,
    pub eow_word_mask: Vec<bool>,
    word_cache: HashMap<String, Vec<usize>>,
    dist_buf: Vec<Vec<f32>>,
}

impl BpePhrase {
    #[allow(dead_code)]
    pub fn load_bytes(raw: &[u8]) -> Option<Self> {
        let mut model = Transformer::load_packed(raw, b"NRP3")
            .or_else(|| Transformer::load(raw, b"NRP2"))?;
        let (v_part, m_part) = model.vocab_raw.split_once("\n---MERGES---\n")?;
        let vocab: Vec<String> = v_part.split('\n').map(|s| s.to_string()).collect();
        let mut tok2id = HashMap::with_capacity(vocab.len());
        let mut punct_ids = HashMap::new();
        let mut prefix_words: HashMap<u64, Vec<u16>> = HashMap::new();
        let mut eow_word_mask = vec![false; vocab.len()];
        let mut pref = String::with_capacity(32);

        for (tid, tok) in vocab.iter().enumerate() {
            tok2id.insert(tok.clone(), tid);
            if tok.chars().count() == 1 {
                let ch = tok.chars().next().unwrap();
                if ".,!?;:-".contains(ch) {
                    punct_ids.insert(ch, tid);
                }
            }
            if tid >= 4 && tok.ends_with(EOW) {
                let bare = &tok[..tok.len() - EOW.len_utf8()];
                if bare.chars().count() >= 2 && bare.chars().all(is_ru_letter) {
                    eow_word_mask[tid] = true;
                    let nw = norm_ru(bare);
                    let chars: Vec<char> = nw.chars().collect();
                    let lim = chars.len().min(11);
                    pref.clear();
                    for k in 0..lim {
                        pref.push(chars[k]);
                        if k >= 1 && k + 1 < chars.len() {
                            prefix_words.entry(fnv64(&pref)).or_default().push(tid as u16);
                        }
                    }
                }
            }
        }

        let mut merges = HashMap::new();
        for (rank, line) in m_part.split('\n').enumerate() {
            if let Some((a, b)) = line.split_once(' ') {
                merges.insert((a.to_string(), b.to_string()), rank);
            }
        }
        model.vocab_raw = String::new();

        Some(Self {
            model,
            vocab,
            tok2id,
            merges,
            punct_ids,
            prefix_words,
            eow_word_mask,
            word_cache: HashMap::with_capacity(4096),
            dist_buf: Vec::new(),
        })
    }

    /// Prune BPE suffix fragments (e.g. "рий▁", "ться▁", "ный▁") from standalone
    /// next-word and prefix-completion tables using the full Russian lexicon.
    pub fn filter_valid_words(
        &mut self,
        is_valid: impl Fn(&str) -> bool,
        raw_freq: impl Fn(&str) -> u32,
    ) {
        let mut keep = vec![false; self.vocab.len()];
        for (tid, tok) in self.vocab.iter().enumerate() {
            if !self.eow_word_mask[tid] {
                continue;
            }
            let bare = tok.trim_end_matches(EOW);
            let clen = bare.chars().count();
            let nw = norm_ru(bare);
            let min_fr = match clen {
                0..=1 => u32::MAX,
                2 => 2500,
                3 => 250,
                4 => 100,
                _ => 25,
            };
            let ok = is_valid(&nw) && raw_freq(&nw) >= min_fr;
            self.eow_word_mask[tid] = ok;
            keep[tid] = ok;
        }
        self.prefix_words.retain(|_, list| {
            list.retain(|&tid| keep.get(tid as usize).copied().unwrap_or(false));
            !list.is_empty()
        });
    }

    pub fn encode_word(&mut self, w: &str) -> Vec<usize> {
        if let Some(hit) = self.word_cache.get(w) {
            return hit.clone();
        }
        let chars: Vec<char> = w.chars().collect();
        let n = chars.len();
        if n == 0 {
            return Vec::new();
        }
        let mut sym: Vec<String> = Vec::with_capacity(n);
        for (i, &c) in chars.iter().enumerate() {
            if i + 1 == n {
                let mut s = String::with_capacity(6);
                s.push(c);
                s.push(EOW);
                sym.push(s);
            } else {
                sym.push(c.to_string());
            }
        }
        while sym.len() > 1 {
            let mut best_rank = usize::MAX;
            let mut best_idx = usize::MAX;
            for i in 0..sym.len() - 1 {
                // Borrow via tuple key allocation avoided on miss? Still tiny (<10 chars) & cached!
                if let Some(&r) = self.merges.get(&(sym[i].clone(), sym[i + 1].clone())) {
                    if r < best_rank {
                        best_rank = r;
                        best_idx = i;
                    }
                }
            }
            if best_idx == usize::MAX {
                break;
            }
            let a = sym[best_idx].clone();
            let b = sym[best_idx + 1].clone();
            let mut ab = String::with_capacity(a.len() + b.len());
            ab.push_str(&a);
            ab.push_str(&b);
            let mut nxt = Vec::with_capacity(sym.len());
            let mut i = 0;
            while i < sym.len() {
                if i + 1 < sym.len() && sym[i] == a && sym[i + 1] == b {
                    nxt.push(ab.clone());
                    i += 2;
                } else {
                    nxt.push(sym[i].clone());
                    i += 1;
                }
            }
            sym = nxt;
        }
        let ids: Vec<usize> = sym.iter().map(|s| self.tok2id.get(s).copied().unwrap_or(UNK_ID)).collect();
        if self.word_cache.len() < 16384 {
            self.word_cache.insert(w.to_string(), ids.clone());
        }
        ids
    }

    pub fn tokenize_fragment(&mut self, text: &str) -> Vec<usize> {
        let mut ids = Vec::new();
        let norm = norm_keep_yo(text);
        let mut cur = String::new();
        let mut is_num = false;
        let flush = |eng: &mut Self, buf: &mut String, num: &mut bool, out: &mut Vec<usize>| {
            if !buf.is_empty() {
                if *num {
                    out.push(NUM_ID);
                } else {
                    out.extend(eng.encode_word(buf));
                }
                buf.clear();
                *num = false;
            }
        };
        for ch in norm.chars() {
            if is_ru_letter(ch) {
                if is_num { flush(self, &mut cur, &mut is_num, &mut ids); }
                cur.push(ch);
            } else if ch.is_ascii_digit() {
                if !cur.is_empty() && !is_num { flush(self, &mut cur, &mut is_num, &mut ids); }
                is_num = true;
                cur.push(ch);
            } else {
                flush(self, &mut cur, &mut is_num, &mut ids);
                if let Some(&pid) = self.punct_ids.get(&ch) {
                    ids.push(pid);
                }
            }
        }
        flush(self, &mut cur, &mut is_num, &mut ids);
        ids
    }

    pub fn tokenize_line(&mut self, text: &str) -> Vec<usize> {
        let mut ids = vec![BOS_ID];
        ids.extend(self.tokenize_fragment(text));
        let max_keep = self.model.max_seq.saturating_sub(8);
        if ids.len() > max_keep {
            let mut trimmed = vec![BOS_ID];
            trimmed.extend_from_slice(&ids[ids.len() - (max_keep - 1)..]);
            trimmed
        } else {
            ids
        }
    }

    pub fn score_candidates(&mut self, prefix_before: &str, words: &[String]) -> Vec<f32> {
        if words.is_empty() { return Vec::new(); }
        let p_ids = self.tokenize_line(prefix_before);
        let base_pos = p_ids.len();
        let limit = self.model.max_seq.saturating_sub(base_pos + 1);
        let cand_ids: Vec<Vec<usize>> = words.iter().map(|w| self.tokenize_fragment(w)).collect();
        self.model.forward_prefix(&p_ids, true);

        let mut scores = vec![-25.0f32; words.len()];
        let mut order: Vec<usize> = (0..words.len()).collect();
        order.sort_unstable_by(|&a, &b| cand_ids[a].cmp(&cand_ids[b]));

        let vlen = self.model.logits.len();
        if self.dist_buf.is_empty() {
            self.dist_buf.push(vec![0.0f32; vlen]);
        }
        let mut path: Vec<usize> = Vec::new();
        let mut lp = vec![0.0f32];
        log_softmax(&self.model.logits, &mut self.dist_buf[0]);

        for i in order {
            let ids = &cand_ids[i];
            if ids.is_empty() || ids.len() > limit { continue; }
            let common = path.iter().zip(ids.iter()).take_while(|(a, b)| a == b).count();
            lp.truncate(common + 1);
            for (j, &tid) in ids.iter().enumerate().skip(common) {
                lp.push(lp[j] + self.dist_buf[j][tid]);
                if j + 1 < ids.len() {
                    self.model.step_token(tid, base_pos + j, true);
                    if self.dist_buf.len() == j + 1 { self.dist_buf.push(vec![0.0f32; vlen]); }
                    log_softmax(&self.model.logits, &mut self.dist_buf[j + 1]);
                }
            }
            scores[i] = lp[ids.len()];
            path.clear();
            path.extend_from_slice(&ids[..ids.len().saturating_sub(1)]);
        }
        scores
    }

    pub fn score_single_next(&mut self, prefix_before: &str, word: &str) -> Option<f32> {
        let w = word.to_string();
        let s = self.score_candidates(prefix_before, &[w]);
        s.first().copied().filter(|&v| v > -24.0)
    }

    fn top2_eow_word(&self) -> (usize, f32, f32) {
        let logits = &self.model.logits;
        let mut m = f32::NEG_INFINITY;
        for &v in logits { if v > m { m = v; } }
        let mut sum_e = 0.0f32;
        for &v in logits { sum_e += (v - m).exp(); }
        let (mut best_i, mut best_v, mut second_v) = (0usize, f32::NEG_INFINITY, f32::NEG_INFINITY);
        for i in 4..logits.len() {
            if self.eow_word_mask[i] {
                let v = logits[i];
                if v > best_v { second_v = best_v; best_v = v; best_i = i; }
                else if v > second_v { second_v = v; }
            }
        }
        let p1 = if best_i >= 4 { (best_v - m).exp() / sum_e } else { 0.0 };
        let p2 = if second_v > f32::NEG_INFINITY { (second_v - m).exp() / sum_e } else { 0.0 };
        (best_i, p1, p2)
    }

    pub fn predict_next(&mut self, line: &str, eyo: bool, multi_word: bool) -> (String, f32) {
        if line.trim().is_empty() { return (String::new(), 0.0); }
        let p_ids = self.tokenize_line(line);
        if p_ids.len() < 2 { return (String::new(), 0.0); }
        let n_pos = p_ids.len();
        self.model.forward_prefix(&p_ids, true);
        let (id1, p1, p1_2) = self.top2_eow_word();
        let strong1 = p1 >= 0.42 || (p1 >= 0.25 && p1 >= p1_2 * 2.5);
        if id1 < 4 || !strong1 { return (String::new(), 0.0); }
        let bare1 = self.vocab[id1].trim_end_matches(EOW);
        let mut out = if eyo { bare1.to_string() } else { norm_ru(bare1) };

        let max_seq = self.model.max_seq;
        if multi_word && n_pos < max_seq - 2 {
            self.model.step_token(id1, n_pos, true);
            let (id2, p2, p2_2) = self.top2_eow_word();
            let strong2 = p2 >= 0.45 || (p2 >= 0.28 && p2 >= p2_2 * 2.5);
            if id2 >= 4 && id2 != id1 && strong2 {
                let bare2 = self.vocab[id2].trim_end_matches(EOW);
                out.push(' ');
                out.push_str(&if eyo { bare2.to_string() } else { norm_ru(bare2) });
                if n_pos + 1 < max_seq - 1 {
                    self.model.step_token(id2, n_pos + 1, true);
                    let (id3, p3, p3_2) = self.top2_eow_word();
                    let strong3 = p3 >= 0.48 || (p3 >= 0.30 && p3 >= p3_2 * 2.5);
                    if id3 >= 4 && id3 != id2 && strong3 {
                        let bare3 = self.vocab[id3].trim_end_matches(EOW);
                        out.push(' ');
                        out.push_str(&if eyo { bare3.to_string() } else { norm_ru(bare3) });
                    }
                }
            }
        }
        (out, p1)
    }

    pub fn complete_prefix(&mut self, prefix_before: &str, wlow: &str, eyo: bool) -> (String, f32) {
        let Some(cand_ids) = self.prefix_words.get(&fnv64(wlow)).cloned() else { return (String::new(), 0.0); };
        let p_ids = self.tokenize_line(prefix_before);
        if p_ids.is_empty() { return (String::new(), 0.0); }
        self.model.forward_prefix(&p_ids, false);
        let mut pool: Vec<usize> = cand_ids.into_iter().map(|x| x as usize).collect();
        let exact_tok = format!("{}{}", wlow, EOW);
        if let Some(&ex) = self.tok2id.get(&exact_tok) {
            if ex >= 4 { pool.push(ex); }
        }
        let h = self.model.final_norm_into_h().to_vec();
        let mut sub_l = Vec::with_capacity(pool.len());
        let mut m = f32::NEG_INFINITY;
        for &tid in &pool {
            let lg = self.model.tok.dot_row_f32(tid, &h);
            if lg > m { m = lg; }
            sub_l.push(lg);
        }
        let mut sum_e = 0.0f32;
        for &lg in &sub_l { sum_e += (lg - m).exp(); }
        let (mut best_tid, mut best_p) = (pool[0], 0.0f32);
        for (idx, &tid) in pool.iter().enumerate() {
            let pr = (sub_l[idx] - m).exp() / sum_e;
            if pr > best_p { best_p = pr; best_tid = tid; }
        }
        let best_w = self.vocab[best_tid].trim_end_matches(EOW);
        let best_norm = norm_ru(best_w);
        if best_norm == wlow || best_norm.len() <= wlow.len() { return (String::new(), 0.0); }
        let chosen = if eyo { best_w } else { best_norm.as_str() };
        let suf: String = chosen.chars().skip(wlow.chars().count()).collect();
        let suf_chars = suf.chars().count();
        if suf_chars < 2 { return (String::new(), 0.0); }
        let ev = best_p * ((suf_chars - 1) as f32) - (1.0 - best_p) * 0.9;
        if best_p >= 0.56 && ev > 0.25 {
            return (suf, best_p);
        }
        (String::new(), 0.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bpe_shared_stem_matches_separate() {
        let p = std::path::Path::new("../../engine/ru_phrase_pro.bin");
        if !p.exists() { return; }
        let raw = std::fs::read(p).unwrap();
        let mut bp = BpePhrase::load_bytes(&raw).expect("load NRP2");
        let words = ["менеджер", "менеджеру", "менеджеры", "менеджером", "фанатиков", "фанатики", "как дела"]
            .map(String::from);
        for prefix in ["", "он сказал ", "секта для "] {
            let batch = bp.score_candidates(prefix, &words);
            for (i, w) in words.iter().enumerate() {
                let mut fresh = BpePhrase::load_bytes(&raw).unwrap();
                let single = fresh.score_candidates(prefix, std::slice::from_ref(w));
                assert!((batch[i] - single[0]).abs() < 1e-4, "{prefix} + {w}: {} vs {}", batch[i], single[0]);
            }
        }
    }
}
