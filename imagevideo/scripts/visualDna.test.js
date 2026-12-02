import assert from 'node:assert/strict';
import test from 'node:test';

import {createProductionPlan} from '../src/planner/generateProductionPlan.js';


test('production plan gives every image prompt the lyric-video visual DNA', () => {
  const plan = createProductionPlan({
    lyrics: 'first line\nsecond line',
    mood: 'reflective',
    genre: 'contemporary pop',
    visual_style: 'original kinetic typography',
  });

  assert.equal(plan.segments.length, 2);
  assert.equal(plan.project.visual_dna.mediumMaterial, 'torn thermal-paper strips layered with translucent acetate blocks');
  for (const segment of plan.segments) {
    assert.match(segment.image_prompt, /Visual medium\/material:/);
    assert.match(segment.image_prompt, /Composition grammar:/);
    assert.match(segment.image_prompt, /Signature motif:/);
    assert.match(segment.image_prompt, /no generic cinematic 35mm look/);
    assert.match(segment.image_prompt, /center 80% kept quiet for lyric typography/);
  }
});
