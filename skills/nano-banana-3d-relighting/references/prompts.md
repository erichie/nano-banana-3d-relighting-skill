# Prompting Guide: 35mm Albedos & Nano Banana 3 Perception Maps

## 1. Base Plate Principles (Avoiding "Cartoony Realism")

AI image generators default to smooth CGI lighting, heavy golden sunbeams, and airbrushed surfaces. Both ruin real-time relighting:
- **Baked directional sunbeams** fight your live 3D point light and look fake when the user drags the light to the opposite side.
- **CGI smoothness** looks artificial under normal-map specular highlights.

Always specify:
- **Camera & film stock:** `Shot on 35mm Leica M6, Kodak Portra 400, 35mm f/4 lens, natural micro-grain, unretouched architectural documentary photograph`
- **Flat overcast lighting:** `Soft, even, overcast north-facing daylight with NO hard shadows, NO sunbeams, NO lens flare, NO dramatic spotlights — neutral balanced exposure`
- **Real tactile imperfections:** `hand-troweled limewash plaster with subtle brush marks, aged dark walnut grain with fine scratches, wrinkled washed linen, weathered unglazed terracotta patina, speckled stoneware`
- **Strict negative guards:** `NO 3D render, NO Unreal Engine, NO Pixar/CGI gloss, NO text, NO logos, NO watermarks, NO people`

---

## 2. Base Plate Templates

### Portrait Hero Scene (9:16 Mobile — Desk with Foreground Depth Layer)
> Raw, unpolished 35mm editorial documentary photograph (Kodak Portra 400, natural grain) of a lived-in walnut desk against a matte hand-troweled taupe limewash plaster wall. On the far left foreground, a weathered terracotta pot with real silvery-green olive and eucalyptus branches reaching slightly rightward across the middle third (leaving clean open plaster wall on the right for floating UI). In the lower center, an open cloth-bound cream notebook, brushed brass pen, matte black smartphone, and a speckled stoneware coffee mug on the far right. Soft flat overcast north-window daylight, zero hard shadows, zero baked sunbeams, ultra-realistic architectural photography. Vertical 9:16 framing.

### Interactive Room Scene (9:16 Mobile or 16:9 Web)
> Raw, unretouched 35mm architectural documentary photograph (Kodak Portra 400, crisp micro-grain) of a calm, lived-in apartment living room with matte limewash plaster walls and aged dark walnut hardwood planks. Place exactly 8 distinct, well-separated, non-overlapping everyday objects clearly visible in frame:
> 1. Brass keys on a leather fob hanging on a wall hook (upper-left wall)
> 2. Canvas grocery tote with fresh baguette and herbs resting on a walnut credenza (mid-left)
> 3. Tall clear glass jar filled with coins on a floating walnut shelf (upper-center wall)
> 4. Brass-and-opal-glass mushroom table lamp beside a wrinkled natural-linen sofa (mid-right)
> 5. Wall-mounted flat TV and stoneware popcorn bowl on a walnut media console (far mid-right)
> 6. Ceramic noodle bowl and mug on a low walnut coffee table (lower-center)
> 7. Stoneware dog bowl and leather collar on the walnut floor (lower-left)
> 8. Kraft shopping bag with a folded plum knit sweater on the walnut floor (lower-right)
> Soft, flat, even overcast daylight, NO baked shadows, NO bright blown-out window glare, zero CGI smoothness, no text.

---

## 3. Nano Banana 3 Visual Perception Map Prompts

Feed the **exact generated base plate** as the sole reference image for each extraction call. Never regenerate geometry or shift the camera.

### Metric Depth Map
> Using the exact pixel alignment and geometry of the provided photograph, output a clean grayscale metric depth map. Nearest foreground objects are pure white (#FFFFFF), mid-ground surfaces are smooth mid-grays, and the farthest walls/corners are dark charcoal to pure black (#000000). Smooth continuous tonal gradients, zero edges shifted, zero text or labels.

### Camera-Space Surface Normal Map (OpenGL Convention)
> Using the exact pixel alignment and 3D geometry of the provided photograph, output a clean camera-space tangent/view-space 3D surface normal map in standard OpenGL RGB convention: +X (right-facing surfaces) = red/magenta, -X (left-facing) = cyan, +Y (up-facing) = green, +Z (facing camera) = lavender-blue (#8080FF). Preserve fine plaster, fabric, and wood relief. Exact alignment, zero text.

> **Sanity check:** Inspect a wall on the right side of the room (which faces left, `-X`). In standard OpenGL normals it should look **cyan/teal** (`R < 128`), and a left wall facing right (`+X`) should look **pink/salmon** (`R > 128`). If inverted, flip `nRaw.x = -nRaw.x` in the shader.

### Foreground Alpha Cutout Mask (Hero Depth-Sandwich)
> Using the exact pixel alignment of the provided photograph, output a crisp black-and-white foreground silhouette mask. Paint ONLY the closest foreground objects that should overlap floating UI (e.g., the potted olive plant and branches on the left, plus the coffee mug rim on the right) in pure solid white (#FFFFFF). Paint the background wall, desk surface, and everything else pure solid black (#000000). Crisp clean leaf edges, no gray haze.

### Flat-Color Instance Segmentation Map (Interactive Room)
> Using the exact pixel alignment of the provided photograph, output a flat-color instance segmentation mask where ONLY the 8 interactive objects are painted in solid, unshaded, high-separation colors against a pure black (#000000) background:
> - Object 1 (Keys + hook): pure RED (#FF0000)
> - Object 2 (Grocery tote): pure GREEN (#00FF00)
> - Object 3 (Coin jar): pure BLUE (#0000FF)
> - Object 4 (Table lamp): pure YELLOW (#FFFF00)
> - Object 5 (TV + popcorn bowl): pure CYAN (#00FFFF)
> - Object 6 (Noodle bowl + mug): pure MAGENTA (#FF00FF)
> - Object 7 (Pet bowl + collar): pure ORANGE (#FF8000)
> - Object 8 (Shopping bag + sweater): pure PURPLE (#8000FF)
> Zero gradients, zero shading, zero outlines, pure solid flat fills, exact pixel alignment.
