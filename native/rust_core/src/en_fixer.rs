//! 100% Original Native Rust English Engine (EnCore v1 SwiGLU+RoPE + QWERTY physics typo fixer).
//! Zero Node.js, zero third-party binaries. Works identically on Windows AVX-512 DLL and WebAssembly!
use std::collections::HashMap;
#[cfg(not(target_arch = "wasm32"))]
use std::fs;
#[cfg(not(target_arch = "wasm32"))]
use std::path::Path;

use crate::compact::{FlatIndex, FlatMapU32, FlatSetU64, FlatWords};
use crate::fixer::{fnv64};
use crate::transformer::{log_softmax, Transformer};

const EN_ALPHA: [char; 26] = [
    'a','b','c','d','e','f','g','h','i','j','k','l','m',
    'n','o','p','q','r','s','t','u','v','w','x','y','z',
];

const QWERTY: [&str; 3] = ["qwertyuiop", "asdfghjkl", "zxcvbnm"];

fn build_qwerty_adj() -> HashMap<char, Vec<char>> {
    let mut pos: HashMap<char, (f32, f32)> = HashMap::new();
    let row_off = [0.0f32, 0.35, 0.85];
    for (r, row) in QWERTY.iter().enumerate() {
        for (c, ch) in row.chars().enumerate() {
            pos.insert(ch, (r as f32, c as f32 + row_off[r]));
        }
    }
    let mut out: HashMap<char, Vec<char>> = HashMap::new();
    for (&a, &(ra, ca)) in &pos {
        let mut nb = Vec::new();
        for (&b, &(rb, cb)) in &pos {
            if a != b && ((ra - rb).powi(2) + (ca - cb).powi(2)).sqrt() <= 1.38 {
                nb.push(b);
            }
        }
        out.insert(a, nb);
    }
    out
}

pub fn is_en_word(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|b| b.is_ascii_lowercase())
}

fn dl2(a: &[char], b: &[char]) -> usize {
    let (n, m) = (a.len(), b.len());
    if n.abs_diff(m) > 2 { return 3; }
    let mut prev2 = vec![0usize; m + 1];
    let mut prev1: Vec<usize> = (0..=m).collect();
    let mut cur = vec![0usize; m + 1];
    for i in 1..=n {
        cur[0] = i;
        for j in 1..=m {
            let cost = if a[i - 1] == b[j - 1] { 0 } else { 1 };
            let mut v = (prev1[j] + 1).min(cur[j - 1] + 1).min(prev1[j - 1] + cost);
            if i > 1 && j > 1 && a[i - 1] == b[j - 2] && a[i - 2] == b[j - 1] {
                v = v.min(prev2[j - 2] + 1);
            }
            cur[j] = v;
        }
        std::mem::swap(&mut prev2, &mut prev1);
        std::mem::swap(&mut prev1, &mut cur);
    }
    prev1[m]
}

pub struct EnEngine {
    pub words: FlatWords,
    pub freq: FlatMapU32,
    pub dict_words: FlatSetU64,
    pub valid_prefixes: FlatSetU64,
    pub del1: FlatIndex,
    pub adj: HashMap<char, Vec<char>>,
    pub core: Option<Transformer>,
    pub c2i: HashMap<char, usize>,
    pub i2c: Vec<char>,
    pub end_ids: Vec<usize>,
}

impl EnEngine {
    pub fn empty() -> Self {
        Self {
            words: FlatWords::default(), freq: FlatMapU32::default(), dict_words: FlatSetU64::default(),
            valid_prefixes: FlatSetU64::default(), del1: FlatIndex::default(), adj: build_qwerty_adj(),
            core: None, c2i: HashMap::new(), i2c: Vec::new(), end_ids: Vec::new(),
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub fn load(eng_dir: &Path) -> Self {
        let mut e = Self::empty();
        if let Ok(raw) = fs::read(eng_dir.join("en_dict_nat.bin")) { e.load_dict_bytes(&raw); }
        if let Ok(raw) = fs::read(eng_dir.join("en_core_nat.bin")) { e.load_core_bytes(&raw); }
        e
    }

    pub fn load_dict_bytes(&mut self, raw: &[u8]) {
        if raw.len() < 8 || &raw[0..4] != b"NRD1" { return; }
        let n = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as usize;
        let mut words = FlatWords::with_capacity(n, raw.len().saturating_sub(n * 5));
        let mut freq_pairs: Vec<(u64, u32)> = Vec::with_capacity(n);
        let mut dict_v: Vec<u64> = Vec::with_capacity(n);
        let mut pref_v: Vec<u64> = Vec::with_capacity(120000);
        let mut del1_pairs: Vec<(u64, u32)> = Vec::with_capacity(200000);
        let mut p = 8usize;
        let mut tmp = String::with_capacity(32);
        for _ in 0..n {
            if p + 5 > raw.len() { break; }
            let wlen = raw[p] as usize;
            let cnt = u32::from_le_bytes(raw[p + 1..p + 5].try_into().unwrap());
            p += 5;
            if p + wlen > raw.len() { break; }
            if let Ok(w) = std::str::from_utf8(&raw[p..p + wlen]) {
                let wid = words.len() as u32;
                let wh = fnv64(w);
                words.push(w);
                freq_pairs.push((wh, cnt));
                dict_v.push(wh);
                if words.len() <= 30000 {
                    let b = w.as_bytes();
                    for k in 2..b.len().min(10) {
                        if let Ok(pr) = std::str::from_utf8(&b[..k]) {
                            pref_v.push(fnv64(pr));
                        }
                    }
                    if b.len() >= 4 && words.len() <= 28000 {
                        for i in 0..b.len() {
                            tmp.clear();
                            tmp.push_str(&w[..i]);
                            tmp.push_str(&w[i + 1..]);
                            del1_pairs.push((fnv64(&tmp), wid));
                        }
                    }
                }
            }
            p += wlen;
        }
        words.shrink_to_fit();
        self.words = words;
        self.freq = FlatMapU32::from_pairs(freq_pairs);
        self.dict_words = FlatSetU64::from_vec(dict_v);
        self.valid_prefixes = FlatSetU64::from_vec(pref_v);
        self.del1 = FlatIndex::from_pairs(del1_pairs, usize::MAX);
    }

    pub fn load_core_bytes(&mut self, raw: &[u8]) {
        if let Some(mut t) = Transformer::load(raw, b"NRC2") {
            self.c2i.clear();
            self.i2c.clear();
            self.i2c.push('\0');
            for (idx, ch) in t.vocab_raw.chars().enumerate() {
                self.c2i.insert(ch, idx + 1);
                self.i2c.push(ch);
            }
            self.end_ids.clear();
            for ch in [' ', '.', ',', '!', '?', ';', ':', '\n'] {
                if let Some(&id) = self.c2i.get(&ch) { self.end_ids.push(id); }
            }
            t.vocab_raw = String::new();
            self.core = Some(t);
        }
    }

    #[inline]
    pub fn is_valid(&self, w: &str) -> bool {
        self.dict_words.contains(&fnv64(w))
    }

    #[inline]
    pub fn raw_freq(&self, w: &str) -> u32 {
        self.freq.get(&fnv64(w)).unwrap_or(0)
    }

    fn core_feed(&mut self, text: &str) -> usize {
        let Some(ref mut c) = self.core else { return 0; };
        let low = text.to_lowercase();
        let chars: Vec<char> = low.chars().collect();
        let keep = c.max_seq.saturating_sub(16);
        let slice = if chars.len() > keep { &chars[chars.len() - keep..] } else { &chars[..] };
        let mut ids = Vec::with_capacity(slice.len() + 1);
        ids.push(0usize);
        for &ch in slice {
            if let Some(&tid) = self.c2i.get(&ch) { ids.push(tid); }
        }
        let last = ids.len() - 1;
        for (p, &tid) in ids.iter().enumerate() {
            c.step_token(tid, p, p == last);
        }
        ids.len()
    }

    fn score_candidates(&mut self, prefix_before: &str, words: &[String]) -> Vec<f32> {
        if self.core.is_none() { return vec![-99.0; words.len()]; }
        let base_pos = self.core_feed(prefix_before);
        let base_logits = self.core.as_ref().unwrap().logits.clone();
        let mut lsm = vec![0.0f32; base_logits.len()];
        let max_seq = self.core.as_ref().unwrap().max_seq;
        let mut out = Vec::with_capacity(words.len());
        for w in words {
            let mut pos = base_pos;
            let mut cur = base_logits.clone();
            let mut lp = 0.0f32;
            let mut ok = true;
            for ch in w.chars().chain(std::iter::once(' ')) {
                let Some(&tid) = self.c2i.get(&ch) else { ok = false; break; };
                log_softmax(&cur, &mut lsm);
                lp += lsm[tid];
                let c = self.core.as_mut().unwrap();
                c.step_token(tid, pos, true);
                cur.copy_from_slice(&c.logits);
                pos += 1;
                if pos >= max_seq - 1 { break; }
            }
            out.push(if ok { lp } else { -99.0 });
        }
        out
    }

    pub fn complete_word(&mut self, line: &str, wlow: &str) -> (String, f32, Vec<(char, i32)>) {
        if self.core.is_none() { return (String::new(), 0.0, Vec::new()); }
        let base_pos = self.core_feed(line);
        let root_logits = self.core.as_ref().unwrap().logits.clone();
        let mut lsm = vec![0.0f32; root_logits.len()];
        log_softmax(&root_logits, &mut lsm);
        let mut probs: Vec<(usize, f32)> = (1..27.min(lsm.len())).map(|i| (i, lsm[i].exp())).collect();
        probs.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let top3: Vec<(char, i32)> = probs.iter().take(3).map(|&(i, p)| (self.i2c[i], (p * 100.0).round() as i32)).collect();

        if wlow.len() < 2 || !is_en_word(wlow) {
            return (String::new(), 0.0, top3);
        }

        let mut best_suf = String::new();
        let mut best_score = -1e9f32;
        let mut best_prob = 0.0f32;
        let max_seq = self.core.as_ref().unwrap().max_seq;

        fn dfs(
            eng: &mut EnEngine, cur_w: &str, suf: &str, lp: f32, pos: usize, logits: &[f32], depth: usize, max_seq: usize,
            best_suf: &mut String, best_score: &mut f32, best_prob: &mut f32,
        ) {
            let mut lsm = vec![0.0f32; logits.len()];
            log_softmax(logits, &mut lsm);
            if suf.len() >= 2 && eng.dict_words.contains(&fnv64(cur_w)) {
                let mut probs_end = 0.0f32;
                for &eid in &eng.end_ids { if eid < lsm.len() { probs_end += lsm[eid].exp(); } }
                let p_end = lp.exp() * probs_end;
                let ev = p_end * ((suf.len() - 1) as f32) - (1.0 - p_end) * 0.85;
                if ev > 0.22 && p_end >= 0.44 && ev > *best_score {
                    *best_score = ev;
                    best_suf.clear(); best_suf.push_str(suf);
                    *best_prob = p_end;
                }
            }
            if depth >= 10 || pos >= max_seq - 1 { return; }
            let branch_k = if depth == 0 { 3 } else if depth <= 2 { 2 } else { 1 };
            let mut cands: Vec<(usize, f32)> = (1..27.min(lsm.len())).map(|i| (i, lsm[i])).collect();
            cands.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            let snap = if branch_k > 1 { Some(eng.core.as_ref().unwrap().snap_pos(pos)) } else { None };
            for &(tid, clp) in cands.iter().take(branch_k) {
                let ch = eng.i2c[tid];
                let mut nw = String::with_capacity(cur_w.len() + 1);
                nw.push_str(cur_w); nw.push(ch);
                if !eng.valid_prefixes.contains(&fnv64(&nw)) && !eng.dict_words.contains(&fnv64(&nw)) { continue; }
                let nlp = lp + clp;
                if nlp < -2.4 { continue; }
                let c = eng.core.as_mut().unwrap();
                c.step_token(tid, pos, true);
                let next_logits = c.logits.clone();
                let mut nsuf = String::with_capacity(suf.len() + 1);
                nsuf.push_str(suf); nsuf.push(ch);
                dfs(eng, &nw, &nsuf, nlp, pos + 1, &next_logits, depth + 1, max_seq, best_suf, best_score, best_prob);
                if let Some(ref sp) = snap { eng.core.as_mut().unwrap().restore_pos(pos, sp); }
            }
        }
        dfs(self, wlow, "", 0.0, base_pos, &root_logits, 0, max_seq, &mut best_suf, &mut best_score, &mut best_prob);
        (best_suf, best_prob, top3)
    }

    pub fn find_fix(&mut self, prefix_before: &str, word: &str) -> Option<(String, i32)> {
        let low = word.to_lowercase();
        if low.len() < 3 || !is_en_word(&low) || self.is_valid(&low) { return None; }
        // Fast classic English typo map
        if let Some(det) = match low.as_str() {
            "teh" => Some("the"), "adn" => Some("and"), "taht" => Some("that"), "wiht" => Some("with"),
            "recieve" => Some("receive"), "seperate" => Some("separate"), "definately" => Some("definitely"),
            "occured" => Some("occurred"), "wierd" => Some("weird"), "becuase" => Some("because"),
            "untill" => Some("until"), "tommorow" => Some("tomorrow"), "tomorow" => Some("tomorrow"),
            _ => None,
        } {
            return Some((det.to_string(), 99));
        }
        if low.len() < 4 { return None; }
        let chars: Vec<char> = low.chars().collect();
        let n = chars.len();
        let mut cands: HashMap<String, (f32, u32)> = HashMap::new();
        let is_adj = |a: char, b: char| self.adj.get(&a).map_or(false, |v| v.contains(&b));
        let add = |map: &mut HashMap<String, (f32, u32)>, k: String, eb: f32, fr: u32| {
            match map.get_mut(&k) {
                Some(p) => { if eb > p.0 { *p = (eb, fr); } }
                None => { map.insert(k, (eb, fr)); }
            }
        };
        // 1. Transpositions
        for i in 0..n - 1 {
            if chars[i] == chars[i + 1] { continue; }
            let mut s = chars.clone(); s.swap(i, i + 1);
            let w: String = s.into_iter().collect();
            if self.is_valid(&w) { let fr = self.raw_freq(&w); add(&mut cands, w, 2.4, fr); }
        }
        // 2. Deletions (dup / fat-finger / other)
        for i in 0..n {
            let w: String = chars[..i].iter().chain(&chars[i + 1..]).collect();
            if w.len() >= 3 && self.is_valid(&w) {
                let dup = (i > 0 && chars[i] == chars[i - 1]) || (i + 1 < n && chars[i] == chars[i + 1]);
                let fat = (i > 0 && is_adj(chars[i], chars[i - 1])) || (i + 1 < n && is_adj(chars[i], chars[i + 1]));
                let eb = if dup { 2.6 } else if fat { 1.4 } else { 0.2 };
                let fr = self.raw_freq(&w);
                add(&mut cands, w, eb, fr);
            }
        }
        // 3. Adjacent QWERTY substitutions
        for i in 0..n {
            if let Some(adjs) = self.adj.get(&chars[i]) {
                for &ac in adjs {
                    let mut s = chars.clone(); s[i] = ac;
                    let w: String = s.into_iter().collect();
                    if self.is_valid(&w) { let fr = self.raw_freq(&w); add(&mut cands, w, 1.7, fr); }
                }
            }
        }
        // 4. Single-letter insertions
        for i in 0..=n {
            for &ch in &EN_ALPHA {
                let mut w = String::with_capacity(n + 1);
                for &c in &chars[..i] { w.push(c); }
                w.push(ch);
                for &c in &chars[i..] { w.push(c); }
                if self.is_valid(&w) { let fr = self.raw_freq(&w); add(&mut cands, w, 1.4, fr); }
            }
        }
        // 5. SymSpell-1 non-adjacent sub & D2 fallback
        if cands.is_empty() && n >= 5 {
            for i in 0..n {
                let d1: String = chars[..i].iter().chain(&chars[i + 1..]).collect();
                if let Some(list) = self.del1.get(&fnv64(&d1)) {
                    for &wid in list {
                        let cand = &self.words[wid as usize];
                        let cc: Vec<char> = cand.chars().collect();
                        let d = dl2(&chars, &cc);
                        if d <= 2 { let fr = self.raw_freq(cand); add(&mut cands, cand.to_string(), if d == 1 { 0.5 } else { -0.8 }, fr); }
                    }
                }
            }
        }
        if cands.is_empty() { return None; }
        let mut pool: Vec<(String, f32, u32)> = cands.into_iter().map(|(k, (eb, fr))| (k, eb, fr)).collect();
        pool.sort_by(|a, b| (b.1 * 3.0 + (b.2.max(1) as f32).ln()).partial_cmp(&(a.1 * 3.0 + (a.2.max(1) as f32).ln())).unwrap_or(std::cmp::Ordering::Equal));
        pool.truncate(6);
        let solo_ok = |w: &str, eb: f32, fr: u32| -> bool {
            if w.len() <= 3 && eb < 2.2 { return fr >= 2500; }
            if eb < 0.35 { return fr >= 600; }
            fr >= 200
        };
        if pool.len() == 1 {
            return if solo_ok(&pool[0].0, pool[0].1, pool[0].2) { Some((pool[0].0.clone(), 98)) } else { None };
        }
        let ws: Vec<String> = pool.iter().map(|x| x.0.clone()).collect();
        let lms = self.score_candidates(prefix_before, &ws);
        let mut scored: Vec<(String, f32, f32, u32)> = pool.iter().enumerate()
            .filter(|(_, x)| !(x.0.len() <= 3 && x.1 < 2.2 && x.2 < 2500) && x.2 >= 80)
            .map(|(i, (w, eb, fr))| (w.clone(), lms[i] + eb + 0.12 * ((*fr).max(1) as f32).ln(), *eb, *fr))
            .collect();
        if scored.is_empty() { return None; }
        scored.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        if scored.len() == 1 {
            return if solo_ok(&scored[0].0, scored[0].2, scored[0].3) { Some((scored[0].0.clone(), 98)) } else { None };
        }
        let m = scored[0].1;
        let exps: Vec<f32> = scored.iter().map(|x| (x.1 - m).max(-20.0).exp()).collect();
        let post = exps[0] / exps.iter().sum::<f32>();
        let min_p = if scored[0].2 < 0.35 { 0.78 } else { 0.62 };
        if post >= min_p { Some((scored[0].0.clone(), (post * 100.0).round().min(99.0) as i32)) } else { None }
    }

    #[allow(dead_code)]
    pub fn inspect_next_json(&mut self, line: &str) -> String {
        let mut cj = String::from("[");
        let mut entropy = 0.0f32;
        if self.core.is_some() {
            self.core_feed(line);
            let logits = self.core.as_ref().unwrap().logits.clone();
            let mut lsm = vec![0.0f32; logits.len()];
            log_softmax(&logits, &mut lsm);
            let mut probs: Vec<(char, f32)> = Vec::new();
            for i in 1..logits.len() {
                let p = lsm[i].exp();
                if p > 1e-6 { entropy -= p * p.log2(); }
                let ch = self.i2c[i];
                if ch.is_ascii_lowercase() || ch == ' ' { probs.push((ch, p)); }
            }
            probs.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            for (idx, (ch, p)) in probs.iter().enumerate() {
                if idx > 0 { cj.push(','); }
                cj.push_str(&format!("[\"{}\",{:.4}]", ch, p));
            }
        }
        cj.push(']');
        format!("{{\"entropy\":{:.3},\"chars\":{},\"words\":[],\"tokens\":[]}}", entropy, cj)
    }
}
