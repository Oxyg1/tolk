//! Zero-dependency INT8-direct SwiGLU + RoPE Transformer with KV-cache.
//! Auto-vectorizes cleanly under `-C target-cpu=native` (AVX2/AVX-512 on Ryzen 7500F).

pub struct QMat {
    pub rows: usize,
    pub cols: usize,
    pub q: Vec<i8>,
    pub s: Vec<f32>,
}

impl QMat {
    #[inline]
    pub fn dot_row_f32(&self, r: usize, x: &[f32]) -> f32 {
        let cols = self.cols;
        let row = &self.q[r * cols..(r + 1) * cols];
        let mut sum = 0.0f32;
        for j in 0..cols {
            sum += (row[j] as f32) * x[j];
        }
        sum * self.s[r]
    }

    #[inline]
    pub fn matvec(&self, x: &[f32], out: &mut [f32]) {
        let cols = self.cols;
        debug_assert_eq!(x.len(), cols);
        debug_assert_eq!(out.len(), self.rows);
        // Dynamic per-vector INT8 quantization -> lets Zen 4 AVX-512 / AVX2 VNNI crush i8*i8->i32!
        let mut max_a = 0.0f32;
        for &v in x {
            let av = v.abs();
            if av > max_a { max_a = av; }
        }
        if max_a < 1e-12 {
            for v in out.iter_mut() { *v = 0.0; }
            return;
        }
        let x_scale = max_a / 127.0f32;
        let inv_xs = 127.0f32 / max_a;
        let mut xq = [0i8; 2048];
        for j in 0..cols {
            xq[j] = (x[j] * inv_xs).round().clamp(-127.0, 127.0) as i8;
        }
        let xqs = &xq[..cols];
        let q = &self.q;
        let s = &self.s;
        for r in 0..self.rows {
            let row = &q[r * cols..(r + 1) * cols];
            let mut acc = 0i32;
            for j in 0..cols {
                acc += (row[j] as i32) * (xqs[j] as i32);
            }
            out[r] = (acc as f32) * (x_scale * s[r]);
        }
    }

    #[inline]
    pub fn embed_into(&self, tid: usize, out: &mut [f32]) {
        let cols = self.cols;
        let sc = self.s[tid];
        let row = &self.q[tid * cols..(tid + 1) * cols];
        for j in 0..cols {
            out[j] = (row[j] as f32) * sc;
        }
    }
}

pub struct Block {
    pub n1: Vec<f32>,
    pub qkv: QMat,
    pub proj: QMat,
    pub n2: Vec<f32>,
    pub w_gate: QMat,
    pub w_up: QMat,
    pub w_down: QMat,
}

pub struct Transformer {
    pub n_layers: usize,
    pub d_model: usize,
    pub n_heads: usize,
    pub head_dim: usize,
    pub d_ff: usize,
    pub max_seq: usize,
    #[allow(dead_code)]
    pub vocab_size: usize,
    pub vocab_raw: String,
    pub tok: QMat,
    pub blocks: Vec<Block>,
    pub norm_f: Vec<f32>,
    pub cos: Vec<f32>,
    pub sin: Vec<f32>,
    // Reusable scratch & KV cache (zero heap allocations per token!)
    pub k_cache: Vec<f32>,
    pub v_cache: Vec<f32>,
    x_buf: Vec<f32>,
    h_buf: Vec<f32>,
    qkv_buf: Vec<f32>,
    attn_out: Vec<f32>,
    proj_buf: Vec<f32>,
    gate_buf: Vec<f32>,
    up_buf: Vec<f32>,
    scores_buf: Vec<f32>,
    pub logits: Vec<f32>,
    // Only track tokens fed through forward_prefix. A speculative step
    // invalidates cached IDs from its position onwards.
    prefix_ids: Vec<usize>,
}


struct Cursor<'a> {
    buf: &'a [u8],
    pos: usize,
}

impl<'a> Cursor<'a> {
    fn new(buf: &'a [u8]) -> Self { Self { buf, pos: 0 } }
    fn read_u32(&mut self) -> Option<u32> {
        if self.pos + 4 > self.buf.len() { return None; }
        let v = u32::from_le_bytes(self.buf[self.pos..self.pos + 4].try_into().ok()?);
        self.pos += 4;
        Some(v)
    }
    fn read_f32_vec(&mut self, n: usize) -> Option<Vec<f32>> {
        let bytes = n * 4;
        if self.pos + bytes > self.buf.len() { return None; }
        let mut out = Vec::with_capacity(n);
        for chunk in self.buf[self.pos..self.pos + bytes].chunks_exact(4) {
            out.push(f32::from_le_bytes(chunk.try_into().ok()?));
        }
        self.pos += bytes;
        Some(out)
    }
    fn read_u8(&mut self) -> Option<u8> {
        if self.pos >= self.buf.len() { return None; }
        let v = self.buf[self.pos];
        self.pos += 1;
        Some(v)
    }
    fn read_qmat(&mut self, rows: usize, cols: usize, packed: bool) -> Option<QMat> {
        let qlen = rows * cols;
        let bpw = if packed { self.read_u8()? } else { 8 };
        let q: Vec<i8> = match bpw {
            8 => {
                if self.pos + qlen > self.buf.len() { return None; }
                let v = self.buf[self.pos..self.pos + qlen].iter().map(|&b| b as i8).collect();
                self.pos += qlen;
                v
            }
            6 => {
                let nbytes = (qlen * 6 + 7) / 8;
                if self.pos + nbytes > self.buf.len() { return None; }
                let src = &self.buf[self.pos..self.pos + nbytes];
                self.pos += nbytes;
                let mut v = Vec::with_capacity(qlen);
                let mut bit = 0usize;
                for _ in 0..qlen {
                    let bi = bit >> 3;
                    let sh = bit & 7;
                    let raw = (src[bi] as u16) | ((*src.get(bi + 1).unwrap_or(&0) as u16) << 8);
                    v.push((((raw >> sh) & 63) as i8) - 31);
                    bit += 6;
                }
                v
            }
            5 => {
                let nbytes = (qlen * 5 + 7) / 8;
                if self.pos + nbytes > self.buf.len() { return None; }
                let src = &self.buf[self.pos..self.pos + nbytes];
                self.pos += nbytes;
                let mut v = Vec::with_capacity(qlen);
                let mut bit = 0usize;
                for _ in 0..qlen {
                    let bi = bit >> 3;
                    let sh = bit & 7;
                    let raw = (src[bi] as u16) | ((*src.get(bi + 1).unwrap_or(&0) as u16) << 8);
                    v.push((((raw >> sh) & 31) as i8) - 15);
                    bit += 5;
                }
                v
            }
            _ => return None,
        };
        let s = self.read_f32_vec(rows)?;
        Some(QMat { rows, cols, q, s })
    }
}

#[inline]
fn rms_norm(x: &[f32], w: &[f32], out: &mut [f32]) {
    let mut ss = 0.0f32;
    for &v in x { ss += v * v; }
    let inv = 1.0f32 / (ss / (x.len() as f32) + 1e-5).sqrt();
    for i in 0..x.len() {
        out[i] = x[i] * inv * w[i];
    }
}

#[inline]
fn apply_rope_head(vec: &mut [f32], cos: &[f32], sin: &[f32]) {
    let half = vec.len() / 2;
    for j in 0..half {
        let x1 = vec[2 * j];
        let x2 = vec[2 * j + 1];
        let c = cos[j];
        let s = sin[j];
        vec[2 * j] = x1 * c - x2 * s;
        vec[2 * j + 1] = x1 * s + x2 * c;
    }
}

impl Transformer {
    pub fn load(bytes: &[u8], expected_magic: &[u8; 4]) -> Option<Self> {
        Self::load_inner(bytes, expected_magic, false)
    }

    pub fn load_packed(bytes: &[u8], expected_magic: &[u8; 4]) -> Option<Self> {
        Self::load_inner(bytes, expected_magic, true)
    }

    fn load_inner(bytes: &[u8], expected_magic: &[u8; 4], packed: bool) -> Option<Self> {
        if bytes.len() < 32 || &bytes[0..4] != expected_magic { return None; }
        let mut cur = Cursor::new(&bytes[4..]);
        let n_layers = cur.read_u32()? as usize;
        let d_model = cur.read_u32()? as usize;
        let n_heads = cur.read_u32()? as usize;
        let d_ff = cur.read_u32()? as usize;
        let max_seq = cur.read_u32()? as usize;
        let vocab_size = cur.read_u32()? as usize;
        let vocab_blen = cur.read_u32()? as usize;
        if cur.pos + vocab_blen > cur.buf.len() { return None; }
        let vocab_raw = String::from_utf8(cur.buf[cur.pos..cur.pos + vocab_blen].to_vec()).ok()?;
        cur.pos += vocab_blen;

        let tok = cur.read_qmat(vocab_size, d_model, packed)?;
        let mut blocks = Vec::with_capacity(n_layers);
        for _ in 0..n_layers {
            blocks.push(Block {
                n1: cur.read_f32_vec(d_model)?,
                qkv: cur.read_qmat(3 * d_model, d_model, packed)?,
                proj: cur.read_qmat(d_model, d_model, packed)?,
                n2: cur.read_f32_vec(d_model)?,
                w_gate: cur.read_qmat(d_ff, d_model, packed)?,
                w_up: cur.read_qmat(d_ff, d_model, packed)?,
                w_down: cur.read_qmat(d_model, d_ff, packed)?,
            });
        }
        let norm_f = cur.read_f32_vec(d_model)?;
        let head_dim = d_model / n_heads;
        let half = head_dim / 2;
        let mut cos = vec![0.0f32; max_seq * half];
        let mut sin = vec![0.0f32; max_seq * half];
        for p in 0..max_seq {
            for j in 0..half {
                let theta = 10000.0f32.powf(-((2 * j) as f32) / (head_dim as f32));
                let ang = (p as f32) * theta;
                cos[p * half + j] = ang.cos();
                sin[p * half + j] = ang.sin();
            }
        }
        let kv_len = n_layers * n_heads * max_seq * head_dim;
        Some(Self {
            n_layers, d_model, n_heads, head_dim, d_ff, max_seq, vocab_size, vocab_raw,
            tok, blocks, norm_f, cos, sin,
            k_cache: vec![0.0; kv_len],
            v_cache: vec![0.0; kv_len],
            x_buf: vec![0.0; d_model],
            h_buf: vec![0.0; d_model],
            qkv_buf: vec![0.0; 3 * d_model],
            attn_out: vec![0.0; d_model],
            proj_buf: vec![0.0; d_model],
            gate_buf: vec![0.0; d_ff],
            up_buf: vec![0.0; d_ff],
            scores_buf: vec![0.0; max_seq],
            logits: vec![0.0; vocab_size],
            prefix_ids: Vec::with_capacity(max_seq),
        })
    }


    pub fn forward_prefix(&mut self, ids: &[usize], compute_head: bool) {
        // Always recompute the final position: a speculative branch can change
        // x_buf and logits without touching the common prefix's K/V vectors.
        let last = ids.len() - 1;
        let shared = ids[..last].iter().zip(&self.prefix_ids)
            .take_while(|(a, b)| a == b).count();
        for (pos, &tid) in ids.iter().enumerate().skip(shared) {
            self.step_token(tid, pos, compute_head && pos == last);
            self.prefix_ids.push(tid);
        }
    }

    #[inline]
    pub fn step_token(&mut self, tid: usize, pos_in: usize, compute_head: bool) {
        let pos = if pos_in >= self.max_seq { self.max_seq - 1 } else { pos_in };
        self.prefix_ids.truncate(pos);
        let d = self.d_model;
        let nh = self.n_heads;
        let hd = self.head_dim;
        let half = hd / 2;
        let ms = self.max_seq;
        let inv_sqrt_d = 1.0f32 / (hd as f32).sqrt();
        let end = pos + 1;

        self.tok.embed_into(tid, &mut self.x_buf);
        let cos_p = &self.cos[pos * half..(pos + 1) * half];
        let sin_p = &self.sin[pos * half..(pos + 1) * half];

        for li in 0..self.n_layers {
            let blk = &self.blocks[li];
            rms_norm(&self.x_buf, &blk.n1, &mut self.h_buf);
            blk.qkv.matvec(&self.h_buf, &mut self.qkv_buf);

            for h in 0..nh {
                let q_off = h * hd;
                let k_off = d + h * hd;
                let v_off = 2 * d + h * hd;
                apply_rope_head(&mut self.qkv_buf[q_off..q_off + hd], cos_p, sin_p);
                apply_rope_head(&mut self.qkv_buf[k_off..k_off + hd], cos_p, sin_p);

                let base = (li * nh + h) * ms * hd;
                let kp = base + pos * hd;
                self.k_cache[kp..kp + hd].copy_from_slice(&self.qkv_buf[k_off..k_off + hd]);
                self.v_cache[kp..kp + hd].copy_from_slice(&self.qkv_buf[v_off..v_off + hd]);

                let qh = &self.qkv_buf[q_off..q_off + hd];
                let mut max_s = f32::NEG_INFINITY;
                for t in 0..end {
                    let ks = &self.k_cache[base + t * hd..base + (t + 1) * hd];
                    let mut dot = 0.0f32;
                    for j in 0..hd { dot += qh[j] * ks[j]; }
                    let s = dot * inv_sqrt_d;
                    self.scores_buf[t] = s;
                    if s > max_s { max_s = s; }
                }
                let mut sum_e = 0.0f32;
                for t in 0..end {
                    let e = (self.scores_buf[t] - max_s).exp();
                    self.scores_buf[t] = e;
                    sum_e += e;
                }
                let inv_e = 1.0f32 / sum_e;
                let out_h = &mut self.attn_out[h * hd..(h + 1) * hd];
                for j in 0..hd { out_h[j] = 0.0; }
                for t in 0..end {
                    let p = self.scores_buf[t] * inv_e;
                    let vs = &self.v_cache[base + t * hd..base + (t + 1) * hd];
                    for j in 0..hd { out_h[j] += p * vs[j]; }
                }
            }

            blk.proj.matvec(&self.attn_out, &mut self.proj_buf);
            for i in 0..d { self.x_buf[i] += self.proj_buf[i]; }

            rms_norm(&self.x_buf, &blk.n2, &mut self.h_buf);
            blk.w_gate.matvec(&self.h_buf, &mut self.gate_buf);
            blk.w_up.matvec(&self.h_buf, &mut self.up_buf);
            for i in 0..self.d_ff {
                let g = self.gate_buf[i];
                let silu = g / (1.0f32 + (-g.clamp(-20.0, 20.0)).exp());
                self.gate_buf[i] = silu * self.up_buf[i];
            }
            blk.w_down.matvec(&self.gate_buf, &mut self.proj_buf);
            for i in 0..d { self.x_buf[i] += self.proj_buf[i]; }
        }

        if compute_head {
            rms_norm(&self.x_buf, &self.norm_f, &mut self.h_buf);
            self.tok.matvec(&self.h_buf, &mut self.logits);
        }
    }

    #[inline]
    pub fn final_norm_into_h(&mut self) -> &[f32] {
        rms_norm(&self.x_buf, &self.norm_f, &mut self.h_buf);
        &self.h_buf
    }

    pub fn snap_pos(&self, pos: usize) -> (Vec<f32>, Vec<f32>) {
        let mut ks = Vec::with_capacity(self.n_layers * self.d_model);
        let mut vs = Vec::with_capacity(self.n_layers * self.d_model);
        for li in 0..self.n_layers {
            for h in 0..self.n_heads {
                let off = ((li * self.n_heads + h) * self.max_seq + pos) * self.head_dim;
                ks.extend_from_slice(&self.k_cache[off..off + self.head_dim]);
                vs.extend_from_slice(&self.v_cache[off..off + self.head_dim]);
            }
        }
        (ks, vs)
    }

    pub fn restore_pos(&mut self, pos: usize, snap: &(Vec<f32>, Vec<f32>)) {
        let mut idx = 0;
        for li in 0..self.n_layers {
            for h in 0..self.n_heads {
                let off = ((li * self.n_heads + h) * self.max_seq + pos) * self.head_dim;
                self.k_cache[off..off + self.head_dim].copy_from_slice(&snap.0[idx..idx + self.head_dim]);
                self.v_cache[off..off + self.head_dim].copy_from_slice(&snap.1[idx..idx + self.head_dim]);
                idx += self.head_dim;
            }
        }
    }
}

#[inline]
pub fn log_softmax(logits: &[f32], out: &mut [f32]) {
    let mut m = f32::NEG_INFINITY;
    for &v in logits { if v > m { m = v; } }
    let mut s = 0.0f32;
    for &v in logits { s += (v - m).exp(); }
    let lse = m + s.ln();
    for i in 0..logits.len() { out[i] = logits[i] - lse; }
}


#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nrp3_unpack_6bit_and_5bit_exact() {
        // Test 6-bit (-31..=31) roundtrip
        let vals6: Vec<i8> = (-31..=31).cycle().take(16).collect();
        let mut packed6 = vec![6u8];
        let mut acc: u32 = 0;
        let mut bits = 0u32;
        for &v in &vals6 {
            acc |= ((v + 31) as u32) << bits;
            bits += 6;
            while bits >= 8 {
                packed6.push((acc & 0xFF) as u8);
                acc >>= 8;
                bits -= 8;
            }
        }
        if bits > 0 { packed6.push(acc as u8); }
        for _ in 0..4 { packed6.extend_from_slice(&1.5f32.to_le_bytes()); }
        let mut cur = Cursor::new(&packed6);
        let qm6 = cur.read_qmat(4, 4, true).expect("q6 decode");
        assert_eq!(qm6.q, vals6);
        assert_eq!(qm6.s, vec![1.5; 4]);

        // Test 5-bit (-15..=15) roundtrip
        let vals5: Vec<i8> = (-15..=15).cycle().take(16).collect();
        let mut packed5 = vec![5u8];
        let (mut acc, mut bits) = (0u32, 0u32);
        for &v in &vals5 {
            acc |= ((v + 15) as u32) << bits;
            bits += 5;
            while bits >= 8 {
                packed5.push((acc & 0xFF) as u8);
                acc >>= 8;
                bits -= 8;
            }
        }
        if bits > 0 { packed5.push(acc as u8); }
        for _ in 0..4 { packed5.extend_from_slice(&0.25f32.to_le_bytes()); }
        let mut cur5 = Cursor::new(&packed5);
        let qm5 = cur5.read_qmat(4, 4, true).expect("q5 decode");
        assert_eq!(qm5.q, vals5);
        assert_eq!(qm5.s, vec![0.25; 4]);
    }
}
