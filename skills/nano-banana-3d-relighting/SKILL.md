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

### 4. Wire the Soft-Shadow & Touch-Light Shaders
Implement the matching shader pair:
- **React Native (`@shopify/react-native-skia` SkSL):** [references/skia-shaders.md](./references/skia-shaders.md)
- **Web (WebGL GLSL):** [references/webgl-shaders.md](./references/webgl-shaders.md)

Critical shader rules (learned the hard way — never skip):
1. **Jittered 20-step soft shadows:** Always jitter raymarch steps with interleaved gradient noise (`fract(52.9829189 * fract(dot(pos, vec2(0.06711056, 0.00583715))))`), apply a distance-softened penumbra (`1.0 - smoothstep(0.18, 0.85, t)`), and cap max occlusion around `44–46%`. Unjittered ray-marching causes ugly stepped leaf-shadow banding.
2. **Balanced filmic exposure:** Keep ambient low (`0.18–0.26`), use tight localized quadratic light falloff (`1.0 / (1.0 + d * d * 10.5)`), and roll highlights softly (`clamp(color / (color + vec3(0.56)) * 1.32, 0.0, 1.0)`) so plaster walls and lamps never clip to white.
3. **Nearest-neighbor ID map sampling:** Always bind the segmentation ID map with `FilterMode.Nearest` + `MipmapMode.None` (Skia) or `gl.NEAREST` (WebGL). Bilinear filtering invents fake intermediate IDs along object edges.
4. **Post-tonemap razor-thin outline + subtle glow:** Draw the outer silhouette contour (`r ≈ 1.05pt`, `clamp(maxN - act, 0.0, 1.0)`) and soft two-ring outer glow **after** filmic tone mapping so the outline matches your CTA button hex exactly (e.g. `#F6C386`) instead of washing out to chunky cream.
5. **Root-level touch steering without blocking taps:** Use React Native `onTouchStart`/`onTouchMove`/`onTouchEnd` responders on the root container (avoid `GestureDetector` if standalone Jest tests run without `GestureHandlerRootView`), driving Reanimated shared values (`externalTouchX/Y/Touching`) into a subtle Gaussian touch highlight pool.

### 5. Integrate Smoked-Glass UI Into the Depth
Never slap opaque white cards or milky white veils over a relighted scene.
- Follow [references/ui-depth-design.md](./references/ui-depth-design.md) for dark smoked-glass cards, edge-only atmospheric vignettes, foreground depth-sandwich layering, dynamic pin width clamping, and reduced-motion fallbacks.

## Verification Checklist
- [ ] Verify normal map `+X` polarity (moving light left→right lights the *left* face of convex objects, not the right)
- [ ] Inspect live screenshot at 100%: zero shadow banding, zero white highlight clipping, zero ghost-ID speckles on object borders
- [ ] Verify all floating room pins stay inside viewport margins (especially widest labels or `Label · $Amount` pills)
- [ ] Verify `Reduce Motion` gracefully freezes ambient light drift while keeping taps and readability intact
