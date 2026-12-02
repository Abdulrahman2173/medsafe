import test from "node:test";
import assert from "node:assert/strict";
import { toggle, summary, isEmergency, canSendTranscript, dir, STRINGS } from "../src/logic.js";

const buttons = [{ key: "headache", ar: "صداع", en: "Headache" }, { key: "fever", ar: "حمى", en: "Fever" }, { key: "emergency", ar: "طارئ", en: "Emergency" }];

test("button selection toggles on and off", () => {
  assert.deepEqual(toggle([], "fever"), ["fever"]);
  assert.deepEqual(toggle(["fever"], "fever"), []);
});
test("multi-selection keeps order and no duplicates", () => {
  let s = [];
  for (const k of ["headache", "fever", "headache", "headache"]) s = toggle(s, k);
  assert.deepEqual(s, ["fever", "headache"]);
  assert.equal(new Set(s).size, s.length);
});
test("summary shows labels in the chosen language", () => {
  assert.deepEqual(summary(["headache", "fever"], buttons, "ar"), ["صداع", "حمى"]);
  assert.deepEqual(summary(["headache", "nope"], buttons, "en"), ["Headache"]);
});
test("emergency detection", () => { assert.equal(isEmergency(["fever", "emergency"]), true); assert.equal(isEmergency(["fever"]), false); });
test("speech-to-text needs confirmation and text", () => {
  assert.equal(canSendTranscript({ text: "hello", confirmed: false }), false);
  assert.equal(canSendTranscript({ text: "  ", confirmed: true }), false);
  assert.equal(canSendTranscript({ text: "hello", confirmed: true }), true);
});
test("Arabic is RTL, English LTR", () => { assert.equal(dir("ar"), "rtl"); assert.equal(dir("en"), "ltr"); });
test("every UI string exists in both languages", () => {
  assert.deepEqual(Object.keys(STRINGS.ar).sort(), Object.keys(STRINGS.en).sort());
  for (const l of ["ar", "en"]) for (const v of Object.values(STRINGS[l])) assert.ok(v.length > 0);
});
test("notice says communication only", () => { assert.match(STRINGS.en.notice, /does not recommend/); });
