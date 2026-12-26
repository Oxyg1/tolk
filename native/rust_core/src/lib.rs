mod abstention;
mod bpe;
mod compact;
mod vsyo;
mod rank;
mod right_ctx;
mod space_fix;
mod en_fixer;
mod fixer;
mod transformer;
#[cfg(target_arch = "wasm32")]
mod wasm_api;

#[cfg(not(target_arch = "wasm32"))]
use std::ffi::{CStr, CString};
#[cfg(not(target_arch = "wasm32"))]
use std::os::raw::c_char;
#[cfg(not(target_arch = "wasm32"))]
use std::path::Path;
#[cfg(not(target_arch = "wasm32"))]
use std::ptr;

#[cfg(not(target_arch = "wasm32"))]
use fixer::{fnv64, is_ru_word, norm_ru, RuEngine};

#[cfg(not(target_arch = "wasm32"))]
mod ffi_c {
    use super::*;

    fn read_str<'a>(p: *const c_char) -> &'a str {
    if p.is_null() { return ""; }
    unsafe { CStr::from_ptr(p).to_str().unwrap_or("") }
}

fn write_out(s: &str, out: *mut c_char, cap: i32) -> i32 {
    if out.is_null() || cap <= 1 { return 0; }
    let bytes = s.as_bytes();
    let n = bytes.len().min((cap as usize) - 1);
    unsafe {
        ptr::copy_nonoverlapping(bytes.as_ptr(), out as *mut u8, n);
        *out.add(n) = 0;
    }
    n as i32
}

#[no_mangle]
pub extern "C" fn ms_init(eng_dir: *const c_char) -> *mut RuEngine {
    let dir = read_str(eng_dir);
    if dir.is_empty() { return ptr::null_mut(); }
    Box::into_raw(Box::new(RuEngine::load(Path::new(dir))))
}

#[no_mangle]
pub extern "C" fn ms_free(eng: *mut RuEngine) {
    if !eng.is_null() {
        unsafe { drop(Box::from_raw(eng)); }
    }
}

#[no_mangle]
pub extern "C" fn ms_is_valid(eng: *const RuEngine, word: *const c_char) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &*eng };
    if e.is_valid(&norm_ru(read_str(word))) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn ms_freq(eng: *const RuEngine, word: *const c_char) -> u32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &*eng };
    e.raw_freq(&norm_ru(read_str(word)))
}

#[no_mangle]
pub extern "C" fn ms_learn_word(eng: *mut RuEngine, word: *const c_char) {
    if eng.is_null() { return; }
    let e = unsafe { &mut *eng };
    let nw = norm_ru(read_str(word).trim());
    if !nw.is_empty() { e.user_valid.insert(fnv64(&nw)); }
}

#[no_mangle]
pub extern "C" fn ms_unlearn_word(eng: *mut RuEngine, word: *const c_char) {
    if eng.is_null() { return; }
    let e = unsafe { &mut *eng };
    let nw = norm_ru(read_str(word).trim());
    if !nw.is_empty() { e.user_valid.remove(&fnv64(&nw)); }
}

#[no_mangle]
pub extern "C" fn ms_score_word(eng: *mut RuEngine, word: *const c_char) -> f32 {
    if eng.is_null() { return -99.0; }
    let e = unsafe { &mut *eng };
    let w = norm_ru(read_str(word));
    e.core_score_candidates("", &[w])[0]
}

#[no_mangle]
pub extern "C" fn ms_guard_score(eng: *const RuEngine, line: *const c_char) -> f32 {
    if eng.is_null() { return 0.0; }
    let e = unsafe { &*eng };
    e.guard.as_ref().map_or(0.0, |g| g.score(read_str(line)))
}

#[no_mangle]
pub extern "C" fn ms_guard_threshold(eng: *const RuEngine) -> f32 {
    if eng.is_null() { return 0.90; }
    let e = unsafe { &*eng };
    e.guard.as_ref().map_or(0.90, |g| g.threshold)
}

#[no_mangle]
pub extern "C" fn ms_vsyo(prefix: *const c_char, word: *const c_char) -> i32 {
    crate::vsyo::confidence(read_str(prefix), read_str(word))
}

/// Read-only preview with respect to the live typing context. Calls are
/// serialized with the runtime's other engine calls by NativeRussianEngine.
#[no_mangle]
pub extern "C" fn ms_pearl_preview(
    eng: *mut RuEngine, prefix: *const c_char, word: *const c_char,
    compare: i32, out: *mut c_char, cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let engine = unsafe { &mut *eng };
    let raw = read_str(word);
    let key = fnv64(&norm_ru(raw));
    let restore = compare != 0 && engine.user_valid.remove(&key);
    let result = engine.find_fix_stateless(read_str(prefix), raw);
    if restore { engine.user_valid.insert(key); }
    match result {
        Some((new_word, _)) => write_out(&new_word, out, cap),
        None => 0,
    }
}

#[no_mangle]
pub extern "C" fn ms_find_fix(
    eng: *mut RuEngine,
    prefix_before: *const c_char,
    word: *const c_char,
    out_buf: *mut c_char,
    cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    if let Some((new_w, conf)) = e.find_fix(read_str(prefix_before), read_str(word)) {
        let res = format!("{}|{}", new_w, conf);
        return write_out(&res, out_buf, cap);
    }
    0
}

#[no_mangle]
pub extern "C" fn ms_fix_space_pair(
    eng: *mut RuEngine,
    prefix_before_prev: *const c_char,
    prev_disp: *const c_char,
    prev_raw: *const c_char,
    cur: *const c_char,
    out_buf: *mut c_char,
    cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    if let Some((new_pair, conf)) = crate::space_fix::fix_space_pair(
        e,
        read_str(prefix_before_prev),
        read_str(prev_disp),
        read_str(prev_raw),
        read_str(cur),
    ) {
        let res = format!("{}|{}", new_pair, conf);
        return write_out(&res, out_buf, cap);
    }
    0
}

#[no_mangle]
pub extern "C" fn ms_recheck_prev(
    eng: *mut RuEngine,
    prefix_before_prev: *const c_char,
    prev_disp: *const c_char,
    cur_word: *const c_char,
    out_buf: *mut c_char,
    cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    if let Some((new_prev, conf)) = crate::right_ctx::recheck_prev(
        e,
        read_str(prefix_before_prev),
        read_str(prev_disp),
        read_str(cur_word),
    ) {
        let res = format!("{}|{}", new_prev, conf);
        return write_out(&res, out_buf, cap);
    }
    0
}

#[no_mangle]
pub extern "C" fn ms_reset_ambig(eng: *mut RuEngine) {
    if eng.is_null() { return; }
    let e = unsafe { &mut *eng };
    e.reset_ambig();
}

#[no_mangle]
pub extern "C" fn ms_complete(
    eng: *mut RuEngine,
    line: *const c_char,
    word: *const c_char,
    out_buf: *mut c_char,
    cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    let line_s = read_str(line);
    let w_s = read_str(word);

    // 1. Whole next-word prediction right after Space (+ top-3 next chars for live RGB!)
    if w_s.is_empty() && line_s.ends_with(' ') {
        let (nw, p) = e.phrase_predict_next(line_s);
        let (_, _, top3) = e.core_complete_word(line_s, "");
        let mut top_s = String::new();
        for (i, (ch, pc)) in top3.iter().enumerate() {
            if i > 0 { top_s.push(','); }
            top_s.push(*ch); top_s.push(':'); top_s.push_str(&pc.to_string());
        }
        let res = format!("N|{}|{}|{}", nw, (p * 100.0).round() as i32, top_s);
        return write_out(&res, out_buf, cap);
    }

    // 2. Mid-word dual-scale completion (RuPhrase + RuCore v2)
    let wlow = norm_ru(w_s);
    if wlow.chars().count() < 2 || !is_ru_word(&wlow) { return 0; }
    let pref_before = if line_s.len() >= w_s.len() { &line_s[..line_s.len() - w_s.len()] } else { "" };
    let (ph_suf, ph_p) = e.phrase_complete_prefix(pref_before, &wlow);
    let (ch_suf, ch_p, top3) = e.core_complete_word(line_s, &wlow);

    let (best_suf, best_p) = if !ph_suf.is_empty() && ph_suf == ch_suf {
        (ph_suf, (ph_p.max(ch_p) + 0.12).min(0.99))
    } else if !ph_suf.is_empty() && (ph_p >= 0.62 || ch_suf.is_empty()) {
        (ph_suf, ph_p)
    } else if !ch_suf.is_empty() && ch_p >= 0.48 {
        (ch_suf, ch_p)
    } else {
        (String::new(), 0.0)
    };

    let mut top_s = String::new();
    for (i, (ch, pc)) in top3.iter().enumerate() {
        if i > 0 { top_s.push(','); }
        top_s.push(*ch); top_s.push(':'); top_s.push_str(&pc.to_string());
    }
    let res = format!("M|{}|{}|{}", best_suf, (best_p * 100.0).round() as i32, top_s);
    write_out(&res, out_buf, cap)
}

#[no_mangle]
pub extern "C" fn ms_ready_flags(eng: *const RuEngine) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &*eng };
    let mut f = 0;
    if e.core.is_some() { f |= 1; }
    if e.phrase.is_some() { f |= 2; }
    if e.guard.is_some() { f |= 4; }
    if !e.valid_hashes.is_empty() { f |= 8; }
    if !e.eyo_safe.is_empty() { f |= 16; }
    if e.en.core.is_some() { f |= 32; }
    if e.phrase_pro.is_some() { f |= 64; }
    if e.use_pro && e.phrase_pro.is_some() { f |= 128; }
    f
}

#[no_mangle]
pub extern "C" fn ms_load_pro(eng: *mut RuEngine, path: *const c_char) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    let p = read_str(path);
    if !p.is_empty() && e.load_pro_file(Path::new(p)) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn ms_set_pro_mode(eng: *mut RuEngine, enabled: i32) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    e.use_pro = enabled != 0 && e.phrase_pro.is_some();
    if e.use_pro { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn ms_set_options(eng: *mut RuEngine, eyo: i32, grammar: i32, multi_word: i32) {
    if eng.is_null() { return; }
    let e = unsafe { &mut *eng };
    e.eyo_enabled = eyo != 0;
    e.grammar_enabled = grammar != 0;
    e.multi_word_enabled = multi_word != 0;
}

#[no_mangle]
pub extern "C" fn ms_en_is_valid(eng: *const RuEngine, word: *const c_char) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &*eng };
    if e.en.is_valid(&read_str(word).to_lowercase()) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn ms_en_find_fix(
    eng: *mut RuEngine,
    prefix_before: *const c_char,
    word: *const c_char,
    out_buf: *mut c_char,
    cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    if let Some((new_w, conf)) = e.en.find_fix(read_str(prefix_before), read_str(word)) {
        let res = format!("{}|{}", new_w, conf);
        return write_out(&res, out_buf, cap);
    }
    0
}

#[no_mangle]
pub extern "C" fn ms_en_complete(
    eng: *mut RuEngine,
    line: *const c_char,
    word: *const c_char,
    out_buf: *mut c_char,
    cap: i32,
) -> i32 {
    if eng.is_null() { return 0; }
    let e = unsafe { &mut *eng };
    let line_s = read_str(line);
    let w_s = read_str(word).to_lowercase();
    let (suf, prob, top3) = e.en.complete_word(line_s, &w_s);
    let mut top_s = String::new();
    for (i, (ch, pc)) in top3.iter().enumerate() {
        if i > 0 { top_s.push(','); }
        top_s.push(*ch); top_s.push(':'); top_s.push_str(&pc.to_string());
    }
    let res = format!("M|{}|{}|{}", suf, (prob * 100.0).round() as i32, top_s);
    write_out(&res, out_buf, cap)
}

#[allow(dead_code)]
fn _keep_cstring() -> CString { CString::new("").unwrap() }
}
