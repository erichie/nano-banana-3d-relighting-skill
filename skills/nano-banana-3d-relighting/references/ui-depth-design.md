# UI Depth Integration & Smoked-Glass Design Tokens

A relighted 3D photograph only feels authentic when the UI **lives inside the lighting**, instead of covering the scene with milky white veils or opaque white cards.

## Core Tokens

| Role | Token | Notes |
| --- | --- | --- |
| Backdrop base | `#0E0B12` | Shown during initial decode |
| Smoked-glass fill | `rgba(18, 15, 13, 0.78–0.86)` | Use a plain translucent `View` on React Native (avoid `expo-blur` `BlurView` over live Metal canvases!); `backdrop-blur-xl` is fine on Web |
| Glass hairline border | `rgba(255, 245, 232, 0.15)` | Warm ivory tint, never cool `#FFFFFF` |
| Active glass border | `rgba(246, 195, 134, 0.55)` | Warm amber highlight |
| Primary text | `#FAF6F0` | Warm ivory, subtle drop shadow over bare photo |
| Secondary text | `rgba(244, 238, 228, 0.74)` | Soft warm parchment |
| Primary CTA & room accent | `#F6C386` (text `#1C1510`) | Matches exact post-tonemap room outline `vec3(0.965, 0.765, 0.525)` |
| Positive status | `#6EE7B7` | Soft sage/emerald |

## Depth-Sandwiched Foreground Occlusion (Hero Screens)

To tuck a UI card *behind* a foreground plant or mug:
1. Layer 0: Full-bleed relighted `PerceptionScene` (`albedo + depth + normals`)
2. Layer 1: Your floating smoked-glass UI card (aligned slightly clear of the thickest stem so the number stays 100% readable while a delicate sprig overlaps one corner)
3. Layer 2 (`pointerEvents="none"`): Pre-multiplied RGBA PNG cutout of ONLY the foreground prop (extracted from `base_albedo * fg_mask`), aligned with identical `cover` sizing

## Edge-Only Atmospheric Gradients

Never place a flat semi-opaque dark sheet across the center of the photo. Use edge-only vertical gradients (`topShade` behind header, `bottomShade` behind dock/CTA) leaving the middle 50% completely unobstructed so the real-time light & shadows breathe.

## Dynamic Pin Clamping (Interactive Rooms)

Objects near the right edge (e.g., a TV or shopping bag) will clip wide pills (`Entertainment`, `Utilities | $1,100`) if centered naively on `obj.cx`:
```ts
const halfW = Math.min(
    Math.max(58, displayText.length * 4.4 + 28),
    Math.max(96, viewportWidth * 0.38)
)
const clampedX = Math.max(halfW, Math.min(viewportWidth - halfW, px))
const clampedY = Math.max(108, Math.min(viewportHeight - 172, py))
```

## Multi-Step Flow Continuity

- **Avoid jarring dark ↔ bright-white jumps** between adjacent screens. Keep consecutive onboarding screens (Welcome → Overview → Survey → Amount → Pick Categories → Allocate) inside the same photographic world, using inline dark smoked-glass keypad docks/sheets instead of default white system modals.
- **Survey-to-room choreography:** Keep the room live behind dark smoked-glass survey cards and map each answer to 1–2 room object IDs so selecting an answer physically glides the 3D spotlight onto the corresponding object in the room.
- **Pick → Allocate reuse:** Reuse the exact same room for amount allocation by showing prefilled amounts directly on each picked object's pill (`Savings | $1,400`), letting taps slide up a dark smoked-glass keypad sheet while spotlighting that object.
