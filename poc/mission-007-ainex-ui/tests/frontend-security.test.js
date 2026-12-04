import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const mainSource = readFileSync(new URL("../src/main.js", import.meta.url), "utf8");

test("dynamic memory, device, event, and metric data bypass HTML parsing", () => {
  const htmlTemplates = [
    ...mainSource.matchAll(/\.innerHTML\s*=\s*`([\s\S]*?)`/g),
  ];

  assert.ok(htmlTemplates.every(([, template]) => !template.includes("${")));
  assert.doesNotMatch(mainSource, /\.innerHTML\s*=\s*options\b/);
  assert.match(mainSource, /content\.textContent = String\(mem\.content \?\? ""\)/);
});

test("memory search debounces input and discards stale responses", () => {
  assert.match(
    mainSource,
    /memorySearchDebounce = setTimeout\([\s\S]*?searchMemories\(query\)[\s\S]*?, 250\)/,
  );
  assert.match(mainSource, /if \(requestId !== memoryRequestSequence\) return;/);
  assert.match(mainSource, /memoryRequestSequence \+= 1;/);
});
