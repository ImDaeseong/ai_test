import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import test from 'node:test';

const root = new URL('..', import.meta.url).pathname.replace(/^\/(.:)/, '$1');
const imagePrompts = join(root, 'prompts', 'image_prompts');

test('every image prompt carries the project visual DNA and anti-defaults', () => {
  const files = readdirSync(imagePrompts).filter((name) => name.endsWith('.md'));
  assert.equal(files.length, 9);

  for (const name of files) {
    const prompt = readFileSync(join(imagePrompts, name), 'utf8');
    assert.match(prompt, /graphite-and-ink animation cel on matte black paper/);
    assert.match(prompt, /one split fracture line recurring as the signature motif/);
    assert.match(prompt, /no generic 35 mm film look/);
    assert.match(prompt, /no centered hero portrait/);
  }
});

test('the reusable character reference carries the same DNA contract', () => {
  const prompt = readFileSync(join(root, 'prompts', 'character_reference_prompt.md'), 'utf8');
  assert.match(prompt, /translucent crimson acetate fracture overlays/);
  assert.match(prompt, /no glossy 3D anime surface/);
});
