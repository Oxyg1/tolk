//! Native Rust Russian Engine: 1.46M binary valid-hash lookup, Edit-Distance-1/2
//! keyboard-physics typo fixer, contextual -тся/-ться, dual-scale RuCore+RuPhrase
//! autocomplete, and INT8 Enter Guard.
use std::collections::{HashMap, HashSet};
#[cfg(not(target_arch = "wasm32"))]
use std::fs;
#[cfg(not(target_arch = "wasm32"))]
use std::path::Path;

use crate::compact::{FlatIndex, FlatIndexU16, FlatMapU32, FlatSetU64, FlatWords};
use crate::en_fixer::EnEngine;
use crate::transformer::{log_softmax, Transformer};

pub const RU_ALPHA: [char; 32] = [
    'а','б','в','г','д','е','ж','з','и','й','к','л','м','н','о','п',
    'р','с','т','у','ф','х','ц','ч','ш','щ','ъ','ы','ь','э','ю','я',
];

const YCUKEN: [&str; 3] = ["йцукенгшщзхъ", "фывапролджэ", "ячсмитьбю"];

#[inline]
pub fn fnv64(s: &str) -> u64 {
    let mut h: u64 = 14695981039346656037;
    for &b in s.as_bytes() {
        h ^= b as u64;
        h = h.wrapping_mul(1099511628211);
    }
    h
}

#[inline]
fn fnv32(s: &str, dim: usize) -> usize {
    let mut h: u32 = 2166136261;
    for &b in s.as_bytes() {
        h ^= b as u32;
        h = h.wrapping_mul(16777619);
    }
    (h as usize) % dim
}

pub fn norm_ru(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        for lc in c.to_lowercase() {
            out.push(if lc == 'ё' { 'е' } else { lc });
        }
    }
    out
}

#[inline]
pub fn is_ru_letter(c: char) -> bool {
    ('\u{0430}'..='\u{044F}').contains(&c) || c == 'ё'
}

pub fn is_ru_word(s: &str) -> bool {
    let mut cnt = 0;
    for c in s.chars() {
        if !is_ru_letter(c) { return false; }
        cnt += 1;
    }
    cnt >= 2
}

pub fn jcuken_pos(ch: char) -> Option<(f32, f32)> {
    const STAGGER: [f32; 3] = [0.0, 0.25, 0.75];
    for (r, row) in YCUKEN.iter().enumerate() {
        for (c, k) in row.chars().enumerate() {
            if k == ch {
                return Some((c as f32 + STAGGER[r], r as f32));
            }
        }
    }
    None
}

pub fn kb_dist(a: char, b: char) -> f32 {
    if a == b { return 0.0; }
    match (jcuken_pos(a), jcuken_pos(b)) {
        (Some((x1, y1)), Some((x2, y2))) => ((x1 - x2).powi(2) + (y1 - y2).powi(2)).sqrt(),
        _ => 4.0,
    }
}

pub fn is_phonetic_pair(a: char, b: char) -> bool {
    matches!(
        (a, b),
        ('ф', 'в') | ('в', 'ф') | ('б', 'п') | ('п', 'б')
        | ('д', 'т') | ('т', 'д') | ('г', 'к') | ('к', 'г')
        | ('з', 'с') | ('с', 'з') | ('ж', 'ш') | ('ш', 'ж')
        | ('о', 'а') | ('а', 'о') | ('е', 'и') | ('и', 'е')
        | ('и', 'ы') | ('ы', 'и')
    )
}

fn build_adj() -> HashMap<char, Vec<char>> {
    let mut pos: Vec<(char, i32, i32)> = Vec::new();
    for (r, row) in YCUKEN.iter().enumerate() {
        for (c, ch) in row.chars().enumerate() {
            pos.push((ch, r as i32, c as i32));
        }
    }
    let mut map: HashMap<char, Vec<char>> = HashMap::new();
    for &(ch, r, c) in &pos {
        let mut v = Vec::new();
        for &(o, r2, c2) in &pos {
            if o != ch && (r - r2).abs() <= 1 && (c - c2).abs() <= 1 {
                v.push(o);
            }
        }
        map.insert(ch, v);
    }
    // Add classic Russian phonetic confusion pairs (e.g. своткать -> сфоткать, приёми -> приёмы)
    for &(a, b) in &[('ф', 'в'), ('б', 'п'), ('д', 'т'), ('г', 'к'), ('з', 'с'), ('ж', 'ш'), ('о', 'а'), ('е', 'и'), ('и', 'ы')] {
        let ea = map.entry(a).or_default();
        if !ea.contains(&b) { ea.push(b); }
        let eb = map.entry(b).or_default();
        if !eb.contains(&a) { eb.push(a); }
    }
    map
}

fn dl1(a: &[char], b: &[char], adj_map: &HashMap<char, Vec<char>>) -> (u8, bool) {
    let (la, lb) = (a.len(), b.len());
    if la.abs_diff(lb) > 1 { return (2, false); }
    if a == b { return (0, false); }
    if la == lb {
        let mut d1 = usize::MAX;
        let mut d2 = usize::MAX;
        for i in 0..la {
            if a[i] != b[i] {
                if d1 == usize::MAX { d1 = i; }
                else if d2 == usize::MAX { d2 = i; }
                else { return (2, false); }
            }
        }
        if d2 == usize::MAX {
            let adj = adj_map.get(&a[d1]).map_or(false, |v| v.contains(&b[d1]));
            return (1, adj);
        }
        if d2 == d1 + 1 && a[d1] == b[d2] && a[d2] == b[d1] {
            return (1, true);
        }
        return (2, false);
    }
    let (short, long) = if la < lb { (a, b) } else { (b, a) };
    let (mut i, mut j, mut skip) = (0, 0, false);
    while i < short.len() && j < long.len() {
        if short[i] == long[j] { i += 1; j += 1; }
        else if !skip { skip = true; j += 1; }
        else { return (2, false); }
    }
    (1, true)
}

fn dl2(a: &[char], b: &[char]) -> u8 {
    let (la, lb) = (a.len(), b.len());
    if la.abs_diff(lb) > 2 { return 3; }
    if a == b { return 0; }
    let mut dp = vec![vec![0u8; lb + 1]; la + 1];
    for i in 0..=la { dp[i][0] = i as u8; }
    for j in 0..=lb { dp[0][j] = j as u8; }
    for i in 1..=la {
        let mut rmin = 3u8;
        for j in 1..=lb {
            let cost = if a[i - 1] == b[j - 1] { 0 } else { 1 };
            let mut v = (dp[i - 1][j] + 1).min(dp[i][j - 1] + 1).min(dp[i - 1][j - 1] + cost);
            if i > 1 && j > 1 && a[i - 1] == b[j - 2] && a[i - 2] == b[j - 1] {
                v = v.min(dp[i - 2][j - 2] + 1);
            }
            dp[i][j] = v;
            if v < rmin { rmin = v; }
        }
        if rmin > 2 { return 3; }
    }
    dp[la][lb]
}


pub struct RuGuard {
    pub dim: usize,
    pub w: Vec<i8>,
    pub scale: f32,
    pub bias: f32,
    pub threshold: f32,
}

impl RuGuard {
    pub fn load_bytes(raw: &[u8]) -> Option<Self> {
        if raw.len() < 20 || &raw[0..4] != b"MSRG" { return None; }
        let dim = u32::from_le_bytes(raw[4..8].try_into().ok()?) as usize;
        let scale = f32::from_le_bytes(raw[8..12].try_into().ok()?);
        let bias = f32::from_le_bytes(raw[12..16].try_into().ok()?);
        let threshold = f32::from_le_bytes(raw[16..20].try_into().ok()?);
        if dim == 0 || raw.len() - 20 < dim { return None; }
        let w = raw[20..20 + dim].iter().map(|&b| b as i8).collect();
        Some(Self { dim, w, scale, bias, threshold })
    }

    #[cfg(not(target_arch = "wasm32"))]
    #[allow(dead_code)]
    pub fn load(path: &Path) -> Option<Self> {
        let raw = fs::read(path).ok()?;
        Self::load_bytes(&raw)
    }

    pub fn score(&self, text: &str) -> f32 {
        let trimmed = text.trim();
        if trimmed.chars().count() < 5 { return 0.0; }
        let t = format!(" {} ", norm_ru(trimmed));
        let chars: Vec<char> = t.chars().collect();
        let n = chars.len();
        let mut idxs: HashSet<usize> = HashSet::new();
        let mut sbuf = String::with_capacity(16);
        for i in 0..n.saturating_sub(2) {
            sbuf.clear(); sbuf.push_str("3:");
            for k in 0..3 { sbuf.push(chars[i + k]); }
            idxs.insert(fnv32(&sbuf, self.dim));
        }
        for i in 0..n.saturating_sub(3) {
            sbuf.clear(); sbuf.push_str("4:");
            for k in 0..4 { sbuf.push(chars[i + k]); }
            idxs.insert(fnv32(&sbuf, self.dim));
        }
        for w in t.split_whitespace() {
            if w.chars().count() >= 3 {
                sbuf.clear(); sbuf.push_str("w:"); sbuf.push_str(w);
                idxs.insert(fnv32(&sbuf, self.dim));
            }
        }
        if idxs.is_empty() { return 0.0; }
        // The arbitrary iteration order of HashSet must not affect a hold.
        let sum: i32 = idxs.into_iter().map(|idx| self.w[idx] as i32).sum();
        let z = self.bias + self.scale * sum as f32;
        1.0f32 / (1.0f32 + (-z.clamp(-20.0, 20.0)).exp())
    }
}

pub fn norm_keep_yo(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        for lc in c.to_lowercase() { out.push(lc); }
    }
    out
}

pub struct RuEngine {
    pub valid_hashes: Vec<u64>,
    pub user_valid: HashSet<u64>,
    pub words: FlatWords,
    pub freq: FlatMapU32,
    pub dict_words: FlatSetU64,
    pub valid_prefixes: FlatSetU64,
    pub del1: FlatIndex,
    pub anagrams: FlatIndex,
    pub adj: HashMap<char, Vec<char>>,
    pub eyo_safe: HashMap<u64, String>,
    pub eyo_ctx: HashMap<u64, String>,
    pub eyo_enabled: bool,
    pub grammar_enabled: bool,
    pub multi_word_enabled: bool,
    pub core: Option<Transformer>,
    pub core_c2i: HashMap<char, usize>,
    pub core_i2c: Vec<char>,
    pub core_end_ids: Vec<usize>,
    pub phrase: Option<Transformer>,
    pub phrase_vocab: Vec<String>,
    pub phrase_w2i: HashMap<u64, usize>,
    pub phrase_prefix: FlatIndexU16,
    pub phrase_word_mask: Vec<bool>,
    pub phrase_pro: Option<crate::bpe::BpePhrase>,
    pub use_pro: bool,
    pub guard: Option<RuGuard>,
    pub en: EnEngine,
    pub cur_ambig: Option<crate::right_ctx::PendingAmbig>,
    pub prev_ambig: Option<crate::right_ctx::PendingAmbig>,
}

impl RuEngine {
    pub fn empty() -> Self {
        Self {
            valid_hashes: Vec::new(), user_valid: HashSet::new(), words: FlatWords::default(),
            freq: FlatMapU32::default(), dict_words: FlatSetU64::default(), valid_prefixes: FlatSetU64::default(),
            del1: FlatIndex::default(), anagrams: FlatIndex::default(), adj: build_adj(),
            eyo_safe: HashMap::new(), eyo_ctx: HashMap::new(),
            eyo_enabled: false, grammar_enabled: true, multi_word_enabled: true,
            core: None, core_c2i: HashMap::new(), core_i2c: vec!['\0'], core_end_ids: vec![0usize],
            phrase: None, phrase_vocab: Vec::new(), phrase_w2i: HashMap::new(),
            phrase_prefix: FlatIndexU16::default(), phrase_word_mask: Vec::new(),
            phrase_pro: None, use_pro: false,
            guard: None, en: EnEngine::empty(),
            cur_ambig: None, prev_ambig: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub fn load(eng_dir: &Path) -> Self {
        let mut e = Self::empty();
        if let Ok(raw) = fs::read(eng_dir.join("ru_valid_hash.bin")) { e.load_valid_bytes(&raw); }
        if let Ok(raw) = fs::read(eng_dir.join("ru_dict_nat.bin")) { e.load_dict_bytes(&raw); }
        if let Ok(raw) = fs::read(eng_dir.join("ru_core_nat.bin")) { e.load_core_bytes(&raw); }
        if let Ok(raw) = fs::read(eng_dir.join("ru_phrase_nat.bin")) { e.load_phrase_bytes(&raw); }
        if let Ok(raw) = fs::read(eng_dir.join("ru_eyo_nat.bin")) { e.load_eyo_bytes(&raw); }
        if let Ok(raw) = fs::read(eng_dir.join("ru_guard.bin")) { e.load_guard_bytes(&raw); }
        e.en = EnEngine::load(eng_dir);
        e
    }

    pub fn load_valid_bytes(&mut self, raw: &[u8]) {
        if raw.len() < 8 || &raw[0..4] != b"MSVH" { return; }
        let n = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as usize;
        self.valid_hashes.clear();
        self.valid_hashes.reserve(n);
        for chunk in raw[8..8 + n * 8].chunks_exact(8) {
            self.valid_hashes.push(u64::from_le_bytes(chunk.try_into().unwrap()));
        }
    }

    pub fn load_dict_bytes(&mut self, raw: &[u8]) {
        if raw.len() < 8 || &raw[0..4] != b"NRD1" { return; }
        let n = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as usize;
        let mut words = FlatWords::with_capacity(n, raw.len().saturating_sub(n * 5));
        let mut freq_pairs: Vec<(u64, u32)> = Vec::with_capacity(n);
        let mut dict_v: Vec<u64> = Vec::with_capacity(65000.min(n));
        let mut pref_v: Vec<u64> = Vec::with_capacity(260000);
        #[cfg(not(target_arch = "wasm32"))]
        let (del1_cap, del1_bkt) = (220000usize, 14usize);
        #[cfg(target_arch = "wasm32")]
        let (del1_cap, del1_bkt) = (65000usize, 12usize);
        let mut del1_pairs: Vec<(u64, u32)> = Vec::with_capacity(del1_cap.min(n) * 8);
        let mut p = 8usize;
        let mut tmp = String::with_capacity(64);
        let mut chars: Vec<char> = Vec::with_capacity(32);
        for idx in 0..n {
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
                chars.clear();
                chars.extend(w.chars());
                if idx < 65000 {
                    dict_v.push(wh);
                    tmp.clear();
                    for &c in &chars[..chars.len().saturating_sub(1)] {
                        tmp.push(c);
                        pref_v.push(fnv64(&tmp));
                    }
                }
                if idx < del1_cap && chars.len() >= 3 {
                    for i in 0..chars.len() {
                        tmp.clear();
                        for (k, &c) in chars.iter().enumerate() { if k != i { tmp.push(c); } }
                        del1_pairs.push((fnv64(&tmp), wid));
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
        self.del1 = FlatIndex::from_pairs(del1_pairs, del1_bkt);

        let mut ana_pairs: Vec<(u64, u32)> = Vec::with_capacity(self.words.len());
        for wid in 0..self.words.len() {
            chars.clear();
            chars.extend(self.words[wid].chars());
            if chars.len() >= 4 {
                chars.sort_unstable();
                tmp.clear();
                for &c in &chars { tmp.push(c); }
                ana_pairs.push((fnv64(&tmp), wid as u32));
            }
        }
        self.anagrams = FlatIndex::from_pairs(ana_pairs, 6);
    }

    pub fn load_core_bytes(&mut self, raw: &[u8]) {
        if let Some(mut c) = Transformer::load(raw, b"NRC2") {
            self.core_c2i.clear();
            self.core_i2c = vec!['\0'];
            self.core_end_ids = vec![0usize];
            for (idx, ch) in c.vocab_raw.chars().enumerate() {
                self.core_c2i.insert(ch, idx + 1);
                self.core_i2c.push(ch);
            }
            for ch in " .,!?;:)-\"'".chars() {
                if let Some(&tid) = self.core_c2i.get(&ch) { self.core_end_ids.push(tid); }
            }
            c.vocab_raw = String::new();
            self.core = Some(c);
        }
    }

    pub fn load_phrase_bytes(&mut self, raw: &[u8]) {
        if let Some(mut p) = Transformer::load(raw, b"NRP1") {
            self.phrase_vocab = p.vocab_raw.split('\n').map(|s| s.to_string()).collect();
            p.vocab_raw = String::new();
            self.phrase_w2i.clear();
            self.phrase_word_mask = vec![false; self.phrase_vocab.len()];
            let mut pref_pairs: Vec<(u64, u16)> = Vec::with_capacity(self.phrase_vocab.len() * 5);
            let mut pref = String::with_capacity(32);
            for (tid, w) in self.phrase_vocab.iter().enumerate() {
                self.phrase_w2i.insert(fnv64(w), tid);
                let nw = norm_ru(w);
                if nw != *w { self.phrase_w2i.entry(fnv64(&nw)).or_insert(tid); }
                if tid >= 4 && is_ru_word(w) {
                    self.phrase_word_mask[tid] = true;
                    let chars: Vec<char> = nw.chars().collect();
                    let lim = chars.len().min(11);
                    pref.clear();
                    for k in 0..lim {
                        pref.push(chars[k]);
                        if k >= 1 && k + 1 < chars.len() {
                            pref_pairs.push((fnv64(&pref), tid as u16));
                        }
                    }
                }
            }
            self.phrase_prefix = FlatIndexU16::from_pairs(pref_pairs);
            self.phrase = Some(p);
        }
    }

    #[allow(dead_code)]
    pub fn load_pro_bytes(&mut self, raw: &[u8]) -> bool {
        if let Some(mut bp) = crate::bpe::BpePhrase::load_bytes(raw) {
            if !self.valid_hashes.is_empty() || !self.dict_words.is_empty() {
                bp.filter_valid_words(|w| self.is_valid(w), |w| self.raw_freq(w));
            }
            self.phrase_pro = Some(bp);
            return true;
        }
        false
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub fn load_pro_file(&mut self, path: &Path) -> bool {
        if let Ok(raw) = fs::read(path) {
            return self.load_pro_bytes(&raw);
        }
        false
    }

    pub fn load_eyo_bytes(&mut self, raw: &[u8]) {
        if raw.len() < 12 || &raw[0..4] != b"NRYO" { return; }
        let n_safe = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as usize;
        let n_ctx = u32::from_le_bytes(raw[8..12].try_into().unwrap()) as usize;
        let mut p = 12usize;
        let read_pair = |pos: &mut usize| -> Option<(String, String)> {
            if *pos + 2 > raw.len() { return None; }
            let kl = raw[*pos] as usize;
            let vl = raw[*pos + 1] as usize;
            *pos += 2;
            if *pos + kl + vl > raw.len() { return None; }
            let ks = std::str::from_utf8(&raw[*pos..*pos + kl]).ok()?.to_string();
            let vs = std::str::from_utf8(&raw[*pos + kl..*pos + kl + vl]).ok()?.to_string();
            *pos += kl + vl;
            Some((ks, vs))
        };
        for _ in 0..n_safe {
            if let Some((k, v)) = read_pair(&mut p) { self.eyo_safe.insert(fnv64(&k), v); }
        }
        for _ in 0..n_ctx {
            if let Some((k, v)) = read_pair(&mut p) { self.eyo_ctx.insert(fnv64(&k), v); }
        }
    }

    pub fn load_guard_bytes(&mut self, raw: &[u8]) {
        self.guard = RuGuard::load_bytes(raw);
    }

    #[inline]
    pub fn is_valid(&self, norm_w: &str) -> bool {
        let h = fnv64(norm_w);
        if self.user_valid.contains(&h) { return true; }
        if !self.valid_hashes.is_empty() {
            self.valid_hashes.binary_search(&h).is_ok()
        } else {
            self.dict_words.contains(&h)
        }
    }

    #[inline]
    pub fn raw_freq(&self, norm_w: &str) -> u32 {
        self.freq.get(&fnv64(norm_w)).unwrap_or(0)
    }

    #[inline]
    fn freq_of(&self, norm_w: &str) -> u32 {
        let fr = self.raw_freq(norm_w);
        if self.is_valid(norm_w) { fr.max(25) } else { fr }
    }

    fn core_feed(&mut self, text: &str) -> usize {
        let Some(ref mut c) = self.core else { return 0; };
        let norm = norm_ru(text);
        let chars: Vec<char> = norm.chars().collect();
        let keep = c.max_seq.saturating_sub(16);
        let slice = if chars.len() > keep { &chars[chars.len() - keep..] } else { &chars[..] };
        let mut ids = Vec::with_capacity(slice.len() + 1);
        ids.push(0usize);
        for &ch in slice {
            if let Some(&tid) = self.core_c2i.get(&ch) { ids.push(tid); }
        }
        c.forward_prefix(&ids, true);
        ids.len()
    }

    pub fn core_score_candidates(&mut self, prefix_before: &str, words: &[String]) -> Vec<f32> {
        if self.core.is_none() { return vec![-99.0; words.len()]; }
        let base_pos = self.core_feed(prefix_before);
        let core = self.core.as_mut().unwrap();
        let limit = core.max_seq.saturating_sub(base_pos + 1);
        let mut scores = vec![-99.0; words.len()];
        let mut order: Vec<_> = (0..words.len()).collect();
        order.sort_unstable_by_key(|&i| &words[i]);

        // Lexicographic neighbours share a path through the character model.
        // Keep its log-probabilities until the branch point. The KV cache is
        // causal, so a sibling can overwrite the suffix without restoring it.
        let mut path = Vec::new();
        let mut lp = vec![0.0];
        let mut dist = vec![vec![0.0; core.logits.len()]];
        log_softmax(&core.logits, &mut dist[0]);
        for i in order {
            let nw = norm_ru(&words[i]);
            let Some(ids) = nw.chars().take(limit).map(|ch| self.core_c2i.get(&ch).copied())
                .collect::<Option<Vec<_>>>() else { continue; };
            let common = path.iter().zip(&ids).take_while(|(a,b)| a == b).count();
            lp.truncate(common + 1);
            for (j, &tid) in ids.iter().enumerate().skip(common) {
                lp.push(lp[j] + dist[j][tid]);
                core.step_token(tid, base_pos + j, true);
                if dist.len() == j + 1 { dist.push(vec![0.0; core.logits.len()]); }
                log_softmax(&core.logits, &mut dist[j + 1]);
            }
            scores[i] = lp[ids.len()];
            if ids.len() < limit {
                scores[i] += dist[ids.len()][self.core_c2i[&' ']];
            }
            path = ids;
        }
        scores
    }

    fn phrase_tokenize(&self, text: &str) -> Vec<usize> {
        let mut ids = vec![0usize];
        let norm = norm_keep_yo(text);
        let mut cur = String::new();
        let flush = |buf: &mut String, out: &mut Vec<usize>, w2i: &HashMap<u64, usize>, esafe: &HashMap<u64, String>| {
            if !buf.is_empty() {
                let id = if buf.chars().next().unwrap().is_ascii_digit() {
                    3
                } else if let Some(&t) = w2i.get(&fnv64(buf.as_str())) {
                    t
                } else if let Some(yo) = esafe.get(&fnv64(buf.as_str())) {
                    w2i.get(&fnv64(yo)).copied().unwrap_or(2)
                } else {
                    2
                };
                out.push(id);
                buf.clear();
            }
        };
        for ch in norm.chars() {
            if is_ru_letter(ch) || ch.is_ascii_digit() {
                cur.push(ch);
            } else {
                flush(&mut cur, &mut ids, &self.phrase_w2i, &self.eyo_safe);
                if ".,!?;:-".contains(ch) {
                    let s = ch.to_string();
                    ids.push(self.phrase_w2i.get(&fnv64(&s)).copied().unwrap_or(2));
                }
            }
        }
        flush(&mut cur, &mut ids, &self.phrase_w2i, &self.eyo_safe);
        let max_keep = self.phrase.as_ref().map_or(30, |p| p.max_seq - 4);
        if ids.len() > max_keep {
            let mut trimmed = vec![0usize];
            trimmed.extend_from_slice(&ids[ids.len() - (max_keep - 1)..]);
            trimmed
        } else {
            ids
        }
    }

    fn phrase_forward_len(&mut self, text: &str, compute_head: bool) -> usize {
        if self.phrase.is_none() { return 0; }
        let ids = self.phrase_tokenize(text);
        let p = self.phrase.as_mut().unwrap();
        p.forward_prefix(&ids, compute_head);
        ids.len()
    }

    fn phrase_forward(&mut self, text: &str, compute_head: bool) -> bool {
        self.phrase_forward_len(text, compute_head) > 0
    }


    pub(crate) fn phrase_score_single_next(&mut self, prefix_before: &str, word: &str) -> Option<f32> {
        if self.use_pro {
            if let Some(ref mut bp) = self.phrase_pro {
                return bp.score_single_next(prefix_before, word);
            }
        }
        let nw = norm_ru(word);
        let &tid = self.phrase_w2i.get(&fnv64(&nw))?;
        if tid < 4 || !self.phrase_forward(prefix_before, false) {
            return None;
        }
        let p = self.phrase.as_mut().unwrap();
        let h = p.final_norm_into_h().to_vec();
        let unk_logit = p.tok.dot_row_f32(2, &h);
        let lg = p.tok.dot_row_f32(tid, &h);
        Some((lg - unk_logit) - 10.0)
    }

    pub(crate) fn phrase_score_words(&mut self, prefix_before: &str, words: &[String]) -> (HashMap<String, f32>, f32) {
        let mut map = HashMap::new();
        if self.use_pro {
            if let Some(ref mut bp) = self.phrase_pro {
                let scs = bp.score_candidates(prefix_before, words);
                for (w, s) in words.iter().zip(scs.into_iter()) {
                    map.insert(w.clone(), s);
                }
                return (map, -20.0);
            }
        }
        // Selective-row projection: only compute dot products for candidate words + <UNK> (700x faster!)
        if !self.phrase_forward(prefix_before, false) { return (map, -12.0); }
        let p = self.phrase.as_mut().unwrap();
        let h = p.final_norm_into_h().to_vec();
        let unk_logit = p.tok.dot_row_f32(2, &h);
        let unk_lp = -12.0f32;
        for w in words {
            if !w.contains(' ') {
                let nw = norm_ru(w);
                if let Some(&tid) = self.phrase_w2i.get(&fnv64(&nw)) {
                    if tid >= 4 {
                        let lg = p.tok.dot_row_f32(tid, &h);
                        map.insert(w.clone(), (lg - unk_logit) - 10.0);
                    }
                }
            }
        }
        (map, unk_lp)
    }

    fn top2_phrase_word(&self) -> (usize, f32, f32) {
        let logits = &self.phrase.as_ref().unwrap().logits;
        let mut m = f32::NEG_INFINITY;
        for &v in logits { if v > m { m = v; } }
        let mut sum_e = 0.0f32;
        for &v in logits { sum_e += (v - m).exp(); }
        let (mut id1, mut p1, mut p2) = (0usize, 0.0f32, 0.0f32);
        for i in 4..logits.len() {
            if self.phrase_word_mask[i] {
                let p = (logits[i] - m).exp() / sum_e;
                if p > p1 { p2 = p1; p1 = p; id1 = i; }
                else if p > p2 { p2 = p; }
            }
        }
        (id1, p1, p2)
    }

    pub fn phrase_predict_next(&mut self, line: &str) -> (String, f32) {
        if self.use_pro {
            let eyo = self.eyo_enabled;
            let mw = self.multi_word_enabled;
            if let Some(ref mut bp) = self.phrase_pro {
                return bp.predict_next(line, eyo, mw);
            }
        }
        let n_pos = self.phrase_forward_len(line, true);
        if n_pos <= 1 { return (String::new(), 0.0); }
        let (id1, p1, p1_2) = self.top2_phrase_word();
        let strong1 = p1 >= 0.34 || (p1 >= 0.25 && p1 >= p1_2 * 4.0);
        if id1 < 4 || !strong1 || self.phrase_vocab[id1].chars().count() < 3 {
            return (String::new(), p1);
        }
        let mut out = if self.eyo_enabled {
            self.phrase_vocab[id1].clone()
        } else {
            norm_ru(&self.phrase_vocab[id1])
        };
        if !self.multi_word_enabled {
            return (out, p1);
        }
        // Roll out 2nd and 3rd words via existing KV-cache (~0.4 ms per word!)
        let max_seq = self.phrase.as_ref().unwrap().max_seq;
        if n_pos < max_seq - 1 {
            self.phrase.as_mut().unwrap().step_token(id1, n_pos, true);
            let (id2, p2, p2_2) = self.top2_phrase_word();
            let strong2 = p2 >= 0.38 || (p2 >= 0.22 && p2 >= p2_2 * 2.4);
            if id2 >= 4 && id2 != id1 && strong2 && self.phrase_vocab[id2].chars().count() >= 2 {
                let w2 = if self.eyo_enabled { self.phrase_vocab[id2].clone() } else { norm_ru(&self.phrase_vocab[id2]) };
                out.push(' ');
                out.push_str(&w2);
                if n_pos + 1 < max_seq - 1 {
                    self.phrase.as_mut().unwrap().step_token(id2, n_pos + 1, true);
                    let (id3, p3, p3_2) = self.top2_phrase_word();
                    let strong3 = p3 >= 0.48 || (p3 >= 0.30 && p3 >= p3_2 * 2.5);
                    if id3 >= 4 && id3 != id2 && strong3 && self.phrase_vocab[id3].chars().count() >= 2 {
                        let w3 = if self.eyo_enabled { self.phrase_vocab[id3].clone() } else { norm_ru(&self.phrase_vocab[id3]) };
                        out.push(' ');
                        out.push_str(&w3);
                    }
                }
            }
        }
        (out, p1)
    }

    pub fn phrase_complete_prefix(&mut self, prefix_before: &str, wlow: &str) -> (String, f32) {
        if self.use_pro {
            let eyo = self.eyo_enabled;
            if let Some(ref mut bp) = self.phrase_pro {
                return bp.complete_prefix(prefix_before, wlow, eyo);
            }
        }
        let Some(cand_ids) = self.phrase_prefix.get(&fnv64(wlow)).map(|s| s.to_vec()) else { return (String::new(), 0.0); };
        // Selective-row projection: compute dot products ONLY for words matching wlow!
        if !self.phrase_forward(prefix_before, false) { return (String::new(), 0.0); }
        let mut pool: Vec<usize> = cand_ids.into_iter().map(|x| x as usize).collect();
        if let Some(&ex) = self.phrase_w2i.get(&fnv64(wlow)) {
            if ex >= 4 { pool.push(ex); }
        }
        let p = self.phrase.as_mut().unwrap();
        let h = p.final_norm_into_h().to_vec();
        let mut sub_l = Vec::with_capacity(pool.len());
        let mut m = f32::NEG_INFINITY;
        for &tid in &pool {
            let lg = p.tok.dot_row_f32(tid, &h);
            if lg > m { m = lg; }
            sub_l.push(lg);
        }
        let mut sum_e = 0.0f32;
        for &lg in &sub_l { sum_e += (lg - m).exp(); }
        let mut best_tid = pool[0];
        let mut best_p = 0.0f32;
        for (idx, &tid) in pool.iter().enumerate() {
            let pr = (sub_l[idx] - m).exp() / sum_e;
            if pr > best_p { best_p = pr; best_tid = tid; }
        }
        let best_w = &self.phrase_vocab[best_tid];
        let best_norm = norm_ru(best_w);
        if best_norm == wlow || best_norm.len() <= wlow.len() { return (String::new(), 0.0); }
        let chosen = if self.eyo_enabled { best_w.as_str() } else { best_norm.as_str() };
        let wchars = wlow.chars().count();
        let suf: String = chosen.chars().skip(wchars).collect();
        let suf_chars = suf.chars().count();
        if suf_chars < 2 { return (String::new(), 0.0); }
        let ev = best_p * ((suf_chars - 1) as f32) - (1.0 - best_p) * 0.9;
        if best_p >= 0.56 && ev > 0.25 {
            return (suf, best_p);
        }
        (String::new(), 0.0)
    }

    pub fn core_complete_word(&mut self, line: &str, wlow: &str) -> (String, f32, Vec<(char, i32)>) {
        if self.core.is_none() { return (String::new(), 0.0, Vec::new()); }
        let base_pos = self.core_feed(line);
        let root_logits = self.core.as_ref().unwrap().logits.clone();
        // Top-3 next chars (ids 1..=33)
        let mut lsm = vec![0.0f32; root_logits.len()];
        log_softmax(&root_logits, &mut lsm);
        let mut probs33: Vec<(usize, f32)> = (1..34.min(lsm.len())).map(|i| (i, lsm[i].exp())).collect();
        probs33.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let top3: Vec<(char, i32)> = probs33.iter().take(3).map(|&(i, p)| (self.core_i2c[i], (p * 100.0).round() as i32)).collect();

        let mut best_suf = String::new();
        let mut best_score = -1e9f32;
        let mut best_prob = 0.0f32;
        let max_seq = self.core.as_ref().unwrap().max_seq;

        fn dfs(
            eng: &mut RuEngine, cur_w: &str, suf: &str, lp: f32, pos: usize, logits: &[f32], depth: usize, max_seq: usize,
            best_suf: &mut String, best_score: &mut f32, best_prob: &mut f32,
        ) {
            let mut lsm = vec![0.0f32; logits.len()];
            log_softmax(logits, &mut lsm);
            let suf_chars = suf.chars().count();
            if suf_chars >= 2 && eng.dict_words.contains(&fnv64(cur_w)) {
                let mut probs_end = 0.0f32;
                for &eid in &eng.core_end_ids { if eid < lsm.len() { probs_end += lsm[eid].exp(); } }
                let p_end = lp.exp() * probs_end;
                let ev = p_end * ((suf_chars - 1) as f32) - (1.0 - p_end) * 0.85;
                if ev > 0.20 && p_end >= 0.42 && ev > *best_score {
                    *best_score = ev;
                    best_suf.clear(); best_suf.push_str(suf);
                    *best_prob = p_end;
                }
            }
            if depth >= 11 || pos >= max_seq - 1 { return; }
            let branch_k = if depth == 0 { 3 } else if depth <= 2 { 2 } else { 1 };
            let mut cands: Vec<(usize, f32)> = (1..33.min(lsm.len())).map(|i| (i, lsm[i])).collect();
            cands.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));

            for &(tid, clp) in cands.iter().take(branch_k) {
                let ch = eng.core_i2c[tid];
                let mut nw = String::with_capacity(cur_w.len() + 2);
                nw.push_str(cur_w); nw.push(ch);
                if !eng.valid_prefixes.contains(&fnv64(&nw)) && !eng.dict_words.contains(&fnv64(&nw)) { continue; }
                let nlp = lp + clp;
                // No descendant can reach p_end >= 0.42 if its prefix cannot.
                if nlp < 0.42_f32.ln() { continue; }
                let c = eng.core.as_mut().unwrap();
                c.step_token(tid, pos, true);
                let next_logits = c.logits.clone();
                let mut nsuf = String::with_capacity(suf.len() + 2);
                nsuf.push_str(suf); nsuf.push(ch);
                dfs(eng, &nw, &nsuf, nlp, pos + 1, &next_logits, depth + 1, max_seq, best_suf, best_score, best_prob);

            }
        }
        if !wlow.is_empty() {
            dfs(self, wlow, "", 0.0, base_pos, &root_logits, 0, max_seq, &mut best_suf, &mut best_score, &mut best_prob);
        }
        (best_suf, best_prob, top3)
    }


    fn collect_candidates(&self, low: &str) -> HashMap<String, (f32, u32, f32)> {
        let mut cands: HashMap<String, (f32, u32, f32)> = HashMap::new();
        let chars: Vec<char> = low.chars().collect();
        let n = chars.len();

        let add = |map: &mut HashMap<String, (f32, u32, f32)>, k: String, sc: f32, fr: u32, eb: f32| {
            match map.get_mut(&k) {
                Some(prev) => {
                    if eb > prev.2 + 0.25 || ((eb - prev.2).abs() <= 0.25 && sc > prev.0) {
                        *prev = (sc, fr, eb);
                    }
                }
                None => { map.insert(k, (sc, fr, eb)); }
            }
        };
        let is_adj = |a: char, b: char| self.adj.get(&a).map_or(false, |v| v.contains(&b));

        // 1. Exact duplicate-letter collapse
        let mut dedup = String::with_capacity(low.len());
        let mut prev_c = '\0';
        for &c in &chars { if c != prev_c { dedup.push(c); prev_c = c; } }
        let dedup_chars: Vec<char> = dedup.chars().collect();
        let mut exact_dedup = false;
        if dedup != low && dedup_chars.len() >= 3 && self.is_valid(&dedup) {
            let fr = self.freq_of(&dedup);
            let removed = chars.len().saturating_sub(dedup_chars.len());
            let rfr_d = self.raw_freq(&dedup);
            let eb_d = if removed >= 2 && rfr_d < 20 { 1.65 } else { 2.6 };
            add(&mut cands, dedup.clone(), (fr as f32) * 5.0, fr, eb_d);
            if rfr_d >= 20 { exact_dedup = true; }
        }

        // 2. Direct 1-edit exact adjacent transpositions against ALL 1.46M valid words
        for i in 0..n.saturating_sub(1) {
            if chars[i] == chars[i + 1] { continue; }
            let mut sw = String::with_capacity(low.len());
            for &c in &chars[..i] { sw.push(c); }
            sw.push(chars[i + 1]); sw.push(chars[i]);
            for &c in &chars[i + 2..] { sw.push(c); }
            if self.is_valid(&sw) {
                let rfr = self.raw_freq(&sw);
                if n == 4 && rfr == 0 { continue; }
                let fr = self.freq_of(&sw);
                let eb_sw = if rfr == 0 { 1.1 } else { 2.4 };
                add(&mut cands, sw, (fr as f32) * 4.5, fr, eb_sw);
            }
        }

        // 3. Direct 1-letter deletions (keyboard-physics weighted)
        for i in 0..n {
            let d1: String = chars[..i].iter().chain(&chars[i + 1..]).collect();
            if n - 1 >= 3 && self.is_valid(&d1) {
                let fr = self.freq_of(&d1);
                let is_dup = (i > 0 && chars[i] == chars[i - 1]) || (i + 1 < n && chars[i] == chars[i + 1]);
                let is_fat = (i > 0 && is_adj(chars[i], chars[i - 1])) || (i + 1 < n && is_adj(chars[i], chars[i + 1]));
                let is_bounce = i >= 2 && chars[i] == chars[i - 2] && self.raw_freq(&d1) >= 1500;
                if is_dup { add(&mut cands, d1, (fr as f32) * 5.0, fr, 2.6); }
                else if is_fat { add(&mut cands, d1, (fr as f32) * 2.5, fr, 1.4); }
                else if is_bounce || (n == 4 && self.raw_freq(&d1) >= 5000) {
                    add(&mut cands, d1, (fr as f32) * 2.2, fr, 1.25);
                }
                else { add(&mut cands, d1, (fr as f32) * 1.4, fr, if n >= 6 { 0.95 } else { 0.45 }); }
            }
        }

        // 4. Direct adjacent ЙЦУКЕН substitutions (include high-freq 4-char words like тоде -> тоже)
        if n >= 4 {
            for i in 0..n {
                if let Some(adjs) = self.adj.get(&chars[i]) {
                    for &ach in adjs {
                        let mut sub = String::with_capacity(low.len());
                        for &c in &chars[..i] { sub.push(c); }
                        sub.push(ach);
                        for &c in &chars[i + 1..] { sub.push(c); }
                        if self.is_valid(&sub) {
                            if n == 4 && self.raw_freq(&sub) < 150 { continue; }
                            let fr = self.freq_of(&sub);
                            add(&mut cands, sub, (fr as f32) * 3.0, fr, 1.7);
                        }
                    }
                }
            }
        }

        // 5. Direct 1-letter insertions against ALL 1.46M valid words
        let mut ins = String::with_capacity(low.len() + 2);
        for i in 0..=n {
            for &ch in &RU_ALPHA {
                ins.clear();
                for &c in &chars[..i] { ins.push(c); }
                ins.push(ch);
                for &c in &chars[i..] { ins.push(c); }
                if self.is_valid(&ins) {
                    let fr = self.freq_of(&ins);
                    add(&mut cands, ins.clone(), (fr as f32) * 2.6, fr, if n >= 5 { 1.60 } else { 1.30 });
                }
            }
        }

        // 6. Merged-space splits (including leading & trailing 1-letter function words)
        if n >= 5 {
            for i in 1..n {
                let a: String = chars[..i].iter().collect();
                let b: String = chars[i..].iter().collect();
                let (fa, fb, eb_sp) = if i == 1 {
                    if !matches!(chars[0], 'в'|'с'|'у'|'к'|'о'|'я'|'и'|'а') || n - 1 < 4 { continue; }
                    if !self.is_valid(&b) { continue; }
                    let fb = self.raw_freq(&b);
                    if fb < 10 { continue; }
                    (50000u32, fb, 1.75f32)
                } else if n - i == 1 {
                    if !matches!(chars[n - 1], 'и'|'в'|'с'|'к'|'о'|'у'|'а'|'я') || i < 4 { continue; }
                    if !self.is_valid(&a) { continue; }
                    let fa = self.raw_freq(&a);
                    let min_fa = if i == 4 { 40 } else { 20 };
                    if fa < min_fa { continue; }
                    let eb_tr = if is_adj(chars[n - 1], chars[n - 2]) || chars[n - 1] == chars[n - 2] { 0.85f32 } else { 1.70f32 };
                    (fa, 50000u32, eb_tr)
                } else {
                    if !self.is_valid(&a) || !self.is_valid(&b) { continue; }
                    if matches!(b.as_str(), "ка" | "либо" | "нибудь" | "таки") { continue; }
                    if matches!(
                        a.as_str(),
                        "моно" | "мини" | "макси" | "мега" | "ультра" | "гипер" | "супер"
                        | "квази" | "псевдо" | "анти" | "авто" | "мото" | "вело" | "видео"
                        | "аудио" | "фото" | "радио" | "теле" | "кибер" | "нейро" | "крипто"
                        | "микро" | "макро" | "мульти" | "поли" | "био" | "гео" | "эко"
                        | "прото" | "мета" | "пост"
                    ) {
                        continue;
                    }
                    let fa = self.raw_freq(&a);
                    let fb = self.raw_freq(&b);
                    let ok_pair = if i == 2 {
                        (fa >= 250 && fb >= 10) || (fa >= 15000 && n - i >= 5)
                    } else if n - i == 2 {
                        (fa >= 10 && fb >= 250) || (fb >= 15000 && i >= 6)
                    } else if i == 3 && n - i >= 7 {
                        fa >= 15000 || (fa >= 3 && fb >= 3)
                    } else if n - i == 3 && i >= 7 {
                        fb >= 15000 || (fa >= 3 && fb >= 3)
                    } else if i >= 4 && (n - i) >= 4 {
                        fa.max(fb) >= 10 || (i >= 5 && n - i >= 5 && fa.max(fb) >= 2)
                    } else {
                        fa >= 3 && fb >= 3
                    };
                    if !ok_pair { continue; }
                    (fa.max(5), fb.max(5), 1.95f32)
                };
                let jfr = fa.min(fb);
                add(&mut cands, format!("{} {}", a, b), (jfr as f32) * 2.8, jfr, eb_sp);
            }
        }

        // 7. Anagrams + SymSpell-1 non-adj + Edit-Distance-2 rescue
        let mut sc = chars.clone();
        sc.sort_unstable();
        let ak: String = sc.into_iter().collect();
        if let Some(list) = self.anagrams.get(&fnv64(&ak)) {
            for &wid in list {
                let cand = &self.words[wid as usize];
                let cc: Vec<char> = cand.chars().collect();
                if dl2(&chars, &cc) == 2 {
                    let fr = self.freq_of(cand);
                    // Double disjoint adjacent transposition (e.g. преовм -> первом)
                    let mut dbl_swap = false;
                    if chars.len() == cc.len() {
                        let diffs: Vec<usize> = (0..chars.len()).filter(|&k| chars[k] != cc[k]).collect();
                        if diffs.len() == 4
                            && diffs[1] == diffs[0] + 1
                            && diffs[3] == diffs[2] + 1
                            && chars[diffs[0]] == cc[diffs[1]] && chars[diffs[1]] == cc[diffs[0]]
                            && chars[diffs[2]] == cc[diffs[3]] && chars[diffs[3]] == cc[diffs[2]]
                        {
                            dbl_swap = true;
                        }
                    }
                    let eb_an = if dbl_swap { 0.62 } else { -1.0 };
                    add(&mut cands, cand.to_string(), (fr as f32) * if dbl_swap { 2.0 } else { 1.1 }, fr, eb_an);
                }
            }
        }
        if n >= 5 && !exact_dedup {
            for i in 0..n {
                let d1: String = chars[..i].iter().chain(&chars[i + 1..]).collect();
                if let Some(list) = self.del1.get(&fnv64(&d1)) {
                    for &wid in list {
                        let cand = &self.words[wid as usize];
                        let cc: Vec<char> = cand.chars().collect();
                        let (d, is_a) = dl1(&chars, &cc, &self.adj);
                        if d == 1 && !is_a {
                            let fr = self.freq_of(cand);
                            add(&mut cands, cand.to_string(), (fr as f32) * 1.2, fr, 0.4);
                        }
                    }
                }
            }
            let best_single_eb = cands.iter().filter(|(k, _)| !k.contains(' ')).map(|(_, v)| v.2).fold(-9.0f32, f32::max);
            let best_d1_fr = cands.iter().filter(|(k, v)| !k.contains(' ') && v.2 >= 1.2).map(|(k, _)| self.raw_freq(k)).max().unwrap_or(0);
            let exact_trans_ok = best_single_eb >= 2.35 && best_single_eb < 2.55 && best_d1_fr >= 60;
            if n >= 6 && best_single_eb < 2.35 {
                self.collect_omit2(&chars, &mut cands);
            }
            if best_single_eb < 1.4 || (!exact_trans_ok && best_single_eb < 2.55 && best_d1_fr < 120) || (best_single_eb >= 2.55 && best_d1_fr < 20) {
                self.collect_d2(&chars, &dedup, &dedup_chars, &mut cands);
            }
        }

        // 8. Contextual -тся/-ться and ь/ъ twins
        let snap: Vec<(String, f32, u32, f32)> = cands.iter().map(|(k, &(a, b, c))| (k.clone(), a, b, c)).collect();
        for (w, sc, _fr, eb) in snap {
            if w.ends_with("тся") && !w.ends_with("ться") {
                let tw = format!("{}ться", &w[..w.len() - "тся".len()]);
                if self.is_valid(&tw) {
                    let tfr = self.freq_of(&tw);
                    add(&mut cands, tw, (sc * 0.9).max((tfr as f32) * 1.8), tfr, eb - 0.15);
                }
            } else if w.ends_with("ться") {
                let tw = format!("{}тся", &w[..w.len() - "ться".len()]);
                if self.is_valid(&tw) {
                    let tfr = self.freq_of(&tw);
                    add(&mut cands, tw, (sc * 0.9).max((tfr as f32) * 1.8), tfr, eb - 0.15);
                }
            }
            if w.contains('ь') {
                let tw = w.replacen('ь', "ъ", 1);
                if self.is_valid(&tw) {
                    let tfr = self.freq_of(&tw);
                    add(&mut cands, tw, sc.max((tfr as f32) * 2.0), tfr, eb);
                }
            }
        }
        cands
    }


    fn collect_omit2(&self, chars: &[char], cands: &mut HashMap<String, (f32, u32, f32)>) {
        if !(6..=24).contains(&chars.len()) { return; }
        let n = chars.len();
        let min_freq = if n == 6 { 6 } else if n == 7 { 2 } else { 1 };
        let mut probe = String::with_capacity((n + 1) * 2);
        for i in 0..=n {
            for &ch in &RU_ALPHA {
                probe.clear();
                probe.extend(&chars[..i]);
                probe.push(ch);
                probe.extend(&chars[i..]);
                if let Some(hits) = self.del1.get(&fnv64(&probe)) {
                    for &id in hits {
                        let w = &self.words[id as usize];
                        let f = self.raw_freq(w);
                        if f >= min_freq && self.is_valid(w) {
                            match cands.get_mut(w) {
                                Some(prev) => {
                                    if 0.38 > prev.2 + 0.25 || ((0.38 - prev.2).abs() <= 0.25 && (f as f32) > prev.0) {
                                        *prev = (f as f32, f, 0.38);
                                    }
                                }
                                None => { cands.insert(w.to_string(), (f as f32, f, 0.38)); }
                            }
                        }
                    }
                }
            }
        }
    }

    fn collect_d2(&self, chars: &[char], dedup: &str, dc: &[char], cands: &mut HashMap<String, (f32, u32, f32)>) {
        let mut add = |k: String, sc: f32, fr: u32, eb: f32| {
            match cands.get_mut(&k) {
                Some(prev) => { if eb > prev.2 + 0.25 || ((eb - prev.2).abs() <= 0.25 && sc > prev.0) { *prev = (sc, fr, eb); } }
                None => { cands.insert(k, (sc, fr, eb)); }
            }
        };
        let mut probes: Vec<Vec<char>> = vec![chars.to_vec()];
        if dc.len() != chars.len() && dc.len() >= 4 {
            probes.push(dc.to_vec());
            let mut ins = String::with_capacity(dedup.len() + 2);
            for i in 0..=dc.len() {
                for &ch in &RU_ALPHA {
                    ins.clear();
                    for &c in &dc[..i] { ins.push(c); }
                    ins.push(ch);
                    for &c in &dc[i..] { ins.push(c); }
                    if self.is_valid(&ins) { let fr = self.freq_of(&ins); add(ins.clone(), (fr as f32) * 1.6, fr, 0.35); }
                }
            }
            for i in 0..dc.len().saturating_sub(1) {
                let mut sw = String::with_capacity(dedup.len());
                for &c in &dc[..i] { sw.push(c); }
                sw.push(dc[i + 1]); sw.push(dc[i]);
                for &c in &dc[i + 2..] { sw.push(c); }
                if self.is_valid(&sw) { let fr = self.freq_of(&sw); add(sw, (fr as f32) * 1.8, fr, 0.65); }
            }
            for i in 0..dc.len() {
                if let Some(adjs) = self.adj.get(&dc[i]) {
                    for &ach in adjs {
                        let mut sub = String::with_capacity(dedup.len());
                        for &c in &dc[..i] { sub.push(c); }
                        sub.push(ach);
                        for &c in &dc[i + 1..] { sub.push(c); }
                        if self.is_valid(&sub) { let fr = self.freq_of(&sub); add(sub, (fr as f32) * 1.6, fr, 0.35); }
                    }
                }
                let d1d: String = dc[..i].iter().chain(&dc[i + 1..]).collect();
                if let Some(list) = self.del1.get(&fnv64(&d1d)) {
                    for &wid in list {
                        let cand = &self.words[wid as usize];
                        let cc: Vec<char> = cand.chars().collect();
                        if dl1(dc, &cc, &self.adj).0 == 1 { let fr = self.freq_of(cand); add(cand.to_string(), (fr as f32) * 1.3, fr, 0.2); }
                    }
                }
            }
        }
        // Physical 2-edit probes: (1) adjacent swap + 1 missing char (via O(1) del1 lookup)
        if chars.len() >= 5 {
            let mut sw = String::with_capacity(chars.len() * 2);
            for i in 0..chars.len() - 1 {
                if chars[i] == chars[i + 1] { continue; }
                sw.clear();
                for &c in &chars[..i] { sw.push(c); }
                sw.push(chars[i + 1]); sw.push(chars[i]);
                for &c in &chars[i + 2..] { sw.push(c); }
                if let Some(list) = self.del1.get(&fnv64(&sw)) {
                    for &wid in list {
                        let cand = &self.words[wid as usize];
                        let cc: Vec<char> = cand.chars().collect();
                        if dl2(chars, &cc) <= 2 {
                            let fr = self.freq_of(cand);
                            let min_sw = if chars.len() >= 7 { 3 } else { 25 };
                            if fr >= min_sw { add(cand.to_string(), (fr as f32) * 1.5, fr, 0.55); }
                        }
                    }
                }
                // Long-word swap + 1-insert rescue against all 1.46M valid forms (e.g. прибатлиская -> прибалтийская)
                if chars.len() >= 7 {
                    let swc: Vec<char> = sw.chars().collect();
                    let mut ins = String::with_capacity(sw.len() + 2);
                    for j in 0..=swc.len() {
                        for &ch in &RU_ALPHA {
                            ins.clear();
                            for &c in &swc[..j] { ins.push(c); }
                            ins.push(ch);
                            for &c in &swc[j..] { ins.push(c); }
                            if self.is_valid(&ins) {
                                let fr = self.freq_of(&ins);
                                add(ins.clone(), (fr as f32) * 1.4, fr, 0.50);
                            }
                        }
                    }
                }
            }
            // (2) fat-finger / duplicate 1-char deletion + adjacent sub or swap
            let is_adj = |a: char, b: char| self.adj.get(&a).map_or(false, |v| v.contains(&b));
            let mut d1v: Vec<char> = Vec::with_capacity(chars.len());
            let mut tmp = String::with_capacity(chars.len() * 2);
            for i in 0..chars.len() {
                let is_dup = (i > 0 && chars[i] == chars[i - 1]) || (i + 1 < chars.len() && chars[i] == chars[i + 1]);
                let is_fat = (i > 0 && is_adj(chars[i], chars[i - 1])) || (i + 1 < chars.len() && is_adj(chars[i], chars[i + 1]));
                if !is_dup && !is_fat { continue; }
                d1v.clear();
                d1v.extend_from_slice(&chars[..i]);
                d1v.extend_from_slice(&chars[i + 1..]);
                if d1v.len() < 4 { continue; }
                for j in 0..d1v.len() {
                    if let Some(adjs) = self.adj.get(&d1v[j]) {
                        for &ach in adjs {
                            tmp.clear();
                            for &c in &d1v[..j] { tmp.push(c); }
                            tmp.push(ach);
                            for &c in &d1v[j + 1..] { tmp.push(c); }
                            if self.is_valid(&tmp) {
                                let fr = self.freq_of(&tmp);
                                add(tmp.clone(), (fr as f32) * 1.5, fr, 0.48);
                            }
                        }
                    }
                }
                for j in 0..d1v.len() - 1 {
                    if d1v[j] == d1v[j + 1] { continue; }
                    tmp.clear();
                    for &c in &d1v[..j] { tmp.push(c); }
                    tmp.push(d1v[j + 1]); tmp.push(d1v[j]);
                    for &c in &d1v[j + 2..] { tmp.push(c); }
                    if self.is_valid(&tmp) {
                        let fr = self.freq_of(&tmp);
                        add(tmp.clone(), (fr as f32) * 1.6, fr, 0.52);
                    }
                }
            }
        }
        // Reverse one physical-key error, then try a missing letter,
        // another neighbouring key, or a transposition at any position.
        if (6..=24).contains(&chars.len()) {
            let n = chars.len();
            let min_freq = if n == 6 { 6 } else if n == 7 { 2 } else { 1 };
            let mut probe = String::with_capacity((n+1)*2);
            let mut buf = chars.to_vec();
            for i in 0..n {
                let Some(keys) = self.adj.get(&chars[i]) else { continue; };
                for &key in keys {
                    buf[i] = key;
                    probe.clear();
                    probe.extend(&buf);
                    if let Some(hits) = self.del1.get(&fnv64(&probe)) {
                        for &id in hits {
                            let w = &self.words[id as usize];
                            let f = self.raw_freq(w);
                            if f >= min_freq && self.is_valid(w) {
                                add(w.to_string(), f as f32, f, 0.44);
                            }
                        }
                    }
                    let mut consider = |v: &[char], eb: f32| {
                        probe.clear();
                        probe.extend(v);
                        let f = self.raw_freq(&probe);
                        if f >= min_freq && self.is_valid(&probe) {
                            add(probe.clone(), f as f32, f, eb);
                        }
                    };
                    for j in i+1..n {
                        if let Some(keys2) = self.adj.get(&chars[j]) {
                            for &key2 in keys2 {
                                buf[j] = key2;
                                consider(&buf, 0.46);
                            }
                            buf[j] = chars[j];
                        }
                    }
                    for j in 0..n-1 {
                        if buf[j] == buf[j+1] { continue; }
                        buf.swap(j, j+1);
                        consider(&buf, 0.52);
                        buf.swap(j, j+1);
                    }
                    buf[i] = chars[i];
                }
            }
        }
        if chars.contains(&'ь') {
            probes.push(chars.iter().map(|&c| if c == 'ь' { 'ъ' } else { c }).collect());
        }
        for p2 in &probes {
            let m = p2.len();
            for i in 0..m {
                for j in (i + 1)..m {
                    let mut d2 = String::with_capacity(m * 2);
                    for k in 0..m { if k != i && k != j { d2.push(p2[k]); } }
                    if let Some(list) = self.del1.get(&fnv64(&d2)) {
                        for &wid in list {
                            let cand = &self.words[wid as usize];
                            let cc: Vec<char> = cand.chars().collect();
                            if dl2(chars, &cc) <= 2 {
                                let fr = self.freq_of(cand);
                                let min_d2 = if chars.len() >= 8 { 5 } else { 40 };
                                if fr >= min_d2 { add(cand.to_string(), (fr as f32) * 1.0, fr, if chars.len() >= 8 { 0.25 } else { -1.1 }); }
                            }
                        }
                    }
                }
            }
        }
    }

    fn check_tsya(&mut self, prefix_before: &str, low: &str) -> Option<(String, i32)> {
        if low.chars().count() < 6 || self.core.is_none() || prefix_before.trim().chars().count() < 2 {
            return None;
        }
        let twin = if low.ends_with("ться") {
            format!("{}тся", &low[..low.len() - "ться".len()])
        } else if low.ends_with("тся") {
            format!("{}ться", &low[..low.len() - "тся".len()])
        } else {
            return None;
        };
        if !self.is_valid(&twin) { return None; }
        let pair = vec![low.to_string(), twin.clone()];
        let lm_s = self.core_score_candidates(prefix_before, &pair);
        let (ph_s, ph_unk) = self.phrase_score_words(prefix_before, &pair);
        let mut s_orig = lm_s[0] + if !ph_s.is_empty() { 0.50 * ph_s.get(low).copied().unwrap_or(ph_unk) } else { 0.0 };
        let mut s_twin = lm_s[1] + if !ph_s.is_empty() { 0.50 * ph_s.get(&twin).copied().unwrap_or(ph_unk) } else { 0.0 };

        // Russian syntactic governing-word cue for infinitive (-ться) vs finite 3rd-person (-тся)
        // Stop at clause boundaries (',', '.', '!', '?', 'и', 'но', 'а', 'что', 'если', 'когда') so earlier modals don't leak
        let mut prev_words: Vec<String> = Vec::new();
        for tok in prefix_before.split_whitespace().rev().take(4) {
            let clean = norm_ru(tok.trim_matches(|c: char| !c.is_alphabetic()));
            if clean.is_empty() { break; }
            prev_words.push(clean.clone());
            if tok.ends_with(',') || tok.ends_with('.') || tok.ends_with('?') || tok.ends_with('!') || matches!(clean.as_str(), "и"|"но"|"а"|"что"|"если"|"когда") {
                break;
            }
        }
        let mut inf_cue = false;
        let mut fin_cue = false;
        for (idx, pw) in prev_words.iter().enumerate() {
            let is_inf = matches!(
                pw.as_str(),
                "надо"|"нужно"|"можно"|"нельзя"|"стоит"|"пора"|"чтобы"|"хочу"|"хочешь"|"хочет"|"хотим"|"хотите"|"хотят"|
                "хотел"|"хотела"|"хотели"|"хочется"|"хотелось"|"могу"|"можешь"|"может"|"можем"|"можете"|"могут"|
                "мог"|"могла"|"могли"|"буду"|"будешь"|"будет"|"будем"|"будете"|"будут"|"должен"|"должна"|"должны"|
                "начал"|"начала"|"начали"|"стал"|"стала"|"стали"|"перестал"|"перестала"|"перестали"|"решил"|"решила"|"решили"|
                "пытаюсь"|"пытается"|"пытался"|"пыталась"|"пытались"|"стараюсь"|"старается"|"старался"|"старалась"|
                "придется"|"пришлось"|"удалось"|"удастся"|"успеть"|"успел"|"успела"|"любит"|"люблю"|"любят"|"боюсь"|"боится"|"боятся"|
                "мечтаю"|"мечтает"|"собираюсь"|"собирается"|"готов"|"готова"|"готовы"|"рад"|"рада"|"приятно"|"сложно"|"трудно"|"легко"|"важно"|"лучше"|"проще"|"незачем"|"некуда"|"нечего"|"стремится"|"стремятся"|"предпочитаю"|"предпочитает"|"рано"|"мода"
            );
            if is_inf { inf_cue = true; break; }
            if idx == 0 && matches!(pw.as_str(), "он"|"она"|"оно"|"они"|"кто"|"что"|"все"|"это"|"мне"|"тебе"|"ему"|"ей"|"нам"|"вам"|"им"|"здесь"|"тут"|"там") {
                fin_cue = true;
            }
        }
        let twin_is_inf = twin.ends_with("ться");
        if inf_cue {
            if twin_is_inf { s_twin += 0.70; } else { s_orig += 0.70; }
        } else if fin_cue {
            if !twin_is_inf { s_twin += 0.55; } else { s_orig += 0.55; }
        }
        let margin = s_twin - s_orig;
        if margin >= 0.72 {
            let conf = (100.0f32 / (1.0 + (-margin).exp())).round().min(99.0) as i32;
            return Some((twin, conf));
        }
        None
    }

    fn check_hyphen_grammar(&self, low: &str) -> Option<(String, i32)> {
        if !self.grammar_enabled { return None; }
        let res = match low {
            "чтото" => "что-то", "както" => "как-то", "ктото" => "кто-то", "гдето" => "где-то",
            "когдато" => "когда-то", "почемуто" => "почему-то", "зачемто" => "зачем-то",
            "кудато" => "куда-то", "откудато" => "откуда-то",
            "какойто" => "какой-то", "какаято" => "какая-то", "какоето" => "какое-то", "какието" => "какие-то",
            "помоему" => "по-моему", "потвоему" => "по-твоему", "посвоему" => "по-своему",
            "всетаки" => if self.eyo_enabled { "всё-таки" } else { "все-таки" },
            "вообщето" | "ввообщето" => "вообще-то",
            "полюбому" => "по-любому",
            "изза" => "из-за", "изпод" => "из-под", "придти" => "прийти", "вообщем" => "в общем",
            "небыл" => "не был", "небыло" => "не было", "небыла" => "не была", "небыли" => "не были",
            "нехочу" => "не хочу", "немог" => "не мог", "незнал" => "не знал", "незнала" => "не знала",
            "всеравно" => if self.eyo_enabled { "всё равно" } else { "все равно" },
            _ => return None,
        };
        Some((res.to_string(), 99))
    }

    fn check_eyo(&mut self, prefix_before: &str, raw_low: &str) -> Option<(String, i32)> {
        if !self.eyo_enabled || raw_low == "все" || raw_low.contains('ё') { return None; }
        let h = fnv64(raw_low);
        if let Some(yo) = self.eyo_safe.get(&h) {
            return Some((yo.clone(), 99));
        }
        if let Some(yo) = self.eyo_ctx.get(&h).cloned() {
            if prefix_before.trim().is_empty() { return None; }
            if self.use_pro {
                if let Some(ref mut bp) = self.phrase_pro {
                    let pair = vec![raw_low.to_string(), yo.clone()];
                    let sc = bp.score_candidates(prefix_before, &pair);
                    let margin = sc[1] - sc[0];
                    if margin >= 0.85 {
                        let conf = (100.0f32 / (1.0 + (-(margin - 0.85 + 1.5)).exp())).round().min(99.0) as i32;
                        return Some((yo, conf));
                    }
                    return None;
                }
            }
            if self.phrase.is_none() { return None; }
            let tid_e = self.phrase_w2i.get(&fnv64(raw_low)).copied()?;
            let tid_yo = self.phrase_w2i.get(&fnv64(&yo)).copied()?;
            if tid_e == tid_yo || !self.phrase_forward(prefix_before, false) { return None; }
            let p = self.phrase.as_mut().unwrap();
            let hv = p.final_norm_into_h().to_vec();
            let le = p.tok.dot_row_f32(tid_e, &hv);
            let lyo = p.tok.dot_row_f32(tid_yo, &hv);
            let thr = 0.8;
            let margin = lyo - le;
            if margin >= thr {
                let conf = (100.0f32 / (1.0 + (-(margin - thr + 1.5)).exp())).round().min(99.0) as i32;
                return Some((yo, conf));
            }
        }
        None
    }

    fn check_confusable(&mut self, prefix_before: &str, low: &str) -> Option<(String, i32)> {
        if !self.grammar_enabled { return None; }
        // Contextual компания -> кампания after campaign adjectives
        let kamp_rep = match low {
            "компания" => Some("кампания"),
            "компании" => Some("кампании"),
            "компанию" => Some("кампанию"),
            "компанией" => Some("кампанией"),
            _ => None,
        };
        if let Some(rep) = kamp_rep {
            if let Some(prev) = prefix_before.split_whitespace().last() {
                let pl = norm_ru(prev);
                for stem in ["избирательн", "предвыборн", "рекламн", "информационн", "военн", "маркетингов", "антивоенн", "посевн", "уборочн", "призывн", "подписн", "благотворительн", "пиар"] {
                    if pl.starts_with(stem) {
                        return Some((rep.to_string(), 98));
                    }
                }
            }
        }
        None
    }

    pub fn reset_ambig(&mut self) {
        self.cur_ambig = None;
        self.prev_ambig = None;
    }

    pub fn find_fix_stateless(&mut self, prefix_before: &str, word: &str) -> Option<(String, i32)> {
        self.find_fix_inner(prefix_before, word, false)
    }

    pub fn find_fix(&mut self, prefix_before: &str, word: &str) -> Option<(String, i32)> {
        self.find_fix_inner(prefix_before, word, true)
    }

    fn find_fix_inner(&mut self, prefix_before: &str, word: &str, track_ambig: bool) -> Option<(String, i32)> {
        if track_ambig {
            self.prev_ambig = self.cur_ambig.take();
        }
        let raw_low = norm_keep_yo(word);
        let low = norm_ru(word);
        let clen = low.chars().count();
        if clen < 2 || !is_ru_word(&low) { return None; }

        // Deterministic hyphen / classic Russian spelling fixes (чтото -> что-то, придти -> прийти, etc.)
        if let Some(g) = self.check_hyphen_grammar(&low) {
            return Some(g);
        }

        if self.is_valid(&low) {
            if clen >= 6 && (low.ends_with("тся") || low.ends_with("ться")) {
                if let Some(res) = self.check_tsya(prefix_before, &low) { return Some(res); }
            }
            if let Some(res) = self.check_confusable(prefix_before, &low) { return Some(res); }
            if let Some(res) = self.check_eyo(prefix_before, &raw_low) { return Some(res); }
            return None;
        }
        if clen == 3 {
            return self.fix_short_3(prefix_before, &low);
        }
        let mut ranked = self.rank_typos(prefix_before, &low);
        if self.is_productive_diminutive(&low) {
            if let Some(best) = ranked.first() {
                if ((best.edit < 1.5 || best.word.contains(' ')) && best.probability < 0.92)
                    || best.probability < 0.85
                {
                    return None;
                }
            }
        }
        let mut chosen = crate::rank::choose(&ranked);
        if let Some((ref w, conf)) = chosen {
            let tail_1ch_split = w.rsplit_once(' ').is_some_and(|(_, b)| b.chars().count() == 1);
            if (conf < 58 && clen <= 6 && !w.contains(' ') && self.raw_freq(w) < 20)
                || (tail_1ch_split && conf < 60)
            {
                chosen = None;
            }
        }
        if chosen.is_none() && self.use_pro && self.phrase_pro.is_some()
            && !self.is_productive_diminutive(&low)
        {
            chosen = self.resolve_abstention(prefix_before, &low, &mut ranked);
        }
        if track_ambig {
            self.cur_ambig = crate::right_ctx::build_pending(prefix_before, &low, &ranked, &chosen);
        }
        if let Some((ref mut fixed, _)) = chosen {
            let force_eyo = raw_low.contains('ё');
            if (self.eyo_enabled || force_eyo) && !fixed.contains(' ') {
                let saved = self.eyo_enabled;
                if force_eyo { self.eyo_enabled = true; }
                if let Some((yo_w, _)) = self.check_eyo(prefix_before, fixed) {
                    *fixed = yo_w;
                }
                self.eyo_enabled = saved;
            }
        }
        chosen
    }

    fn fix_short_3(&mut self, prefix_before: &str, low: &str) -> Option<(String, i32)> {
        let chars: Vec<char> = low.chars().collect();
        if chars.len() != 3 || (chars[0] == chars[1] && chars[1] == chars[2]) || !chars.iter().any(|c| "аеёиоуыэюя".contains(*c)) {
            return None;
        }
        if matches!(
            low,
            "тгк" | "гта" | "нфт" | "бнб" | "вау" | "эпл" | "арз" | "гоя" | "лол" | "кек"
            | "бро" | "окк" | "пнг" | "вдс" | "крч" | "хел" | "шот" | "ато" | "биг" | "топ"
            | "бот" | "соо" | "лса" | "миб" | "мсп" | "врф" | "гкд" | "тгс" | "вки" | "сба"
            | "офк" | "атм" | "амд" | "ртх" | "гит" | "сдк" | "апи" | "ауф" | "фиг" | "чел"
        ) {
            return None;
        }
        let mut cands: HashMap<String, (u32, f32)> = HashMap::new();
        let add = |map: &mut HashMap<String, (u32, f32)>, w: String, fr: u32, bonus: f32| {
            map.entry(w).and_modify(|e| { if bonus > e.1 { *e = (fr, bonus); } }).or_insert((fr, bonus));
        };
        // 1. Adjacent transposition of common 3-letter words (тчо/чот -> что, нме -> мне, дял -> для, атк -> так)
        for i in 0..2 {
            if chars[i] != chars[i + 1] {
                let mut v = chars.clone();
                v.swap(i, i + 1);
                let cand: String = v.into_iter().collect();
                if self.is_valid(&cand) {
                    let fr = self.raw_freq(&cand);
                    if fr >= 1_500 { add(&mut cands, cand, fr, 3.5); }
                }
            }
        }
        // 2. Single keyboard-adjacent substitution (жти -> эти, ьак -> так, лоъ -> лох)
        for i in 0..3 {
            if let Some(nbs) = self.adj.get(&chars[i]) {
                let hard_sign = matches!(chars[i], 'ъ' | 'ь') && (i == 0 || i == 2);
                let min_fr = if hard_sign { 300 } else { 10_000 };
                let bonus = if hard_sign { 3.0 } else { 2.4 };
                for &nb in nbs {
                    let mut v = chars.clone();
                    v[i] = nb;
                    let cand: String = v.into_iter().collect();
                    if self.is_valid(&cand) {
                        let fr = self.raw_freq(&cand);
                        if fr >= min_fr { add(&mut cands, cand, fr, bonus); }
                    }
                }
            }
        }
        // 3. Symmetric double adjacent-key shift (еае -> как)
        if chars[0] == chars[2] {
            if let Some(nbs) = self.adj.get(&chars[0]) {
                for &nb in nbs {
                    let cand: String = [nb, chars[1], nb].into_iter().collect();
                    if self.is_valid(&cand) {
                        let fr = self.raw_freq(&cand);
                        if fr >= 50_000 { add(&mut cands, cand, fr, 2.8); }
                    }
                }
            }
        }
        // 4. 1-char omission from ultra-high-frequency 4-letter words (быо -> было)
        if cands.is_empty() {
            if let Some(list) = self.del1.get(&fnv64(low)) {
                for &wid in list {
                    let cand = &self.words[wid as usize];
                    if cand.chars().count() == 4 {
                        let fr = self.raw_freq(cand);
                        if fr >= 50_000 { add(&mut cands, cand.to_string(), fr, 2.0); }
                    }
                }
            }
        }
        if cands.is_empty() { return None; }
        let mut list: Vec<(String, u32, f32)> = cands.into_iter().map(|(w, (fr, b))| (w, fr, b)).collect();
        list.sort_by(|a, b| a.0.cmp(&b.0));
        let mut query = Vec::with_capacity(list.len() + 1);
        query.push(low.to_string());
        for (w, _, _) in &list { query.push(w.clone()); }
        let core_s = self.core_score_candidates(prefix_before, &query);
        let orig_core = core_s[0];
        let mut scored: Vec<(String, f32, f32, u32)> = Vec::with_capacity(list.len());
        let words_only: Vec<String> = list.iter().map(|x| x.0.clone()).collect();
        let phr_s: Vec<f32> = if !prefix_before.trim().is_empty() {
            if self.use_pro && self.phrase_pro.is_some() {
                self.phrase_pro.as_mut().unwrap().score_candidates(prefix_before, &words_only)
            } else {
                let (m, unk) = self.phrase_score_words(prefix_before, &words_only);
                words_only.iter().map(|w| m.get(w).copied().unwrap_or(unk)).collect()
            }
        } else {
            vec![0.0; list.len()]
        };
        for (i, (w, fr, bonus)) in list.into_iter().enumerate() {
            let cs = core_s[i + 1];
            let tot = cs + 0.35 * phr_s[i] + bonus + 0.35 * (fr as f32).max(1.0).ln();
            scored.push((w, tot, cs - orig_core, fr));
        }
        scored.sort_by(|a, b| b.1.total_cmp(&a.1));
        let best = &scored[0];
        if self.core.is_some() && best.2 < 1.8 { return None; }
        if scored.len() >= 2 && (best.1 - scored[1].1) < 1.2 { return None; }
        let conf = (88.0 + (best.2 * 2.5).clamp(0.0, 11.0)).round() as i32;
        Some((best.0.clone(), conf.min(99)))
    }

    fn rank_typos(&mut self, prefix_before: &str, low: &str) -> Vec<crate::rank::Candidate> {
        use crate::rank::Candidate;
        let clen = low.chars().count();
        if !(4..=32).contains(&clen) || !is_ru_word(low) { return Vec::new(); }
        let cands = self.collect_candidates(low);
        if cands.is_empty() { return Vec::new(); }

        let best_single_eb = cands.iter().filter(|(k, _)| !k.contains(' ')).map(|(_, v)| v.2).fold(-9.0f32, f32::max);
        let best_d1_real_fr = cands.iter().filter(|(k, v)| !k.contains(' ') && v.2 >= 0.90).map(|(k, _)| self.raw_freq(k)).max().unwrap_or(0);
        // Protect exact 1-edit transpositions (eb ~ 2.4) & strong 1-edit hits from 2-edit decoys,
        // while allowing ultra-high-freq 2-edit rescues (e.g. вообще 25K vs вобле 3) and never letting merged spaces block single words!
        let exact_trans_ok = best_single_eb >= 2.35 && best_single_eb < 2.55 && best_d1_real_fr >= 60;
        let drop_d2_hard = exact_trans_ok
            || (best_single_eb >= 1.4 && best_d1_real_fr >= 40)
            || (best_single_eb >= 0.90 && best_d1_real_fr >= 120)
            || (best_single_eb >= 2.55 && best_d1_real_fr >= 20);
        let mut pool: Vec<(String, f32, u32, f32)> = cands.into_iter()
            .filter(|(k, v)| {
                if v.2 >= 0.70 { return true; }
                let is_omit2 = !k.contains(' ') && (v.2 - 0.38).abs() < 0.01 && k.chars().count() == clen + 2;
                if is_omit2 && best_single_eb < 2.35 {
                    let rfk = self.raw_freq(k);
                    if !drop_d2_hard || rfk >= 25 || (best_d1_real_fr < 200 && rfk >= best_d1_real_fr.max(4)) {
                        return true;
                    }
                }
                if !drop_d2_hard {
                    // If exact dedup matched a rare word (rfr < 20), only allow much rarer->common 2-edit rescues
                    if best_single_eb >= 2.55 {
                        let rfk = self.raw_freq(k);
                        return rfk >= 200 || (best_d1_real_fr > 0 && rfk >= best_d1_real_fr * 4 && rfk >= 40);
                    }
                    return true;
                }
                if !k.contains(' ') && v.2 >= 0.45 && (best_single_eb < 2.35 || best_d1_real_fr < 60) {
                    let rfk = self.raw_freq(k);
                    let mult = if best_single_eb >= 2.35 { 40 } else { 25 };
                    if rfk >= 1000 && rfk >= best_d1_real_fr.saturating_mul(mult) {
                        return true;
                    }
                }
                false
            })
            .map(|(k, (sc, fr, eb))| (k, sc, fr, eb))
            .collect();
        pool.sort_by(|a, b| {
            let rfa = if a.0.contains(' ') { a.2 } else { self.raw_freq(&a.0) };
            let rfb = if b.0.contains(' ') { b.2 } else { self.raw_freq(&b.0) };
            let ka = a.3 * 3.0 + if rfa == 0 { -1.2 } else { (rfa as f32).ln() };
            let kb = b.3 * 3.0 + if rfb == 0 { -1.2 } else { (rfb as f32).ln() };
            kb.total_cmp(&ka).then_with(|| a.0.cmp(&b.0))
        });
        if pool.len() > 12 {
            let mut extra_omit2: Vec<(String, f32, u32, f32)> = pool[12..].iter()
                .filter(|(w, _, _, eb)| !w.contains(' ') && (*eb - 0.38).abs() < 0.01 && w.chars().count() == clen + 2)
                .cloned()
                .collect();
            extra_omit2.sort_by(|a, b| self.raw_freq(&b.0).cmp(&self.raw_freq(&a.0)));
            extra_omit2.truncate(3);
            pool.truncate(12);
            pool.extend(extra_omit2);
        }

        let d2_min_rfr = |eb: f32| -> u32 {
            if eb >= 0.70 { return 0; }
            if eb >= 0.35 {
                if clen >= 9 { 8 } else if clen >= 8 { 10 } else if clen >= 7 { 12 } else if clen == 6 { 20 } else { 45 }
            } else {
                if clen >= 9 { 10 } else if clen >= 7 { 20 } else if clen == 6 { 60 } else { 150 }
            }
        };

        let solo_ok = |w: &str, rfr: u32, fr: u32, eb: f32| -> bool {
            if eb < 0.70 {
                if clen == 6 && w.chars().count() > clen && eb >= 0.35 { return rfr >= 6; }
                return clen >= 5 && rfr >= d2_min_rfr(eb);
            }
            if clen == 4 && w.chars().count() <= 3 && eb < 2.2 { return rfr >= 1500; }
            let min_solo = if eb >= 0.9 && clen >= 5 { 5 } else { 25 };
            fr >= min_solo
        };

        pool.retain(|(w, _, fr, eb)| solo_ok(w, self.raw_freq(w), *fr, *eb));
        if pool.len() <= 1 {
            if let Some((ref w, _, _, eb)) = pool.first() {
                if self.core.is_some() && (w.contains(' ') || *eb < 0.90) {
                    let pair = vec![low.to_string(), w.clone()];
                    let sc = self.core_score_candidates(prefix_before, &pair);
                    let min_gain = if w.contains(' ') { 1.2 } else { 3.0 };
                    if sc[1] - sc[0] < min_gain {
                        return Vec::new();
                    }
                }
            }
            return pool.into_iter().map(|(word, _, _, edit)| Candidate {
                word, edit, core: 0.0, phrase: 0.0, probability: 1.0,
            }).collect();
        }

        let words: Vec<String> = pool.iter().map(|x| x.0.clone()).collect();
        let lm_s = self.core_score_candidates(prefix_before, &words);
        let pro_active = self.use_pro && self.phrase_pro.is_some();
        let mut ranked = Vec::with_capacity(words.len());
        if pro_active {
            let pro_s = self.phrase_pro.as_mut().unwrap().score_candidates(prefix_before, &words);
            for (i, (word, _, _, edit)) in pool.into_iter().enumerate() {
                let phrase = pro_s[i];
                let core = lm_s[i];
                let row = crate::rank::features(self, low, &word, edit, core, phrase, false);
                #[cfg(test)]
                crate::rank::trace(&word, &row);
                ranked.push(Candidate { word, edit, core, phrase, probability: crate::rank::score_pro(&row) });
            }
        } else {
            let heads: Vec<_> = words.iter().map(|w| w.split_once(' ').map_or(w.as_str(), |x| x.0).to_owned()).collect();
            let (ph_s, ph_unk) = self.phrase_score_words(prefix_before, &heads);
            for (i, (word, _, _, edit)) in pool.into_iter().enumerate() {
                let phrase_hit = ph_s.get(&heads[i]).copied();
                let phrase_is_unk = phrase_hit.is_none();
                let phrase = phrase_hit.unwrap_or(ph_unk);
                let core = lm_s[i];
                let row = crate::rank::features(self, low, &word, edit, core, phrase, phrase_is_unk);
                #[cfg(test)]
                crate::rank::trace(&word, &row);
                ranked.push(Candidate { word, edit, core, phrase, probability: crate::rank::score(&row) });
            }
        }
        crate::rank::normalize(&mut ranked);
        ranked
    }

    pub fn is_productive_diminutive(&self, low: &str) -> bool {
        let clen = low.chars().count();
        if clen < 6 { return false; }
        for suf in ["очек", "ечек", "енький", "енькая", "енькое", "енькие", "ушка", "ушку", "ушке", "чик", "ика", "ику", "ике", "ики", "ик"] {
            if let Some(stem) = low.strip_suffix(suf) {
                if stem.chars().count() >= 4 && self.raw_freq(stem) >= 200 {
                    return true;
                }
            }
        }
        false
    }

    #[allow(dead_code)]
    pub fn inspect_next_json(&mut self, line: &str) -> String {
        let mut chars_json = String::from("[");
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
                let ch = self.core_i2c[i];
                if is_ru_letter(ch) || ch == ' ' {
                    probs.push((ch, p));
                }
            }
            probs.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            for (idx, (ch, p)) in probs.iter().enumerate() {
                if idx > 0 { chars_json.push(','); }
                let cs = if *ch == ' ' { " ".to_string() } else { ch.to_string() };
                chars_json.push_str(&format!("[\"{}\",{:.4}]", cs, p));
            }
        }
        chars_json.push(']');

        let mut words_json = String::from("[");
        let mut toks_json = String::from("[");
        if self.phrase.is_some() && !line.trim().is_empty() {
            let ids = self.phrase_tokenize(line);
            for (idx, &tid) in ids.iter().enumerate() {
                if idx > 0 { toks_json.push(','); }
                let label = if tid == 0 { "<BOS>" } else if tid == 2 { "<UNK>" } else if tid == 3 { "<NUM>" } else { self.phrase_vocab.get(tid).map_or("?", |s| s.as_str()) };
                toks_json.push_str(&format!("[\"{}\",{}]", label.replace('"', ""), tid));
            }
            let p = self.phrase.as_mut().unwrap();
            let last = ids.len() - 1;
            for (pos, &tid) in ids.iter().enumerate() { p.step_token(tid, pos, pos == last); }
            let logits = &p.logits;
            let mut m = f32::NEG_INFINITY;
            for &v in logits { if v > m { m = v; } }
            let mut sum_e = 0.0f32;
            for &v in logits { sum_e += (v - m).exp(); }
            let mut topw: Vec<(usize, f32)> = Vec::new();
            for i in 4..logits.len() {
                if self.phrase_word_mask[i] {
                    let pr = (logits[i] - m).exp() / sum_e;
                    if pr >= 0.005 { topw.push((i, pr)); }
                }
            }
            topw.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            for (idx, &(tid, pr)) in topw.iter().take(6).enumerate() {
                if idx > 0 { words_json.push(','); }
                let w = if self.eyo_enabled { self.phrase_vocab[tid].clone() } else { norm_ru(&self.phrase_vocab[tid]) };
                words_json.push_str(&format!("[\"{}\",{:.4}]", w, pr));
            }
        }
        words_json.push(']');
        toks_json.push(']');
        format!("{{\"entropy\":{:.3},\"chars\":{},\"words\":{},\"tokens\":{}}}", entropy, chars_json, words_json, toks_json)
    }

    #[allow(dead_code)]
    pub fn inspect_fix_json(&mut self, prefix_before: &str, word: &str) -> String {
        let raw_low = norm_keep_yo(word);
        let low = norm_ru(word);
        if let Some((rep, conf)) = self.check_hyphen_grammar(&low) {
            return format!("{{\"kind\":\"grammar\",\"rule\":\"hyphen\",\"winner\":\"{}\",\"conf\":{},\"cands\":[{{\"w\":\"{}\",\"eb\":3.0,\"core\":0,\"phr\":0,\"prob\":0.99}}]}}", rep, conf, rep);
        }
        if self.is_valid(&low) {
            if low.chars().count() >= 6 && (low.ends_with("тся") || low.ends_with("ться")) {
                let twin = if low.ends_with("ться") { format!("{}тся", &low[..low.len() - "ться".len()]) } else { format!("{}ться", &low[..low.len() - "тся".len()]) };
                if self.is_valid(&twin) && self.core.is_some() {
                    let pair = vec![low.clone(), twin.clone()];
                    let lm_s = self.core_score_candidates(prefix_before, &pair);
                    let (ph_s, ph_unk) = self.phrase_score_words(prefix_before, &pair);
                    let p0 = if !ph_s.is_empty() { ph_s.get(&low).copied().unwrap_or(ph_unk) } else { 0.0 };
                    let p1 = if !ph_s.is_empty() { ph_s.get(&twin).copied().unwrap_or(ph_unk) } else { 0.0 };
                    let s0 = lm_s[0] + 0.35 * p0;
                    let s1 = lm_s[1] + 0.35 * p1;
                    let margin = s1 - s0;
                    let pr1 = 1.0 / (1.0 + (-margin).exp());
                    let winner = if margin >= 1.75 { &twin } else { &low };
                    return format!("{{\"kind\":\"tsya\",\"winner\":\"{}\",\"margin\":{:.2},\"thr\":1.75,\"cands\":[{{\"w\":\"{}\",\"eb\":0,\"core\":{:.2},\"phr\":{:.2},\"prob\":{:.3}}},{{\"w\":\"{}\",\"eb\":0,\"core\":{:.2},\"phr\":{:.2},\"prob\":{:.3}}}]}}",
                        winner, margin, twin, lm_s[1], p1, pr1, low, lm_s[0], p0, 1.0 - pr1);
                }
            }
            if raw_low == "все" {
                return r#"{"kind":"context","winner":"все","cands":[]}"#.to_string();
            }
            if let Some(yo) = self.eyo_ctx.get(&fnv64(&raw_low)).cloned() {
                if self.phrase.is_some() && !prefix_before.trim().is_empty() {
                    if let (Some(&te), Some(&ty)) = (self.phrase_w2i.get(&fnv64(&raw_low)), self.phrase_w2i.get(&fnv64(&yo))) {
                        if te != ty && self.phrase_forward(prefix_before, false) {
                            let p = self.phrase.as_mut().unwrap();
                            let hv = p.final_norm_into_h().to_vec();
                            let le = p.tok.dot_row_f32(te, &hv);
                            let lyo = p.tok.dot_row_f32(ty, &hv);
                            let thr = 0.8;
                            let margin = lyo - le;
                            let pr_yo = 1.0 / (1.0 + (-(margin - thr)).exp());
                            let winner = if margin >= thr { &yo } else { &raw_low };
                            return format!("{{\"kind\":\"eyo\",\"winner\":\"{}\",\"margin\":{:.2},\"thr\":{:.2},\"cands\":[{{\"w\":\"{}\",\"eb\":0,\"core\":0,\"phr\":{:.2},\"prob\":{:.3}}},{{\"w\":\"{}\",\"eb\":0,\"core\":0,\"phr\":{:.2},\"prob\":{:.3}}}]}}",
                                winner, margin, thr, yo, lyo, pr_yo, raw_low, le, 1.0 - pr_yo);
                        }
                    }
                }
            }
            return format!("{{\"kind\":\"valid\",\"winner\":\"{}\",\"cands\":[]}}", word);
        }
        let rows = self.rank_typos(prefix_before, &low);
        if rows.is_empty() { return r#"{"kind":"none","cands":[]}"#.to_string(); }
        let winner = crate::rank::choose(&rows).map_or(low, |(w, _)| w);
        let items: Vec<_> = rows.iter().map(|r| format!(
            r#"{{"w":"{}","eb":{:.2},"core":{:.2},"phr":{:.2},"prob":{:.3}}}"#,
            r.word, r.edit, r.core, r.phrase, r.probability
        )).collect();
        format!(r#"{{"kind":"typo","winner":"{}","cands":[{}]}}"#, winner, items.join(","))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn shared_prefix_matches_separate_scoring() {
        let mut engine = RuEngine::empty();
        let Ok(data) = std::fs::read("../../engine/ru_core_nat.bin") else { return; };
        engine.load_core_bytes(&data);
        assert!(engine.core.is_some());
        let words = ["полезно", "полезный", "по", "полет", "по делу", "полезно"].map(String::from);
        for prefix in ["", "это ", "это очень ", "это ", "почему "] {
            let scores = engine.core_score_candidates(prefix, &words);
            for (i, w) in words.iter().enumerate() {
                let mut fresh = RuEngine::empty();
                fresh.load_core_bytes(&data);
                let reference = fresh.core_score_candidates(prefix, std::slice::from_ref(w));
                assert_eq!(scores[i], reference[0]);
            }
        }
    }

    #[test]
    fn new_edit_families() {
        let mut engine = RuEngine::empty();
        let Ok(dict_bytes) = std::fs::read("../../engine/ru_dict_nat.bin") else { return; };
        engine.load_dict_bytes(&dict_bytes);
        for typo in ["пргрмма", "ппогрмма", "ппогрсмма", "прогарммс"] {
            assert!(engine.collect_candidates(typo).contains_key("программа"), "{typo}");
        }
    }
}
