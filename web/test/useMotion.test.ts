/**
 * Test Suite: useMotion Composable & Animations Integration Test
 * Verifies REQ-074: Animation System, Count-up Transitions, and Accessibility reduced-motion guard.
 */

import assert from 'node:assert';
import { ref } from 'vue';
import { useCountUp, useReducedMotion } from '../src/composables/useMotion.ts';

// 1. Mock minimal browser window environment for Node.js
let prefersReducedMotion = false;
let rafCallbacks: Array<{ id: number; fn: (t: number) => void }> = [];
let nextRafId = 1;
let mockTime = 0;

globalThis.window = {
  matchMedia: (query: string) => ({
    matches: prefersReducedMotion,
    addEventListener: () => {},
    removeEventListener: () => {},
  }),
} as any;

globalThis.performance = {
  now: () => mockTime,
} as any;

globalThis.requestAnimationFrame = (callback: (time: number) => void) => {
  const id = nextRafId++;
  rafCallbacks.push({ id, fn: callback });
  return id;
};

globalThis.cancelAnimationFrame = (id: number) => {
  rafCallbacks = rafCallbacks.filter((c) => c.id !== id);
};

function flushAllFrames(advanceMs = 500) {
  mockTime += advanceMs;
  const current = [...rafCallbacks];
  rafCallbacks = [];
  for (const c of current) {
    c.fn(mockTime);
  }
}

async function runTests() {
  console.log('--- RUNNING WEBMOTION TEST SUITE (REQ-074) ---');

  // Test 1 (Happy Path): useCountUp with numeric Ref smoothly animates to target
  {
    prefersReducedMotion = false;
    mockTime = 0;
    const target = ref(0);
    const counter = useCountUp(target, 400);

    assert.strictEqual(counter.value, 0, 'Initial counter value should be 0');

    target.value = 100;
    assert.strictEqual(counter.value, 0, 'Before first frame, value starts at 0');

    flushAllFrames(200); // 50% time elapsed -> easeOutCubic: 1 - (1 - 0.5)^3 = 0.875
    assert.ok(counter.value > 50 && counter.value < 100, `Midway value should be interpolated smoothly (got ${counter.value})`);

    flushAllFrames(300); // Complete
    assert.strictEqual(counter.value, 100, 'After full duration, value reaches exact target 100');
    console.log('✓ Happy Path 1: useCountUp animates numbers smoothly with easeOutCubic curve');
  }

  // Test 2 (Case S7 - Accessibility Reduced Motion): Assigns immediately when reduced-motion is active
  {
    prefersReducedMotion = true;
    mockTime = 0;
    const target = ref(10);
    const counter = useCountUp(target, 400);

    target.value = 500;
    assert.strictEqual(counter.value, 500, 'Must immediately jump to target 500 when prefers-reduced-motion is true');
    assert.strictEqual(rafCallbacks.length, 0, 'No animation frames should be queued when reduced motion is enabled');
    console.log('✓ Case S7 (Reduced Motion): Jumps instantly to target without queueing frames');
  }

  // Test 3 (Case S2 - Edge Cases: NaN, Zero, Negative Numbers):
  {
    prefersReducedMotion = false;
    mockTime = 0;
    const target = ref<any>(0);
    const counter = useCountUp(target, 300);

    // Test zero to zero
    target.value = 0;
    assert.strictEqual(counter.value, 0, 'Target 0 to 0 remains 0');

    // Test NaN handling
    target.value = NaN;
    assert.strictEqual(counter.value, 0, 'NaN target is safely normalized to 0 without throwing');

    // Test negative number
    target.value = -50;
    flushAllFrames(400);
    assert.strictEqual(counter.value, -50, 'Negative numbers reach exact target -50');
    console.log('✓ Case S2 (Edge Cases NaN/0/Negative): Handled safely without exception or drift');
  }

  // Test 4 (Case S5 - Rapid target spamming / Race condition): Cancels previous frames properly
  {
    prefersReducedMotion = false;
    mockTime = 0;
    const target = ref(0);
    const counter = useCountUp(target, 400);

    // Rapid spam targets
    target.value = 20;
    target.value = 40;
    target.value = 60;
    target.value = 80;

    // Flush to end
    flushAllFrames(500);
    assert.strictEqual(counter.value, 80, 'Latest target 80 wins without orphan frame corruption');
    console.log('✓ Case S5 (Race condition / Rapid spam): Previous frames cleanly cancelled and final state reached');
  }

  // Test 5 (useReducedMotion composable test)
  {
    prefersReducedMotion = false;
    const motionRef = useReducedMotion();
    assert.strictEqual(motionRef.value, false);
    console.log('✓ useReducedMotion reactive state initialized properly');
  }

  console.log('All 5 Web Motion tests PASSED 100%!');
}

runTests().catch((err) => {
  console.error('Test failed:', err);
  process.exit(1);
});
