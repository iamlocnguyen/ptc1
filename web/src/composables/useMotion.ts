import { ref, watch, onMounted, onUnmounted, isRef, getCurrentInstance, type Ref } from 'vue';

/**
 * Kiểm tra xem môi trường người dùng có yêu cầu giảm chuyển động không.
 */
export function useReducedMotion() {
  const prefersReduced = ref(false);

  if (typeof window !== 'undefined' && window.matchMedia) {
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    prefersReduced.value = mediaQuery.matches;

    const listener = (event: MediaQueryListEvent) => {
      prefersReduced.value = event.matches;
    };
    mediaQuery.addEventListener('change', listener);

    if (getCurrentInstance()) {
      onUnmounted(() => {
        mediaQuery.removeEventListener('change', listener);
      });
    }
  }

  return prefersReduced;
}

/**
 * Hiệu ứng đếm số mượt mà (Number Count-Up) không gây giật frame, tự động ngắt khi component unmount.
 * @param targetValue Giá trị số cần đạt tới (có thể là số hoặc Ref<number>)
 * @param duration Thời gian hoàn thành hiệu ứng (mặc định 450ms)
 */
export function useCountUp(
  targetValue: number | Ref<number>,
  duration = 450
) {
  const current = ref(isRef(targetValue) ? targetValue.value : targetValue);
  let animationFrameId: number | null = null;

  function animate(startVal: number, endVal: number) {
    if (animationFrameId !== null) {
      cancelAnimationFrame(animationFrameId);
      animationFrameId = null;
    }

    // Nếu người dùng bật prefers-reduced-motion hoặc giá trị không đổi -> gán ngay lập tức
    if (
      typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      current.value = endVal;
      return;
    }

    if (startVal === endVal || isNaN(endVal)) {
      current.value = isNaN(endVal) ? 0 : endVal;
      return;
    }

    const startTime = performance.now();

    function step(now: number) {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      // Easing out cubic: 1 - (1 - t)^3
      const easeProgress = 1 - Math.pow(1 - progress, 3);
      current.value = Math.round(startVal + (endVal - startVal) * easeProgress);

      if (progress < 1) {
        animationFrameId = requestAnimationFrame(step);
      } else {
        current.value = endVal;
        animationFrameId = null;
      }
    }

    animationFrameId = requestAnimationFrame(step);
  }

  if (isRef(targetValue)) {
    watch(
      targetValue,
      (newVal) => {
        const start = typeof current.value === 'number' ? current.value : 0;
        animate(start, newVal ?? 0);
      },
      { immediate: true, flush: 'sync' }
    );
  } else {
    if (getCurrentInstance()) {
      onMounted(() => {
        animate(0, targetValue);
      });
    } else {
      animate(0, targetValue);
    }
  }

  if (getCurrentInstance()) {
    onUnmounted(() => {
      if (animationFrameId !== null) {
        cancelAnimationFrame(animationFrameId);
        animationFrameId = null;
      }
    });
  }

  return current;
}
