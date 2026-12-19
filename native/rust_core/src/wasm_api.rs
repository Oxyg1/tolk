//! Zero-dependency WebAssembly C-ABI exports for running our 100% original RU+EN
//! neural keyboard engine right inside Chrome / Edge / Firefox / Hugging Face Spaces!
#![cfg(target_arch = "wasm32")]

use std::alloc::{alloc, dealloc, Layout};
use std::slice;

use crate::fixer::{is_ru_word, norm_ru, RuEngine};

static mut ENG: Option<RuEngine> = None;
static mut RES_BUF: Vec<u8> = Vec::new();

fn eng_mut() -> &'static mut RuEngine {
    unsafe {
        let p = std::ptr::addr_of_mut!(ENG);
        if (*p).is_none() { *p = Some(RuEngine::empty()); }
        (*p).as_mut().unwrap()
    }
}

fn set_res(s: &str) -> u32 {
    unsafe {
        let b = &mut *std::ptr::addr_of_mut!(RES_BUF);
        b.clear();
        b.extend_from_slice(s.as_bytes());
        b.len() as u32
    }
}

fn str_from(ptr: *const u8, len: usize) -> &'static str {
    if ptr.is_null() || len == 0 { return ""; }
    unsafe { std::str::from_utf8(slice::from_raw_parts(ptr, len)).unwrap_or("") }
}

#[no_mangle]
pub extern "C" fn wasm_alloc(len: usize) -> *mut u8 {
    if len == 0 { return std::ptr::null_mut(); }
    let layout = Layout::from_size_align(len, 8).unwrap();
    unsafe { alloc(layout) }
}

#[no_mangle]
pub extern "C" fn wasm_free(ptr: *mut u8, len: usize) {
    if ptr.is_null() || len == 0 { return; }
    let layout = Layout::from_size_align(len, 8).unwrap();
    unsafe { dealloc(ptr, layout) }
}

#[no_mangle]
pub extern "C" fn wasm_res_ptr() -> *const u8 {
    unsafe { (*std::ptr::addr_of!(RES_BUF)).as_ptr() }
}

#[no_mangle]
pub extern "C" fn wasm_init() {
    unsafe { ENG = Some(RuEngine::empty()); }
}

#[no_mangle]
pub extern "C" fn wasm_load_blob(kind: u32, ptr: *const u8, len: usize) {
    if ptr.is_null() || len == 0 { return; }
    let bytes = unsafe { slice::from_raw_parts(ptr, len) };
    let e = eng_mut();
    match kind {
        1 => e.load_core_bytes(bytes),
        2 => e.load_phrase_bytes(bytes),
        3 => e.load_dict_bytes(bytes),
        4 => e.load_valid_bytes(bytes),
        5 => e.load_eyo_bytes(bytes),
        6 => e.load_guard_bytes(bytes),
        7 => e.en.load_core_bytes(bytes),
        8 => e.en.load_dict_bytes(bytes),
        _ => {}
    }
}

#[no_mangle]
pub extern "C" fn wasm_set_options(eyo: i32, grammar: i32, multi_word: i32) {
    let e = eng_mut();
    e.eyo_enabled = eyo != 0;
    e.grammar_enabled = grammar != 0;
    e.multi_word_enabled = multi_word != 0;
}

#[no_mangle]
pub extern "C" fn wasm_ru_is_valid(ptr: *const u8, len: usize) -> i32 {
    if eng_mut().is_valid(&norm_ru(str_from(ptr, len))) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn wasm_ru_freq(ptr: *const u8, len: usize) -> u32 {
    eng_mut().raw_freq(&norm_ru(str_from(ptr, len)))
}

#[no_mangle]
pub extern "C" fn wasm_vsyo(p: *const u8, pn: usize, w: *const u8, wn: usize) -> i32 {
    crate::vsyo::confidence(str_from(p, pn), str_from(w, wn))
}

#[no_mangle]
pub extern "C" fn wasm_ru_find_fix(p_ptr: *const u8, p_len: usize, w_ptr: *const u8, w_len: usize) -> u32 {
    let pref = str_from(p_ptr, p_len);
    let word = str_from(w_ptr, w_len);
    if let Some((nw, conf)) = eng_mut().find_fix(pref, word) {
        return set_res(&format!("{}|{}", nw, conf));
    }
    set_res("")
}

#[no_mangle]
pub extern "C" fn wasm_ru_fix_space_pair(
    pp_ptr: *const u8, pp_len: usize,
    pd_ptr: *const u8, pd_len: usize,
    pr_ptr: *const u8, pr_len: usize,
    c_ptr: *const u8, c_len: usize,
) -> u32 {
    let pref = str_from(pp_ptr, pp_len);
    let pd = str_from(pd_ptr, pd_len);
    let pr = str_from(pr_ptr, pr_len);
    let cur = str_from(c_ptr, c_len);
    if let Some((nw, conf)) = crate::space_fix::fix_space_pair(eng_mut(), pref, pd, pr, cur) {
        return set_res(&format!("{}|{}", nw, conf));
    }
    set_res("")
}

#[no_mangle]
pub extern "C" fn wasm_ru_recheck_prev(
    pp_ptr: *const u8, pp_len: usize,
    pd_ptr: *const u8, pd_len: usize,
    c_ptr: *const u8, c_len: usize,
) -> u32 {
    let pref = str_from(pp_ptr, pp_len);
    let pd = str_from(pd_ptr, pd_len);
    let cur = str_from(c_ptr, c_len);
    if let Some((nw, conf)) = crate::right_ctx::recheck_prev(eng_mut(), pref, pd, cur) {
        return set_res(&format!("{}|{}", nw, conf));
    }
    set_res("")
}

#[no_mangle]
pub extern "C" fn wasm_ru_reset_ambig() {
    eng_mut().reset_ambig();
}

#[no_mangle]
pub extern "C" fn wasm_ru_complete(l_ptr: *const u8, l_len: usize, w_ptr: *const u8, w_len: usize) -> u32 {
    let line_s = str_from(l_ptr, l_len);
    let w_s = str_from(w_ptr, w_len);
    let e = eng_mut();
    if w_s.is_empty() && line_s.ends_with(' ') {
        let (nw, p) = e.phrase_predict_next(line_s);
        let (_, _, top3) = e.core_complete_word(line_s, "");
        let mut ts = String::new();
        for (i, (ch, pc)) in top3.iter().enumerate() { if i > 0 { ts.push(','); } ts.push(*ch); ts.push(':'); ts.push_str(&pc.to_string()); }
        return set_res(&format!("N|{}|{}|{}", nw, (p * 100.0).round() as i32, ts));
    }
    let wlow = norm_ru(w_s);
    if wlow.chars().count() < 2 || !is_ru_word(&wlow) { return set_res(""); }
    let pref = if line_s.len() >= w_s.len() { &line_s[..line_s.len() - w_s.len()] } else { "" };
    let (ph_s, ph_p) = e.phrase_complete_prefix(pref, &wlow);
    let (ch_s, ch_p, top3) = e.core_complete_word(line_s, &wlow);
    let (bs, bp) = if !ph_s.is_empty() && ph_s == ch_s { (ph_s, (ph_p.max(ch_p) + 0.12).min(0.99)) }
        else if !ph_s.is_empty() && (ph_p >= 0.62 || ch_s.is_empty()) { (ph_s, ph_p) }
        else if !ch_s.is_empty() && ch_p >= 0.48 { (ch_s, ch_p) }
        else { (String::new(), 0.0) };
    let mut ts = String::new();
    for (i, (ch, pc)) in top3.iter().enumerate() { if i > 0 { ts.push(','); } ts.push(*ch); ts.push(':'); ts.push_str(&pc.to_string()); }
    set_res(&format!("M|{}|{}|{}", bs, (bp * 100.0).round() as i32, ts))
}

#[no_mangle]
pub extern "C" fn wasm_ru_guard(l_ptr: *const u8, l_len: usize) -> f32 {
    let s = str_from(l_ptr, l_len);
    eng_mut().guard.as_ref().map_or(0.0, |g| g.score(s))
}

#[no_mangle]
pub extern "C" fn wasm_ru_guard_thr() -> f32 {
    eng_mut().guard.as_ref().map_or(0.90, |g| g.threshold)
}

#[no_mangle]
pub extern "C" fn wasm_en_is_valid(w_ptr: *const u8, w_len: usize) -> i32 {
    let w = str_from(w_ptr, w_len).to_lowercase();
    if eng_mut().en.is_valid(&w) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn wasm_en_find_fix(p_ptr: *const u8, p_len: usize, w_ptr: *const u8, w_len: usize) -> u32 {
    let pref = str_from(p_ptr, p_len);
    let word = str_from(w_ptr, w_len);
    if let Some((nw, conf)) = eng_mut().en.find_fix(pref, word) {
        return set_res(&format!("{}|{}", nw, conf));
    }
    set_res("")
}

#[no_mangle]
pub extern "C" fn wasm_en_complete(l_ptr: *const u8, l_len: usize, w_ptr: *const u8, w_len: usize) -> u32 {
    let line_s = str_from(l_ptr, l_len);
    let w_s = str_from(w_ptr, w_len).to_lowercase();
    let (suf, prob, top3) = eng_mut().en.complete_word(line_s, &w_s);
    let mut ts = String::new();
    for (i, (ch, pc)) in top3.iter().enumerate() {
        if i > 0 { ts.push(','); }
        ts.push(*ch); ts.push(':'); ts.push_str(&pc.to_string());
    }
    set_res(&format!("M|{}|{}|{}", suf, (prob * 100.0).round() as i32, ts))
}

#[no_mangle]
pub extern "C" fn wasm_ready_flags() -> i32 {
    let e = eng_mut();
    let mut f = 0;
    if e.core.is_some() { f |= 1; }
    if e.phrase.is_some() { f |= 2; }
    if e.guard.is_some() { f |= 4; }
    if !e.valid_hashes.is_empty() { f |= 8; }
    if !e.eyo_safe.is_empty() { f |= 16; }
    if e.en.core.is_some() { f |= 32; }
    f
}

#[no_mangle]
pub extern "C" fn wasm_inspect_next(l_ptr: *const u8, l_len: usize, is_ru: i32) -> u32 {
    let line = str_from(l_ptr, l_len);
    let e = eng_mut();
    let json = if is_ru != 0 { e.inspect_next_json(line) } else { e.en.inspect_next_json(line) };
    set_res(&json)
}

#[no_mangle]
pub extern "C" fn wasm_inspect_fix(p_ptr: *const u8, p_len: usize, w_ptr: *const u8, w_len: usize) -> u32 {
    let pref = str_from(p_ptr, p_len);
    let word = str_from(w_ptr, w_len);
    let json = eng_mut().inspect_fix_json(pref, word);
    set_res(&json)
}
