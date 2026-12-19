// Offline integration smoke test with the real web bridge and all bundled blobs.
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { TolkWasmEngine } from '../web-demo/engine.js';

const eng = new TolkWasmEngine();
const asset = name => readFile(new URL('../web-demo/assets/' + name, import.meta.url));
const { instance } = await WebAssembly.instantiate(await asset('tolk.wasm'), {});
eng.w = instance.exports;
eng.mem = eng.w.memory;
eng.w.wasm_init();
for (const [kind, name] of [[3,'ru_dict_nat'], [1,'ru_core_nat'], [2,'ru_phrase_nat'],
                             [5,'ru_eyo_nat'], [6,'ru_guard'], [7,'en_core_nat'], [8,'en_dict_nat']]) {
  const blob = await asset(name + '.bin');
  const ptr = eng._writeBytes(blob);
  eng.w.wasm_load_blob(kind, ptr, blob.length);
  eng.w.wasm_free(ptr, blob.length);
}
eng.ready = true;
eng.syncOptions();
assert.equal(eng.ruFindFix('', 'все'), null);
assert.equal(eng.checkPostPair('Все  ', 'ещё').newWord, 'Всё  ещё');
assert.equal(eng.checkPostPair('у меня все ', 'хорошо').newWord, 'всё хорошо');
assert.equal(eng.checkPostPair('пришли все ', 'друзья'), null);
assert.equal(eng.checkPostPair('мы все ', 'хорошо'), null);
assert.equal(eng.checkGuard('мой пин 4921').kind, 'secret');
assert.equal(eng.checkGuard('добрый день'), null);
for (const [typed, target] of [['првиет','привет'],['пргрмма','программа'],['ппогрсмма','программа']]) {
  const actual = eng.ruFindFix('', typed)?.newWord;
  assert.equal(actual, target, typed);
  assert.equal(eng.inspectFix('', typed).winner, actual);
}
eng.opts.eyo = false;
eng.syncOptions();
assert.equal(eng.checkPostPair('все ', 'хорошо'), null);
console.log('WASM OK', eng.w.wasm_ready_flags(), eng.w.wasm_ru_guard_thr());
