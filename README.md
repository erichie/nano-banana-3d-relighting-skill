# Nano Banana 3D Relighting — Agent Skill

An Agent Skill that teaches coding agents (Antigravity, Claude Code, Cursor, Codex) how to build **photorealistic, touch-lit 3D relighted UI scenes and interactive segmented rooms** for **React Native (`@shopify/react-native-skia`)** and **Web (WebGL)** using **Nano Banana 3 Visual Perception** (metric depth maps, 3D surface normals, foreground alpha cutouts, and dense instance segmentation masks).

## What This Skill Produces

- **35mm documentary-real scenes** (no smooth CGI look) with **flat diffuse base lighting** so real-time shaders own every highlight and shadow
- **20-step interleaved-gradient-noise soft ray-marched shadows** (silky penumbras, zero stepped shadow banding)
- **Touch / pointer-tracked 3D point lighting** with localized highlight pools and balanced filmic tone mapping (no blown-out highlights)
- **UI depth-sandwiching** — floating smoked-glass cards tucked *behind* foreground leaves, mugs, or props via alpha cutouts
- **Interactive segmented rooms** — tap real everyday objects to glide a 3D spotlight onto them, light up their exact segmented silhouette with a **razor-thin post-tonemap accent outline + subtle outer glow**, and open contextual sheets

## Install

### Option 1: Copy into your project or global skills directory

```bash
git clone https://github.com/erichie/nano-banana-3d-relighting-skill.git

# Project-level (Antigravity / Codex / Cursor)
mkdir -p .agents/skills
cp -R nano-banana-3d-relighting-skill/skills/nano-banana-3d-relighting .agents/skills/

# Or global (Antigravity / Claude Code)
mkdir -p ~/.agents/skills
cp -R nano-banana-3d-relighting-skill/skills/nano-banana-3d-relighting ~/.agents/skills/
```

### Option 2: `npx skills` CLI

```bash
npx skills add erichie/nano-banana-3d-relighting-skill
```

## Skill Contents

```text
skills/nano-banana-3d-relighting/
├── SKILL.md                             # End-to-end procedure & quality gates
├── references/
│   ├── prompts.md                       # 35mm photography & Nano Banana 3 map extraction prompts
│   ├── performance.md                   # Real-device 120Hz mobile performance, caching & thermal guide
│   ├── skia-shaders.md                  # React Native Skia SkSL shaders (scenes + interactive rooms)
│   ├── webgl-shaders.md                 # WebGL GLSL shaders (matching soft shadows & outlines)
│   └── ui-depth-design.md               # Smoked-glass UI, depth-sandwiching, pin clamping & tuning
└── scripts/
    └── process_perception_maps.py       # Right-size mobile/web textures, quantize ID maps & export TS hit grids
```

## License

MIT
