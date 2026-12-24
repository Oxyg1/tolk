//! Compact read-only flat indices replacing heap-heavy HashMap<u64, Vec<...>> & Vec<String>.
//! Bit-identical lookups via binary search over contiguous arrays, cutting RAM by ~3-4x.
use std::ops::Index;

#[derive(Default)]
pub struct FlatWords {
    buf: String,
    offs: Vec<u32>,
}

impl FlatWords {
    pub fn with_capacity(n_words: usize, est_bytes: usize) -> Self {
        let mut offs = Vec::with_capacity(n_words + 1);
        offs.push(0);
        Self { buf: String::with_capacity(est_bytes), offs }
    }

    #[inline]
    pub fn push(&mut self, s: &str) {
        if self.offs.is_empty() {
            self.offs.push(0);
        }
        self.buf.push_str(s);
        self.offs.push(self.buf.len() as u32);
    }

    #[inline]
    pub fn len(&self) -> usize {
        self.offs.len().saturating_sub(1)
    }

    pub fn shrink_to_fit(&mut self) {
        self.buf.shrink_to_fit();
        self.offs.shrink_to_fit();
    }
}

impl Index<usize> for FlatWords {
    type Output = str;
    #[inline]
    fn index(&self, idx: usize) -> &str {
        let a = self.offs[idx] as usize;
        let b = self.offs[idx + 1] as usize;
        &self.buf[a..b]
    }
}

#[derive(Default)]
pub struct FlatSetU64 {
    keys: Vec<u64>,
}

impl FlatSetU64 {
    pub fn from_vec(mut v: Vec<u64>) -> Self {
        v.sort_unstable();
        v.dedup();
        v.shrink_to_fit();
        Self { keys: v }
    }

    #[inline]
    pub fn contains(&self, key: &u64) -> bool {
        self.keys.binary_search(key).is_ok()
    }

    #[inline]
    pub fn is_empty(&self) -> bool {
        self.keys.is_empty()
    }
}

#[derive(Default)]
pub struct FlatMapU32 {
    keys: Vec<u64>,
    vals: Vec<u32>,
}

impl FlatMapU32 {
    pub fn from_pairs(mut pairs: Vec<(u64, u32)>) -> Self {
        pairs.sort_by_key(|&(k, _)| k);
        let mut keys = Vec::with_capacity(pairs.len());
        let mut vals = Vec::with_capacity(pairs.len());
        for (k, v) in pairs {
            if keys.last() == Some(&k) {
                *vals.last_mut().unwrap() = v;
            } else {
                keys.push(k);
                vals.push(v);
            }
        }
        keys.shrink_to_fit();
        vals.shrink_to_fit();
        Self { keys, vals }
    }

    #[inline]
    pub fn get(&self, key: &u64) -> Option<u32> {
        self.keys.binary_search(key).ok().map(|i| self.vals[i])
    }
}

#[derive(Default)]
pub struct FlatIndex {
    keys: Vec<u64>,
    offs: Vec<u32>,
    vals: Vec<u32>,
}

impl FlatIndex {
    pub fn from_pairs(mut pairs: Vec<(u64, u32)>, cap_per_key: usize) -> Self {
        pairs.sort_unstable();
        let mut keys = Vec::new();
        let mut offs = Vec::new();
        let mut vals = Vec::with_capacity(pairs.len());
        let mut cur_key: Option<u64> = None;
        let mut emitted = 0usize;
        for (k, v) in pairs {
            if cur_key != Some(k) {
                cur_key = Some(k);
                keys.push(k);
                offs.push(vals.len() as u32);
                emitted = 0;
            }
            if emitted < cap_per_key {
                vals.push(v);
                emitted += 1;
            }
        }
        offs.push(vals.len() as u32);
        keys.shrink_to_fit();
        offs.shrink_to_fit();
        vals.shrink_to_fit();
        Self { keys, offs, vals }
    }

    #[inline]
    pub fn get(&self, key: &u64) -> Option<&[u32]> {
        let i = self.keys.binary_search(key).ok()?;
        Some(&self.vals[self.offs[i] as usize..self.offs[i + 1] as usize])
    }
}

#[derive(Default)]
pub struct FlatIndexU16 {
    keys: Vec<u64>,
    offs: Vec<u32>,
    vals: Vec<u16>,
}

impl FlatIndexU16 {
    pub fn from_pairs(mut pairs: Vec<(u64, u16)>) -> Self {
        pairs.sort_unstable();
        let mut keys = Vec::new();
        let mut offs = Vec::new();
        let mut vals = Vec::with_capacity(pairs.len());
        let mut cur_key: Option<u64> = None;
        for (k, v) in pairs {
            if cur_key != Some(k) {
                cur_key = Some(k);
                keys.push(k);
                offs.push(vals.len() as u32);
            }
            vals.push(v);
        }
        offs.push(vals.len() as u32);
        keys.shrink_to_fit();
        offs.shrink_to_fit();
        vals.shrink_to_fit();
        Self { keys, offs, vals }
    }

    #[inline]
    pub fn get(&self, key: &u64) -> Option<&[u16]> {
        let i = self.keys.binary_search(key).ok()?;
        Some(&self.vals[self.offs[i] as usize..self.offs[i + 1] as usize])
    }
}
