---
name: nano-banana-3d-relighting
description: >-
  Build photorealistic 3D-relighted UI backdrops, depth-sandwiched foreground
  occlusions, and interactive segmented room pickers for React Native (Skia
  SkSL) and Web (WebGL) using Nano Banana 3 Visual Perception (metric depth
  maps, camera-space surface normals, foreground cutouts, and instance
  segmentation masks). Use when designing immersive onboarding flows, tactile
  full-bleed hero screens, touch/cursor-lit product scenes, or tappable room
  object pickers.
---

# Nano Banana 3D Relighting & Interactive Rooms

Turn a single raw 35mm photograph into a **real-time 3D-lit, touch-interactive UI surface** with soft depth-map ray-marched shadows, depth-occluded UI cards, and clickable real-world objects — running at 60fps in **React Native (`@shopify/react-native-skia`)** and **Web (WebGL)**.

## When to Use

- Full-bleed onboarding or hero screens where the user's finger or cursor steers a warm 3D light across a real photograph
- Depth-sandwiched UI cards tucked *behind* real foreground props (e.g., leaves, mugs, furniture edges)
- Interactive room/desk pickers where tapping real everyday objects glides a 3D spotlight onto them and traces a razor-thin glowing outline around their exact silhouette

## End-to-End Pipeline

### 1. Shoot Raw 35mm Base Plates (No Baked Drama)
Generate the base photograph(s) using **overcast, flat diffuse lighting** and **raw 35mm documentary photography aesthetics** (film grain, limewash plaster, aged wood, wrinkled linen — explicitly forbidding CGI gloss or baked golden sunbeams). Flat lighting is critical so the real-time shader owns all shadows and highlights.
- Prompt recipes & aspect-ratio rules: [references/prompts.md](./references/prompts.md)

### 2. Extract Aligned Visual Perception Maps (Nano Banana 3)
Feed the exact base plate back into Nano Banana 3 (image-to-image / edit mode) to extract pixel-aligned maps:
1. **Metric Depth Map** (grayscale: near = pure white `255`, far = pure black `0`, smooth depth gradients)
2. **Camera-Space 3D Surface Normal Map** (OpenGL convention: `+X` right = red, `+Y` up = green, `+Z` toward camera = blue)
3. **Foreground Alpha Cutout Mask** *(for depth-sandwiched hero cards)*: crisp white silhouette of foreground props over pure black
4. **Flat-Color Instance Segmentation Map** *(for interactive rooms)*: each clickable object painted a distinct, high-separation pure primary/secondary color (Red, Green, Blue, Yellow, Cyan, Magenta, Orange, Purple) over pure black background — zero anti-aliasing or shading.
- Exact map prompts & orientation checks: [references/prompts.md](./references/prompts.md)

### 3. Process Assets & Export TypeScript Hit Grids
Run [scripts/process_perception_maps.py](./scripts/process_perception_maps.py) to:
- Upscale base albedos & normals cleanly (2× Retina with gentle unsharp mask and 4:4:4 chroma, or keep native 4K/8K plates untouched)
- Quantize the flat-color segmentation map into a **lossless 8-bit ID map PNG** (`R = id * 28`, where `0 = background`, `1..8 = objects`), removing isolated noise speckles via morphological filtering
- Compute normalized centroids (`cx, cy`), bounding boxes (`bbox`), and a compact `48×84` (portrait) or `84×48` (landscape) hit-test grid as TypeScript data

### 4. Wire the Soft-Shadow & Touch-Light Shaders (120Hz Mobile-Ready)
Implement the matching shader pair:
- **React Native (`@shopify/react-native-skia` SkSL):** [references/skia-shaders.md](./references/skia-shaders.md)
- **Web (WebGL GLSL):** [references/webgl-shaders.md](./references/webgl-shaders.md)
- **Real-Device Performance & Thermal Rules (MUST READ for iOS/Android):** [references/performance.md](./references/performance.md)

Critical shader & runtime rules (learned on real physical iPhones — never skip):
1. **At most ONE mounted `<Canvas>` per navigation stack:** Expo Router `<Stack>` keeps previous screens mounted underneath. Gate `<Canvas>` with a safe `useSafeIsFocused()` hook (built on `expo-router`'s `useNavigation`) so blurred screens unmount their Metal Canvas immediately.
2. **Event-driven GPU rendering (0% idle GPU):** Never run an infinite `withRepeat` loop on mobile. Paint 1 static frame on mount, animate only while dragging or tapping options/objects, and settle back to 0% GPU so phones never heat up.
3. **Zero `BlurView` over live Metal canvases:** Never stack `expo-blur` `<BlurView>` cards/pills over an animating Skia `<Canvas>` (forces 700–1,300 iOS Gaussian backdrop passes/sec). Use translucent dark smoked-glass `View`s (`rgba(18, 15, 13, 0.80)` + warm hairline border) instead.
4. **Right-size textures & cache `SkImage`s:** Use `1080×1920` albedo, `540×960` normals/ID map, `360×640` L1-cached depth, and 256-color quantized RGBA foreground PNG (`~65 KB` instead of 4.7 MB). Preload into a module-level `Map<number, SkImage>` in `_layout.tsx` for 0ms transitions.
5. **Lean 8-step jittered shadows + outline fast-path:** Use `STEPS = 8` with interleaved gradient noise and early exit (`if (occ > 0.90) break;`), fast quadratic contrast instead of per-pixel `pow()`, `FilterMode.Nearest` / `gl.NEAREST` on ID maps, and skip all outline/glow taps whenever `uOutlineStrength < 0.01 || anyActive < 0.01 || act > 0.5`.
6. **Post-tonemap razor-thin outline + subtle glow:** Draw the 4-tap hairline (`r = 1.05`) + 4-tap soft outer glow (`g = 3.4`) **after** filmic tone mapping in your exact CTA hex (e.g. `#F6C386`).
7. **Instant Frame-0 hero headers:** Don't put `entering={FadeInDown.springify()}` on logos above a Skia Canvas (Metal pipeline init can stall layout animations at `opacity: 0`). Render at `opacity: 1` immediately and hoist array props outside render.

### 5. Integrate Smoked-Glass UI Into the Depth
Never slap opaque white cards or milky white veils over a relighted scene.
- Follow [references/ui-depth-design.md](./references/ui-depth-design.md) for dark smoked-glass cards (no `BlurView` over live Metal), edge-only atmospheric vignettes, foreground depth-sandwich layering, dynamic pin width clamping, and reduced-motion fallbacks.

## Verification Checklist
- [ ] Verify normal map `+X` polarity (moving light left→right lights the *left* face of convex objects, not the right)
- [ ] Inspect live screenshot at 100%: zero shadow banding, zero white highlight clipping, zero ghost-ID speckles on object borders
- [ ] Verify all floating room pins stay inside viewport margins (especially widest labels or `Label · $Amount` pills)
- [ ] Verify real-device performance: 0% idle GPU (no `withRepeat`), 1 active Canvas max (`useSafeIsFocused`), zero `BlurView` over Metal Canvas, and total mobile perception assets ~800 KB
- [ ] Verify `Reduce Motion` gracefully falls back while keeping taps and readability intact
