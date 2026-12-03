#include <flutter/runtime_effect.glsl>

uniform vec2 uResolution;
uniform float uTime;
uniform float uWeatherType;
uniform float uFlash;
uniform vec2 uFlashOrigin;
uniform float uIsNight;

out vec4 fragColor;

const float PI = 3.14159265359;
const float TAU = 6.28318530718;

// Seamless periodic hash so drifting FBM clouds wrap 100% seamlessly at uTime 1.0 -> 0.0
float hash21(vec2 p) {
  p = fract(p * vec2(234.34, 435.345));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}

float pNoise(vec2 p, vec2 period) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  // Quintic C2 smoothstep for silky-soft interpolation with zero grid artifacts
  vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);

  vec2 i00 = mod(i, period);
  vec2 i10 = mod(i + vec2(1.0, 0.0), period);
  vec2 i01 = mod(i + vec2(0.0, 1.0), period);
  vec2 i11 = mod(i + vec2(1.0, 1.0), period);

  float a = hash21(i00);
  float b = hash21(i10);
  float c = hash21(i01);
  float d = hash21(i11);

  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

// 4-octave periodic FBM (fast for 60fps on mobile & web, silky smooth)
float fbmPeriodic(vec2 p, vec2 period) {
  float value = 0.0;
  float amp = 0.5;
  for (int i = 0; i < 4; i++) {
    value += amp * pNoise(p, period);
    p *= 2.0;
    period *= 2.0;
    amp *= 0.5;
  }
  return value;
}

vec3 renderSunny(vec2 uv, vec2 aspectUv, float aspect, float t) {
  // Bright luminous golden-hour / clear sky palette
  vec3 skyTopLeft = vec3(0.32, 0.62, 0.87);    // Clear sky blue
  vec3 skyMid     = vec3(0.47, 0.72, 0.89);    // Airy horizon blue
  vec3 skyWarm    = vec3(0.92, 0.73, 0.48);    // Warm golden sunlight wash
  vec3 skyBottom  = vec3(0.45, 0.56, 0.68);    // Soft sunlit blue-slate bottom

  float gradDiag = clamp(uv.x * 0.65 + (1.0 - uv.y) * 0.35, 0.0, 1.0);
  vec3 col = mix(skyTopLeft, skyMid, smoothstep(0.0, 0.65, uv.x));
  col = mix(col, skyBottom, smoothstep(0.35, 1.0, uv.y) * 0.45);
  col = mix(col, skyWarm, smoothstep(0.25, 1.0, gradDiag) * 0.68);

  // Delicate wispy cirrus clouds drifting gently
  vec2 cirrusPeriod = vec2(6.0, 4.0);
  vec2 cirrusUv = vec2(aspectUv.x * 1.15 - t * 6.0 * 0.1666667, aspectUv.y * 2.1);
  float warp = fbmPeriodic(cirrusUv * 0.85 + vec2(0.0, 0.12 * sin(TAU * t)), cirrusPeriod);
  float cirrus = fbmPeriodic(cirrusUv + vec2(warp * 0.45, warp * 0.25), cirrusPeriod);
  float cirrusMask = smoothstep(0.48, 0.80, cirrus) * (1.0 - smoothstep(0.55, 1.0, uv.y));
  vec3 cirrusCol = mix(vec3(0.95, 0.97, 1.0), vec3(1.0, 0.94, 0.82), smoothstep(0.3, 0.95, uv.x));
  col = mix(col, cirrusCol, cirrusMask * 0.34);

  // Sun position in aspect-corrected space (upper right)
  vec2 sunPos = vec2(aspect * 0.87, 0.18);
  vec2 toSun = aspectUv - sunPos;
  float dist = length(toSun);
  float angle = atan(toSun.y, toSun.x);

  // Soft volumetric god-rays (smooth angular waves, zero hard polygon edges)
  float rayWave1 = 0.5 + 0.5 * sin(angle * 7.0 + 0.35 * sin(TAU * t));
  float rayWave2 = 0.5 + 0.5 * sin(angle * 11.0 - 0.25 * cos(TAU * 2.0 * t) + 1.4);
  float rayWave3 = 0.5 + 0.5 * sin(angle * 4.0 + 0.20 * sin(TAU * t + 0.8));
  float rays = pow(rayWave1 * 0.55 + rayWave2 * 0.30 + rayWave3 * 0.15, 2.2);
  float rayRadial = exp(-dist * 1.15) * smoothstep(0.04, 0.22, dist);
  float breathe = 0.90 + 0.10 * sin(TAU * 2.0 * t);
  col += vec3(1.0, 0.92, 0.72) * rays * rayRadial * 0.36 * breathe;

  // Atmospheric solar bloom (wide soft halo + luminous warm core)
  float wideHalo = exp(-dist * 1.65) * 0.46 * breathe;
  float midHalo  = exp(-dist * 4.20) * 0.52;
  float sunCore  = exp(-dist * 12.0) * 0.78;
  col += vec3(1.0, 0.84, 0.55) * wideHalo;
  col += vec3(1.0, 0.94, 0.78) * midHalo;
  col += vec3(1.0, 0.99, 0.92) * sunCore;

  return clamp(col, 0.0, 1.0);
}

vec3 renderCloudy(vec2 uv, vec2 aspectUv, float aspect, float t) {
  // Bright airy silver-blue sky with sunlit upper-right glow
  vec3 skyTop    = vec3(0.45, 0.62, 0.78);
  vec3 skyMid    = vec3(0.56, 0.69, 0.80);
  vec3 skyBottom = vec3(0.35, 0.47, 0.59);
  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.55, uv.x));
  col = mix(col, skyBottom, smoothstep(0.35, 1.0, uv.y) * 0.65);

  // Soft diffused sunlight breaking behind clouds (top right)
  vec2 glowPos = vec2(aspect * 0.82, 0.16);
  float skyGlow = exp(-length(aspectUv - glowPos) * 1.45);
  col += vec3(0.95, 0.97, 1.0) * skyGlow * 0.28;

  // Far volumetric cloud layer (slow drift, period 4.0)
  vec2 pFar = vec2(4.0, 4.0);
  vec2 uvFar = vec2(aspectUv.x * 1.1 - t * 1.0, aspectUv.y * 1.85);
  float wFar = fbmPeriodic(uvFar * 0.75 + vec2(0.0, 0.15 * sin(TAU * t)), pFar);
  float cFar = fbmPeriodic(uvFar + vec2(wFar * 0.55, wFar * 0.30), pFar);
  float farMask = smoothstep(0.36, 0.76, cFar);
  col = mix(col, vec3(0.86, 0.91, 0.96), farMask * 0.42);

  // Mid billowing volumetric cloud layer with 3D top-lit / bottom-shaded lighting
  vec2 pMid = vec2(6.0, 4.0);
  vec2 uvMid = vec2(aspectUv.x * 1.45 - t * 2.0, aspectUv.y * 2.2 + 0.6);
  float wMid = fbmPeriodic(uvMid * 0.65 + vec2(0.18 * cos(TAU * t), 0.12 * sin(TAU * t)), pMid);
  float cMid = fbmPeriodic(uvMid + vec2(wMid * 0.6, wMid * 0.35), pMid);
  // Sample slightly upward toward light source for soft volumetric shading
  float cMidLit = fbmPeriodic(uvMid + vec2(wMid * 0.6 + 0.08, wMid * 0.35 - 0.12), pMid);
  float shade = clamp((cMid - cMidLit) * 2.4 + 0.55, 0.0, 1.0);

  vec3 cloudHighlight = vec3(0.96, 0.98, 1.0);
  vec3 cloudShadow    = vec3(0.55, 0.65, 0.76);
  vec3 midCloudCol = mix(cloudShadow, cloudHighlight, shade);
  float midMask = smoothstep(0.40, 0.78, cMid) * smoothstep(0.0, 0.25, uv.y + 0.12);
  col = mix(col, midCloudCol, midMask * 0.62);

  // Soft foreground atmospheric mist veil drifting smoothly
  vec2 pNear = vec2(4.0, 3.0);
  vec2 uvNear = vec2(aspectUv.x * 0.85 - t * 2.0, aspectUv.y * 1.2 + 1.1);
  float cNear = fbmPeriodic(uvNear, pNear);
  float nearMask = smoothstep(0.48, 0.84, cNear) * smoothstep(0.35, 1.0, uv.y);
  col = mix(col, vec3(0.84, 0.90, 0.95), nearMask * 0.28);

  return clamp(col, 0.0, 1.0);
}

vec3 renderRain(vec2 uv, vec2 aspectUv, float aspect, float t) {
  // Fresh luminous rainy blue-slate sky (brighter & clearer than dark navy)
  vec3 skyTop    = vec3(0.34, 0.51, 0.67);
  vec3 skyMid    = vec3(0.25, 0.40, 0.56);
  vec3 skyBottom = vec3(0.18, 0.30, 0.45);
  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.65, uv.y));
  col = mix(col, skyBottom, smoothstep(0.55, 1.0, uv.y));

  // Soft diffused overcast brightness on upper right
  vec2 lightPos = vec2(aspect * 0.74, 0.14);
  float overcastLight = exp(-length(aspectUv - lightPos) * 1.25);
  col += vec3(0.75, 0.86, 0.96) * overcastLight * 0.24;

  // Soft rolling rain clouds
  vec2 pCloud = vec2(6.0, 4.0);
  vec2 uvCloud = vec2(aspectUv.x * 1.3 - t * 2.0, aspectUv.y * 2.0);
  float warp = fbmPeriodic(uvCloud * 0.7 + vec2(0.0, 0.1 * sin(TAU * t)), pCloud);
  float cloud = fbmPeriodic(uvCloud + vec2(warp * 0.55, warp * 0.25), pCloud);
  float cloudMask = smoothstep(0.35, 0.78, cloud) * (1.0 - smoothstep(0.55, 1.0, uv.y));
  vec3 rainCloudCol = mix(vec3(0.46, 0.61, 0.74), vec3(0.72, 0.83, 0.92), smoothstep(0.45, 0.80, cloud));
  col = mix(col, rainCloudCol, cloudMask * 0.48);

  // Subtle distant rain mist curtain drifting diagonally
  vec2 pMist = vec2(8.0, 4.0);
  float gust = 0.06 * sin(TAU * t) + 0.03 * sin(TAU * 3.0 * t);
  vec2 mistUv = vec2(aspectUv.x * 2.6 - aspectUv.y * (0.45 + gust) - t * 2.0, aspectUv.y * 1.4 - t * 4.0);
  float mist = fbmPeriodic(mistUv, pMist);
  col += vec3(0.76, 0.88, 0.98) * smoothstep(0.42, 0.82, mist) * 0.11;

  // Soft humid haze rising gently from bottom edge
  float groundMist = smoothstep(0.52, 1.0, uv.y);
  col = mix(col, vec3(0.60, 0.75, 0.88), groundMist * 0.22);

  return clamp(col, 0.0, 1.0);
}

vec3 renderStorm(vec2 uv, vec2 aspectUv, float aspect, float t, float flash, vec2 flashOrigin) {
  // Luminous violet-indigo storm sky (clearer & richer depth, never pitch black)
  vec3 skyTop    = vec3(0.34, 0.36, 0.56);
  vec3 skyMid    = vec3(0.24, 0.26, 0.44);
  vec3 skyBottom = vec3(0.16, 0.18, 0.33);
  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.6, uv.y));
  col = mix(col, skyBottom, smoothstep(0.55, 1.0, uv.y));

  // Turbulent rolling storm clouds (periodic FBM with stronger domain warp)
  vec2 pStorm = vec2(6.0, 4.0);
  vec2 uvStorm = vec2(aspectUv.x * 1.4 - t * 3.0, aspectUv.y * 2.1);
  float warp = fbmPeriodic(uvStorm * 0.8 + vec2(0.15 * sin(TAU * 2.0 * t), 0.12 * cos(TAU * t)), pStorm);
  float cloud = fbmPeriodic(uvStorm + vec2(warp * 0.72, warp * 0.38), pStorm);
  float cloudLit = fbmPeriodic(uvStorm + vec2(warp * 0.72 - 0.06, warp * 0.38 - 0.10), pStorm);
  float relief = clamp((cloud - cloudLit) * 2.6 + 0.5, 0.0, 1.0);

  vec3 stormLight = vec3(0.54, 0.55, 0.76);
  vec3 stormDark  = vec3(0.18, 0.17, 0.32);
  vec3 cloudCol = mix(stormDark, stormLight, relief);
  float cloudMask = smoothstep(0.30, 0.78, cloud) * (1.0 - smoothstep(0.65, 1.0, uv.y) * 0.55);
  col = mix(col, cloudCol, cloudMask * 0.68);

  // Subtle ambient sheet-lightning breathing softly inside clouds (organic, no rectangles!)
  float ambientFlicker = 0.04 + 0.04 * (0.5 + 0.5 * sin(TAU * 3.0 * t + 0.5));
  vec2 ambientPos = vec2(aspect * 0.72, 0.24);
  float ambientGlow = exp(-length(aspectUv - ambientPos) * 1.8) * smoothstep(0.32, 0.78, cloud);
  col += vec3(0.76, 0.72, 0.98) * ambientGlow * ambientFlicker * 1.8;

  // Synchronized organic internal cloud illumination when lightning bolt fires
  if (flash > 0.005) {
    vec2 flashPos = vec2(flashOrigin.x * aspect, flashOrigin.y);
    float dFlash = length(aspectUv - flashPos);
    float scatter = exp(-dFlash * 2.1) * (0.45 + 0.85 * smoothstep(0.28, 0.76, cloud));
    float wideBloom = exp(-dFlash * 0.95) * 0.24;
    col += vec3(0.90, 0.86, 1.0) * scatter * flash * 0.62;
    col += vec3(0.76, 0.68, 0.98) * wideBloom * flash;
  }

  // Soft misty rain haze near bottom
  float mist = smoothstep(0.58, 1.0, uv.y);
  col = mix(col, vec3(0.42, 0.44, 0.64), mist * 0.22);

  return clamp(col, 0.0, 1.0);
}

float nightHash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float nightStars(vec2 aspectUv, float t) {
  vec2 g = aspectUv * 15.0;
  vec2 id = floor(g);
  float h = nightHash(id);
  vec2 off = vec2(nightHash(id + 7.1), nightHash(id + 19.3)) - 0.5;
  float d = length(fract(g) - 0.5 - off * 0.55);
  float starPoint = 1.0 - smoothstep(0.015, 0.085, d);
  float k = 2.0 + floor(h * 4.0);
  float twinkle = 0.65 + 0.35 * sin(TAU * (k * t + h));
  return starPoint * twinkle * step(0.80, h);
}

vec3 renderClearNight(vec2 uv, vec2 aspectUv, float aspect, float t) {
  vec3 skyTop    = vec3(0.043, 0.086, 0.188); // #0B1630
  vec3 skyMid    = vec3(0.106, 0.165, 0.322); // #1B2A52
  vec3 skyBottom = vec3(0.180, 0.263, 0.455); // #2E4374

  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.62, uv.x));
  col = mix(col, skyBottom, smoothstep(0.25, 1.0, uv.y) * 0.72);

  // Subtle night stars faded gently on the left to protect white text contrast
  float rightSide = smoothstep(0.22, 0.68, uv.x);
  col += vec3(0.82, 0.88, 1.0) * nightStars(aspectUv, t) * mix(0.22, 0.82, rightSide);

  // Delicate cool cirrus veil drifting gently
  vec2 cirrusPeriod = vec2(6.0, 4.0);
  vec2 cirrusUv = vec2(aspectUv.x * 1.15 - t * 1.0, aspectUv.y * 2.0);
  float warp = fbmPeriodic(cirrusUv * 0.85 + vec2(0.0, 0.10 * sin(TAU * t)), cirrusPeriod);
  float cirrus = fbmPeriodic(cirrusUv + vec2(warp * 0.40, warp * 0.22), cirrusPeriod);
  float cirrusMask = smoothstep(0.52, 0.82, cirrus) * (1.0 - smoothstep(0.58, 1.0, uv.y));
  col = mix(col, vec3(0.32, 0.42, 0.64), cirrusMask * 0.26);

  // Soft crescent moon in upper right + gentle moonlight halo
  vec2 moonPos = vec2(aspect * 0.84, 0.24);
  float dMoon = length(aspectUv - moonPos);
  float moonDisk = 1.0 - smoothstep(0.095, 0.108, dMoon);
  float moonCut = 1.0 - smoothstep(0.088, 0.102, length(aspectUv - moonPos - vec2(-0.048, -0.028)));
  float crescent = clamp(moonDisk * (1.0 - moonCut), 0.0, 1.0);
  col += vec3(0.38, 0.48, 0.74) * exp(-dMoon * 2.2) * 0.14;
  col += vec3(0.65, 0.75, 0.96) * exp(-dMoon * 6.5) * 0.24;
  col = mix(col, vec3(0.95, 0.96, 0.90), crescent * 0.92);

  return clamp(col, 0.0, 1.0);
}

vec3 renderCloudyNight(vec2 uv, vec2 aspectUv, float aspect, float t) {
  vec3 skyTop    = vec3(0.082, 0.110, 0.173); // #151C2C
  vec3 skyMid    = vec3(0.157, 0.196, 0.278); // #283247
  vec3 skyBottom = vec3(0.247, 0.294, 0.388); // #3F4B63
  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.58, uv.x));
  col = mix(col, skyBottom, smoothstep(0.32, 1.0, uv.y) * 0.70);

  // Subtle moonlight diffusion behind clouds
  vec2 glowPos = vec2(aspect * 0.82, 0.20);
  float moonGlow = exp(-length(aspectUv - glowPos) * 1.65);
  col += vec3(0.55, 0.65, 0.86) * moonGlow * 0.18;

  // Faint stars peeking through thin upper cloud gaps
  float rightSide = smoothstep(0.25, 0.70, uv.x);
  col += vec3(0.76, 0.84, 0.98) * nightStars(aspectUv, t) * 0.25 * rightSide;

  vec2 pFar = vec2(4.0, 4.0);
  vec2 uvFar = vec2(aspectUv.x * 1.1 - t * 1.0, aspectUv.y * 1.85);
  float wFar = fbmPeriodic(uvFar * 0.75 + vec2(0.0, 0.15 * sin(TAU * t)), pFar);
  float cFar = fbmPeriodic(uvFar + vec2(wFar * 0.55, wFar * 0.30), pFar);
  col = mix(col, vec3(0.32, 0.38, 0.50), smoothstep(0.36, 0.76, cFar) * 0.38);

  vec2 pMid = vec2(6.0, 4.0);
  vec2 uvMid = vec2(aspectUv.x * 1.45 - t * 2.0, aspectUv.y * 2.2 + 0.6);
  float wMid = fbmPeriodic(uvMid * 0.65 + vec2(0.18 * cos(TAU * t), 0.12 * sin(TAU * t)), pMid);
  float cMid = fbmPeriodic(uvMid + vec2(wMid * 0.6, wMid * 0.35), pMid);
  float cMidLit = fbmPeriodic(uvMid + vec2(wMid * 0.6 + 0.08, wMid * 0.35 - 0.12), pMid);
  float shade = clamp((cMid - cMidLit) * 2.2 + 0.50, 0.0, 1.0);

  vec3 cloudHighlight = vec3(0.42, 0.49, 0.62);
  vec3 cloudShadow    = vec3(0.14, 0.18, 0.26);
  vec3 midCloudCol = mix(cloudShadow, cloudHighlight, shade);
  float midMask = smoothstep(0.40, 0.78, cMid) * smoothstep(0.0, 0.25, uv.y + 0.12);
  col = mix(col, midCloudCol, midMask * 0.62);

  return clamp(col, 0.0, 1.0);
}

vec3 renderRainNight(vec2 uv, vec2 aspectUv, float aspect, float t) {
  vec3 skyTop    = vec3(0.051, 0.094, 0.141); // #0D1824
  vec3 skyMid    = vec3(0.106, 0.176, 0.251); // #1B2D40
  vec3 skyBottom = vec3(0.176, 0.263, 0.345); // #2D4358
  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.65, uv.y));
  col = mix(col, skyBottom, smoothstep(0.55, 1.0, uv.y));

  vec2 pCloud = vec2(6.0, 4.0);
  vec2 uvCloud = vec2(aspectUv.x * 1.3 - t * 2.0, aspectUv.y * 2.0);
  float warp = fbmPeriodic(uvCloud * 0.7 + vec2(0.0, 0.1 * sin(TAU * t)), pCloud);
  float cloud = fbmPeriodic(uvCloud + vec2(warp * 0.55, warp * 0.25), pCloud);
  float cloudMask = smoothstep(0.35, 0.78, cloud) * (1.0 - smoothstep(0.55, 1.0, uv.y));
  vec3 rainCloudCol = mix(vec3(0.14, 0.22, 0.31), vec3(0.28, 0.39, 0.50), smoothstep(0.45, 0.80, cloud));
  col = mix(col, rainCloudCol, cloudMask * 0.50);

  vec2 pMist = vec2(8.0, 4.0);
  float gust = 0.06 * sin(TAU * t) + 0.03 * sin(TAU * 3.0 * t);
  vec2 mistUv = vec2(aspectUv.x * 2.6 - aspectUv.y * (0.45 + gust) - t * 2.0, aspectUv.y * 1.4 - t * 4.0);
  float mist = fbmPeriodic(mistUv, pMist);
  col += vec3(0.36, 0.49, 0.62) * smoothstep(0.42, 0.82, mist) * 0.10;

  return clamp(col, 0.0, 1.0);
}

vec3 renderStormNight(vec2 uv, vec2 aspectUv, float aspect, float t, float flash, vec2 flashOrigin) {
  vec3 skyTop    = vec3(0.055, 0.043, 0.118); // #0E0B1E
  vec3 skyMid    = vec3(0.125, 0.102, 0.227); // #201A3A
  vec3 skyBottom = vec3(0.204, 0.173, 0.329); // #342C54
  vec3 col = mix(skyTop, skyMid, smoothstep(0.0, 0.6, uv.y));
  col = mix(col, skyBottom, smoothstep(0.55, 1.0, uv.y));

  vec2 pStorm = vec2(6.0, 4.0);
  vec2 uvStorm = vec2(aspectUv.x * 1.4 - t * 3.0, aspectUv.y * 2.1);
  float warp = fbmPeriodic(uvStorm * 0.8 + vec2(0.15 * sin(TAU * 2.0 * t), 0.12 * cos(TAU * t)), pStorm);
  float cloud = fbmPeriodic(uvStorm + vec2(warp * 0.72, warp * 0.38), pStorm);
  float cloudLit = fbmPeriodic(uvStorm + vec2(warp * 0.72 - 0.06, warp * 0.38 - 0.10), pStorm);
  float relief = clamp((cloud - cloudLit) * 2.4 + 0.5, 0.0, 1.0);

  vec3 stormLight = vec3(0.28, 0.25, 0.44);
  vec3 stormDark  = vec3(0.07, 0.06, 0.15);
  vec3 cloudCol = mix(stormDark, stormLight, relief);
  float cloudMask = smoothstep(0.30, 0.78, cloud) * (1.0 - smoothstep(0.65, 1.0, uv.y) * 0.55);
  col = mix(col, cloudCol, cloudMask * 0.70);

  // Moderate flash on left side so white text stays >= 4.5:1
  float textGuard = mix(0.35, 1.0, smoothstep(0.25, 0.72, uv.x));
  if (flash > 0.005) {
    vec2 flashPos = vec2(flashOrigin.x * aspect, flashOrigin.y);
    float dFlash = length(aspectUv - flashPos);
    float scatter = exp(-dFlash * 2.1) * (0.40 + 0.75 * smoothstep(0.28, 0.76, cloud));
    col += vec3(0.54, 0.50, 0.78) * scatter * flash * 0.55 * textGuard;
  }

  return clamp(col, 0.0, 1.0);
}

void main() {
  vec2 res = max(uResolution, vec2(1.0, 1.0));
  vec2 uv = FlutterFragCoord().xy / res;
  float aspect = res.x / res.y;
  vec2 aspectUv = vec2(uv.x * aspect, uv.y);
  float t = fract(uTime);

  vec3 color;
  if (uIsNight > 0.5) {
    if (uWeatherType < 0.5) {
      color = renderClearNight(uv, aspectUv, aspect, t);
    } else if (uWeatherType < 1.5) {
      color = renderRainNight(uv, aspectUv, aspect, t);
    } else if (uWeatherType < 2.5) {
      color = renderCloudyNight(uv, aspectUv, aspect, t);
    } else {
      color = renderStormNight(uv, aspectUv, aspect, t, clamp(uFlash, 0.0, 1.0), uFlashOrigin);
    }
  } else {
    if (uWeatherType < 0.5) {
      color = renderSunny(uv, aspectUv, aspect, t);
    } else if (uWeatherType < 1.5) {
      color = renderRain(uv, aspectUv, aspect, t);
    } else if (uWeatherType < 2.5) {
      color = renderCloudy(uv, aspectUv, aspect, t);
    } else {
      color = renderStorm(uv, aspectUv, aspect, t, clamp(uFlash, 0.0, 1.0), uFlashOrigin);
    }
  }

  fragColor = vec4(color, 1.0);
}
