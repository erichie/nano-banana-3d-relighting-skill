# Real-Device Mobile Performance & Thermal Guide (120Hz iOS / Android)

A relighted Skia shader that runs smoothly in the desktop iOS Simulator can easily **overheat a real iPhone 15 Pro Max (1290×2796 @ 120Hz ProMotion)** and choke navigation transitions unless you follow every rule below.

---

## 1. Unmount Off-Screen Canvases in Navigation Stacks (CRITICAL)

**The Trap:** Expo Router / React Navigation `<Stack>` keeps every previous screen mounted in memory. If 6 onboarding screens each mount a full-screen Skia `<Canvas>`, the GPU renders **6× full-screen Metal passes simultaneously**.

**The Fix:** Gate `<Canvas>` mounting with a navigation-safe `useSafeIsFocused()` hook so **at most ONE `<Canvas>` exists across the entire stack**. When blurred, render a lightweight cached `<Image>` fallback (0% GPU):

```ts
import { useEffect, useState } from 'react'
import * as ExpoRouter from 'expo-router'

interface NavLike {
    isFocused?: () => boolean
    addListener?: (event: 'focus' | 'blur', cb: () => void) => () => void
}

export function useSafeIsFocused(): boolean {
    let nav: NavLike | null = null
    try {
        if (typeof ExpoRouter.useNavigation === 'function') {
            nav = ExpoRouter.useNavigation() as NavLike
        }
    } catch {
        nav = null
    }

    const [focused, setFocused] = useState(() =>
        typeof nav?.isFocused === 'function' ? nav.isFocused() : true
    )

    useEffect(() => {
        if (!nav || typeof nav.addListener !== 'function') return
        if (typeof nav.isFocused === 'function') setFocused(nav.isFocused())
        const unsubFocus = nav.addListener('focus', () => setFocused(true))
        const unsubBlur = nav.addListener('blur', () => setFocused(false))
        return () => {
            unsubFocus()
            unsubBlur()
        }
    }, [nav])

    return focused
}
```

*(Using `expo-router`'s `useNavigation` safely avoids ESM `@react-navigation/native` Jest transform issues AND keeps standalone component tests green without requiring a `NavigationContainer`.)*

---

## 2. Event-Driven GPU Rendering — ZERO Idle `withRepeat` Loops (CRITICAL)

**The Trap:** Running `withRepeat(withTiming(...), -1)` to drift the ambient light pins the mobile GPU at **120 full-screen raymarch passes per second forever** — heating up the phone even while the user is just reading.

**The Fix:** Make uniform updates **strictly event-driven**:
- Paint **1 crisp static frame** on screen mount → **0% GPU while idle**.
- Animate smoothly **only** while the user is actively dragging their finger (`onTouchStart` / `onTouchMove` → settle in `420–480ms` on release) or when tapping a survey option / room object (`340ms` spotlight glide + outline fade-in → settle back to **0% GPU**).

---

## 3. Never Stack `expo-blur` (`BlurView`) Over Live Metal Canvases (CRITICAL)

**The Trap:** On iOS, every `UIVisualEffectView` (`BlurView`) forces CoreAnimation to run an offscreen full-backdrop downsample + separable Gaussian blur pass whenever pixels underneath change. Placing 6–12 glass pills or survey cards on top of a dynamic Skia `<Canvas>` triggers **700–1,300 GPU blur passes/sec**.

**The Fix:** Use translucent dark smoked-glass `View`s (`backgroundColor: 'rgba(18, 15, 13, 0.80)'` + `borderWidth: 1` + `borderColor: 'rgba(255, 245, 232, 0.16)'`). Over a softly lit dark photograph, they look virtually identical while eliminating **100%** of iOS backdrop blur passes and making slide transitions instantaneous.

---

## 4. Right-Size Perception Textures (10× Smaller Payload, 5× Less VRAM)

Never ship raw 1512×2688 uncompressed RGBA PNGs or full-resolution normals/depth maps to mobile:

| Map | Ideal Mobile Resolution | Format & Quality | Target Size | Why |
| --- | --- | --- | --- | --- |
| **Albedo** | `1080×1920` (9:16) | Progressive JPEG `q=86` | `~300 KB` | Matches 3× Retina phone width cleanly |
| **Normals** | `540×960` (½ res) | Progressive JPEG `q=82` | `~45 KB` | Smooth directions interpolate bilinearly with zero visible loss; **4× less GPU bandwidth** |
| **Depth** | `360×640` (⅓ res) | Grayscale JPEG `q=82` | `~12 KB` | Fits entirely in GPU L1/L2 cache during ray-marching and produces *smoother* soft shadows |
| **ID Map** | `540×960` (½ res) | Lossless 8-bit PNG (`L`) | `~3 KB` | Sampled `FilterMode.Nearest` — razor-sharp outlines at tiny size |
| **FG Cutout** | `900×1600` | Zero-RGB transparent + 256-color `FASTOCTREE` RGBA PNG | `~65 KB` | Drops a **4.7 MB** RGBA PNG down to **65 KB (72× smaller!)** |

Total mobile payload for 2 full scenes (Welcome + Interactive Room): **~800 KB total** instead of ~8+ MB.

---

## 5. Module-Level `SkImage` Cache + Upfront Preloading

`@shopify/react-native-skia`'s `useImage()` decodes from disk on every component mount and disposes on unmount, causing visible hitching when pushing screens.

Cache decoded `SkImage`s in a module-level `Map<number, SkImage>` using `Skia.Data.fromURI(Image.resolveAssetSource(asset).uri)` + `Skia.Image.MakeImageFromEncoded(data)`, and call `preloadSkiaImages([...])` once in your onboarding `_layout.tsx` on mount. Every subsequent screen transition paints on **Frame 0 (0ms)**.

---

## 6. Lean 120Hz Fragment Shader Rules

1. **8 jittered raymarch steps + early exit:** With interleaved gradient noise + a `360×640` depth map, `const int STEPS = 8;` with `if (occ > 0.90) break;` looks silky smooth while cutting shadow ALU/texture cost by >60%.
2. **Fast-path outline & ID-map skipping:** Compute `float anyActive = uMaskA.x + ... + uMaskB.w;` and skip **all** outline/glow texture taps (`0` taps instead of `24`!) whenever `uOutlineStrength < 0.01 || anyActive < 0.01 || act > 0.5`. When drawing an outline, 4 cardinal taps (`r = 1.05`) + 4 diagonal glow taps (`g = 3.4`) = **8 taps max**.
3. **Avoid `pow(vec3, vec3)` per pixel:** Replace `pow(rawAlbedo, vec3(1.12))` with fast quadratic contrast `rawAlbedo * mix(vec3(0.92), rawAlbedo, 0.14)`.
4. **Eliminate fallback overdraw:** Render the fallback `<Image>` **only** when `!skiaReady`. Once the `<Canvas>` mounts, unmount the underlying `<Image>` to avoid compositing 3.6M wasted pixels per frame.
5. **Instant Frame-0 Hero Headers:** Avoid Reanimated `entering={FadeInDown.springify()}` on hero logos above a Skia `<Canvas>` — first-frame Metal pipeline compilation can stall layout animations at `opacity: 0`. Render the hero logo directly at `opacity: 1` and hoist static prop arrays (`initialLight`, `lightColor`) outside render so `useDerivedValue` worklets never rebuild.
6. **Zero per-pixel `pow()` specular:** Replace `pow(nh, 26.0)` with 4 fast multiplies (`nh2 = nh*nh; nh4 = nh2*nh2; nh8 = nh4*nh4; spec = nh8*nh8;` → `nh^16`) to remove the last transcendental from the main lighting pass.

---

## 7. Downscaled Metal `<Canvas>` (`0.65×` Photo Rooms, `0.80×` Outline Rooms)

On `@3x` Pro Max phones (`1290×2796` = `3.6M` pixels), a full-size `<Canvas>` shades **2.7× more pixels than a `1080×1920` albedo photograph even contains**.

Render the Skia `<Canvas>` at `0.65×` logical size (`~838×1817` on `@3x`, or `0.80×` when crisp 1px segmentation outlines are drawn—scaling outline radius `r` and glow radius `g` by the same factor) and let Metal upscale it cleanly via `transform: [{ scaleX }, { scaleY }]`:
- Cuts GPU fragment shading by **~58% (`2.37×` less GPU work every frame)** with zero perceptible softness on 35mm photography.
- All React Native UI overlays (pills, typography, icons, sheets) remain **100% native `@3x` retina sharp**.

---

## 8. Thermal-Safe Living Sunlight: 20Hz UI-Thread `useFrameCallback`

When a design calls for a **living time-of-day sun arc** (morning ivory → afternoon gold → sunset amber) rather than strictly static lighting:
- Never drive it with JS `setInterval` (wakes the JS thread) or un-throttled 120Hz `withRepeat` (overheats ProMotion iPhones).
- Use Reanimated's **`useFrameCallback`** (100% UI-thread, **0% JS-thread wakeups**) with a `50ms` timestamp accumulator (**20Hz** = `6×` fewer Metal passes than 120Hz while remaining sub-pixel smooth for a 14-second sun arc).
- Gate `frameCallback.setActive(isFocused && appActive && !reduceMotion)` so backgrounded, blurred, or sheet-covered screens immediately drop to **0% GPU**.

---

## 9. Precomputed Per-Frame Dust Mote Uniforms + Bounding-Box Early Skip

Never run a per-pixel loop of `sin()` / `cos()` / `exp()` for floating dust motes across 3.6M fragments (`~260M` trig ops/frame).

Instead:
1. Compute the 6–8 dust mote positions, 3D depth planes (`moteZ`), and twinkle alpha **once per frame** inside `useDerivedValue` on the UI thread, passing them as `uniform vec4 uMote0..uMote7` (`xy = uv`, `z = moteZ`, `w = brightness`).
2. In SkSL, early-skip `>99.4%` of pixels with `if (abs(d.x) > 0.026 || abs(d.y) > 0.026) return 0.0;`, depth-test against `depth` so closer furniture naturally occludes motes behind it, and replace `exp()` with a fast rational falloff `1.0 / (q * q * q)`.

---

## 10. Bounded LRU `SkImage` Cache + Unmount Cleanup (Multi-Room Flows)

For multi-room flows (5–10 unique scenes), an unbounded `Map<number, SkImage>` retains `~11 MB` of uncompressed RGBA bitmaps per room (`~110 MB` across 10 rooms) even after onboarding completes.
- Cap `decodedCache` at an LRU size of **`10` images** (~3 rooms: previous, current, next) and preload only **1 slide ahead**.
- Export `clearSkiaImageCache()` and invoke it on onboarding layout unmount so **100%** of onboarding texture memory is reclaimed by the main app.

---

## 11. Zero-Flash Modal Sheet Transitions (`useSceneVisibility`)

When presenting an Expo Router `formSheet` (`sheet/[id]`) over a relighted screen, the parent screen receives a `blur` event. If you blindly unmount `<Canvas>` on `blur`, the background visibly flashes to the unlit fallback `<Image>`.

Track `useSceneVisibility()` returning `{ isFocused, canvasVisible }`:
- If `blur` occurs because `sheet/[id]` pushed directly onto **this** focused screen, pause the living-light clock (`isFocused: false`) while keeping **this** screen's `<Canvas>` mounted (`canvasVisible: true`) → **0% flash, 0% idle GPU**.
- If any real navigation screen pushes, unmount `<Canvas>` immediately so at most **one** Canvas ever runs across the stack.
