//! Wait for the right neighbour before changing все. The model learns from
//! explicitly dotted examples and treats ordinary е as an uncertain label.
use crate::fixer::{is_ru_letter, norm_ru};
use std::collections::HashMap;
use std::sync::OnceLock;

fn weight(key: &str) -> f32 {
    static MODEL: OnceLock<HashMap<&str, f32>> = OnceLock::new();
    let weights = MODEL.get_or_init(|| {
        include_str!("vsyo.tsv")
            .lines()
            .map(|line| {
                let (key, value) = line.split_once('\t').unwrap();
                (key, value.parse().unwrap())
            })
            .collect()
    });
    weights.get(key).copied().unwrap_or_default()
}

pub fn confidence(prefix: &str, word: &str) -> i32 {
    let mut left = prefix.split_whitespace().rev();
    if left.next().unwrap_or("").to_lowercase() != "все" {
        return 0;
    }
    let mut prev = norm_ru(left.next().unwrap_or(""));
    if !prev.chars().all(is_ru_letter) {
        prev.clear();
    }
    let w = norm_ru(word);
    if w.is_empty() || !w.chars().all(is_ru_letter) {
        return 0;
    }
    // A plural subject can govern the adverb that follows: мы все хорошо знаем.
    if matches!(prev.as_str(), "мы" | "вы" | "они")
        && !matches!(w.as_str(), "равно" | "время" | "же" | "таки")
    {
        return 0;
    }

    let mut context = weight(&format!("l{prev}"));
    // Normalized Russian letters take exactly two UTF-8 bytes.
    if prev.len() >= 6 {
        context += weight(&format!("p{}", &prev[prev.len() - 4..]));
    }
    let mut right = weight("bias") + weight(&format!("r{w}"));
    for n in 1..5.min(w.len() / 2) {
        right += weight(&format!("s{}", &w[w.len() - 2 * n..]));
    }
    let logit = right + context.clamp(-2.0, 1.3);
    let cutoff = if matches!(
        w.as_str(),
        "в" | "на" | "и" | "с" | "по" | "не" | "у" | "к" | "за" | "как" | "что"
    ) {
        2.25
    } else {
        1.2
    };
    if logit < cutoff || right < 0.25 {
        return 0;
    }
    (100.0 / (1.0 + (-logit).exp())).round().min(99.0) as i32
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn context() {
        for next in ["хорошо", "ещё", "работает", "было", "равно", "получилось"]
        {
            assert!(confidence("Все ", next) > 0, "{}", next);
        }
        for next in ["люди", "друзья", "вопросы", "говорят", "хотят", "ушли"]
        {
            assert_eq!(confidence("все ", next), 0, "{}", next);
        }
        assert_eq!(confidence("Мы все ", "хорошо"), 0);
        assert_eq!(confidence("Всё ", "хорошо"), 0);
    }
}
