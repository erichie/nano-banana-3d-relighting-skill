# React Native Skia SkSL Shaders

Requires `@shopify/react-native-skia` + `react-native-reanimated`.

## 1. Soft-Shadow Touch-Lit Scene Shader (`PerceptionScene`)

Features:
- 20-step interleaved-gradient-noise jittered ray-marching (eliminates stepped leaf/branch shadow banding)
- Distance-softened penumbra + 44% max darkening cap
- Root-level touch steering + subtle Gaussian touch highlight pool (`uTouchGlow`)
- Balanced filmic tone mapping (`color / (color + 0.58) * 1.34`)

```glsl
uniform shader uAlbedo;
uniform shader uDepth;
uniform shader uNormals;
uniform vec2 uResolution;
uniform vec3 uLightPos;
uniform float uAmbient;
uniform float uWarmth;
uniform float uTouchGlow;

float softRaymarchShadow(vec2 pos, vec3 surfPos, vec3 lightPos) {
    vec3 delta = lightPos - surfPos;
    if (length(delta.xy) < 0.005) return 1.0;

    // Interleaved gradient noise breaks up discrete step banding into smooth penumbra
    float jitter = fract(52.9829189 * fract(dot(pos, vec2(0.06711056, 0.00583715))));
    float occ = 0.0;
    const int STEPS = 20;
    for (int i = 0; i < STEPS; i++) {
        float t = (float(i) + 0.35 + jitter * 0.65) / float(STEPS + 1);
        vec3 p = surfPos + delta * t;
        if (p.x < 0.002 || p.x > 0.998 || p.y < 0.002 || p.y > 0.998) break;
        float sceneZ = float(uDepth.eval(p.xy * uResolution).r) * 0.44;
        float diff = sceneZ - p.z;
        if (diff > 0.024) {
            float distFade = 1.0 - smoothstep(0.16, 0.86, t);
            occ = max(occ, smoothstep(0.024, 0.135, diff) * distFade);
        }
    }
    return 1.0 - occ * 0.44;
}

half4 main(vec2 pos) {
    vec2 uv = pos / max(uResolution, vec2(1.0));
    float depth = float(uDepth.eval(pos).r);
    vec3 rawAlbedo = vec3(uAlbedo.eval(pos).rgb);
    vec3 albedo = pow(max(rawAlbedo, vec3(0.001)), vec3(1.10));

    vec3 nRaw = vec3(uNormals.eval(pos).rgb) * 2.0 - 1.0;
    vec3 normal = normalize(vec3(nRaw.x, nRaw.y, max(nRaw.z, 0.18)));

    vec3 surfPos = vec3(uv.x, uv.y, depth * 0.44);
    vec3 lVec = uLightPos - surfPos;
    float d = length(lVec);
    vec3 lDir = normalize(vec3(lVec.x, -lVec.y, lVec.z));

    float ndl = max(dot(normal, lDir), 0.0);
    float wrap = clamp((dot(normal, lDir) + 0.30) / 1.30, 0.0, 1.0);
    float atten = 1.0 / (1.0 + d * d * 7.5);
    float shadow = softRaymarchShadow(pos, surfPos, uLightPos);

    vec3 halfVec = normalize(lDir + vec3(0.0, 0.0, 1.0));
    float spec = pow(max(dot(normal, halfVec), 0.0), 26.0) * atten * shadow;

    vec3 lightCol = mix(vec3(0.95, 0.96, 1.0), vec3(1.0, 0.87, 0.70), uWarmth);
    vec3 lit = albedo * lightCol * (0.28 * wrap + 0.86 * ndl) * atten * shadow
             + lightCol * spec * 0.30;

    float d2d = length((uv - uLightPos.xy) * vec2(1.0, uResolution.y / max(uResolution.x, 1.0)));
    float touchPool = exp(-d2d * d2d * 18.0) * uTouchGlow;

    vec3 ambient = albedo * uAmbient * vec3(0.78, 0.80, 0.88);
    vec2 vigUv = (uv - 0.5) * vec2(1.12, 1.05);
    float vig = clamp(1.0 - dot(vigUv, vigUv) * 0.50, 0.42, 1.0);

    vec3 color = (ambient + lit + albedo * lightCol * touchPool * 0.34) * vig;
    color = color / (color + vec3(0.58)) * 1.34;
    return half4(clamp(color, 0.0, 1.0), 1.0);
}
```

---

## 2. Interactive Segmented Room Shader (`InteractiveRoomScene`)

Key details:
- Bind `idMapImg` with `sampling={{ filter: FilterMode.Nearest, mipmap: MipmapMode.None }}` so object boundaries never fabricate ghost IDs.
- Apply the **razor-thin outer hairline (`r = 1.05`) + two-ring soft outer glow (`g1 = 2.8`, `g2 = 5.4`)** **post-tonemap** in exact CTA accent color (`#F6C386` = `vec3(0.965, 0.765, 0.525)`).

```glsl
uniform shader uAlbedo;
uniform shader uDepth;
uniform shader uNormals;
uniform shader uIdMap;
uniform vec2 uResolution;
uniform vec3 uLightPos;
uniform vec3 uSecondaryLight;
uniform float uSecondaryStrength;
uniform float uAmbient;
uniform float uTouchGlow;
uniform float uOutlineStrength;
uniform vec4 uMaskA; // objects 1..4 active [0..1]
uniform vec4 uMaskB; // objects 5..8 active [0..1]

vec2 toPx(vec2 uv) {
    return clamp(uv, vec2(0.001), vec2(0.999)) * uResolution;
}

float readId(vec2 pos) {
    float r = float(uIdMap.eval(clamp(pos, vec2(0.5), uResolution - vec2(0.5))).r) * 255.0;
    return floor(r / 28.0 + 0.5);
}

float objActive(float id) {
    if (id < 0.5 || id > 8.5) return 0.0;
    if (id < 1.5) return uMaskA.x;
    if (id < 2.5) return uMaskA.y;
    if (id < 3.5) return uMaskA.z;
    if (id < 4.5) return uMaskA.w;
    if (id < 5.5) return uMaskB.x;
    if (id < 6.5) return uMaskB.y;
    if (id < 7.5) return uMaskB.z;
    return uMaskB.w;
}

float softRaymarchShadow(vec2 pos, vec3 surfPos, vec3 lightPos) {
    vec3 delta = lightPos - surfPos;
    if (length(delta.xy) < 0.005) return 1.0;

    float jitter = fract(52.9829189 * fract(dot(pos, vec2(0.06711056, 0.00583715))));
    float occ = 0.0;
    const int STEPS = 20;
    for (int i = 0; i < STEPS; i++) {
        float t = (float(i) + 0.35 + jitter * 0.65) / float(STEPS + 1);
        vec3 p = surfPos + delta * t;
        if (p.x < 0.002 || p.x > 0.998 || p.y < 0.002 || p.y > 0.998) break;
        float sceneZ = float(uDepth.eval(toPx(p.xy)).r) * 0.48;
        float diff = sceneZ - p.z;
        if (diff > 0.025) {
            float distFade = 1.0 - smoothstep(0.18, 0.85, t);
            occ = max(occ, smoothstep(0.025, 0.13, diff) * distFade);
        }
    }
    return 1.0 - occ * 0.46;
}

half4 main(vec2 pos) {
    vec2 uv = pos / max(uResolution, vec2(1.0));
    float depth = float(uDepth.eval(pos).r);
    float idC = readId(pos);
    float act = objActive(idC);

    vec3 rawAlbedo = vec3(uAlbedo.eval(pos).rgb);
    vec3 albedo = pow(max(rawAlbedo, vec3(0.001)), vec3(1.12));

    vec3 nRaw = vec3(uNormals.eval(pos).rgb) * 2.0 - 1.0;
    vec3 normal = normalize(vec3(nRaw.x, nRaw.y, max(nRaw.z, 0.16)));

    vec3 surfPos = vec3(uv.x, uv.y, depth * 0.48);

    // Tight localized warm lantern light (never washes out far plaster walls)
    vec3 l1Vec = uLightPos - surfPos;
    float d1 = length(l1Vec);
    vec3 l1Dir = normalize(vec3(l1Vec.x, -l1Vec.y, l1Vec.z));
    float ndl1 = max(dot(normal, l1Dir), 0.0);
    float wrap1 = clamp((dot(normal, l1Dir) + 0.28) / 1.28, 0.0, 1.0);
    float atten1 = 1.0 / (1.0 + d1 * d1 * 10.5);
    float shadow1 = softRaymarchShadow(pos, surfPos, uLightPos);

    vec3 half1 = normalize(l1Dir + vec3(0.0, 0.0, 1.0));
    float spec1 = pow(max(dot(normal, half1), 0.0), 28.0) * atten1 * shadow1;

    vec3 lightCol1 = vec3(1.0, 0.86, 0.68);
    vec3 lit1 = albedo * lightCol1 * (0.26 * wrap1 + 0.88 * ndl1) * atten1 * shadow1
              + lightCol1 * spec1 * 0.34;

    // Gentle practical lamp bounce right around an in-scene lamp
    vec3 l2Vec = uSecondaryLight - surfPos;
    float d2 = length(l2Vec);
    vec3 l2Dir = normalize(vec3(l2Vec.x, -l2Vec.y, l2Vec.z));
    float wrap2 = clamp((dot(normal, l2Dir) + 0.25) / 1.25, 0.0, 1.0);
    float atten2 = 1.0 / (1.0 + d2 * d2 * 16.0);
    vec3 lit2 = albedo * vec3(1.0, 0.80, 0.58) * wrap2 * atten2 * uSecondaryStrength;

    float d2d = length((uv - uLightPos.xy) * vec2(1.0, uResolution.y / max(uResolution.x, 1.0)));
    float touchPool = exp(-d2d * d2d * 20.0) * uTouchGlow;

    vec3 ambient = albedo * uAmbient * vec3(0.76, 0.78, 0.88);
    vec2 vigUv = (uv - 0.5) * vec2(1.14, 1.06);
    float vig = clamp(1.0 - dot(vigUv, vigUv) * 0.55, 0.38, 1.0);
    vec3 roomColor = (ambient + lit1 + lit2 + albedo * lightCol1 * touchPool * 0.28) * vig;

    // Razor-thin outer hairline + whisper-soft outer glow
    float r = 1.05;
    float maxN = max(
        max(max(objActive(readId(pos + vec2(r, 0.0))), objActive(readId(pos + vec2(-r, 0.0)))),
            max(objActive(readId(pos + vec2(0.0, r))), objActive(readId(pos + vec2(0.0, -r))))),
        max(max(objActive(readId(pos + vec2(r * 0.72, r * 0.72))), objActive(readId(pos + vec2(-r * 0.72, r * 0.72)))),
            max(objActive(readId(pos + vec2(r * 0.72, -r * 0.72))), objActive(readId(pos + vec2(-r * 0.72, -r * 0.72)))))
    );
    float outerLine = clamp(maxN - act, 0.0, 1.0);

    float g1 = 2.8;
    float h1 = (
        objActive(readId(pos + vec2(g1, 0.0))) + objActive(readId(pos + vec2(-g1, 0.0))) +
        objActive(readId(pos + vec2(0.0, g1))) + objActive(readId(pos + vec2(0.0, -g1))) +
        objActive(readId(pos + vec2(g1 * 0.71, g1 * 0.71))) + objActive(readId(pos + vec2(-g1 * 0.71, g1 * 0.71))) +
        objActive(readId(pos + vec2(g1 * 0.71, -g1 * 0.71))) + objActive(readId(pos + vec2(-g1 * 0.71, -g1 * 0.71)))
    ) * 0.125;

    float g2 = 5.4;
    float h2 = (
        objActive(readId(pos + vec2(g2, 0.0))) + objActive(readId(pos + vec2(-g2, 0.0))) +
        objActive(readId(pos + vec2(0.0, g2))) + objActive(readId(pos + vec2(0.0, -g2))) +
        objActive(readId(pos + vec2(g2 * 0.71, g2 * 0.71))) + objActive(readId(pos + vec2(-g2 * 0.71, g2 * 0.71))) +
        objActive(readId(pos + vec2(g2 * 0.71, -g2 * 0.71))) + objActive(readId(pos + vec2(-g2 * 0.71, -g2 * 0.71)))
    ) * 0.125;
    float softGlow = clamp((h1 * 0.65 + h2 * 0.35) * (1.0 - act), 0.0, 1.0);

    vec3 selectedLit = albedo * vec3(1.05, 0.99, 0.92) * (0.68 + 0.42 * wrap1)
                     + vec3(1.0, 0.90, 0.74) * spec1 * 0.26;
    vec3 color = mix(roomColor, max(roomColor, selectedLit), act * 0.88);
    color = clamp(color / (color + vec3(0.56)) * 1.32, 0.0, 1.0);

    // Exact CTA button hex (#F6C386) applied post-tonemap
    vec3 accentColor = vec3(0.965, 0.765, 0.525);
    color = mix(color, accentColor, softGlow * 0.22 * uOutlineStrength);
    color = mix(color, accentColor, outerLine * 0.82 * uOutlineStrength);
    return half4(clamp(color, 0.0, 1.0), 1.0);
}
```

## 3. Jest Mock Reminder (React Native)

If your test suite mocks `@shopify/react-native-skia`, export `FilterMode: { Nearest: 0, Linear: 1 }` and `MipmapMode: { None: 0, Nearest: 1, Linear: 2 }` alongside `Canvas`, `Fill`, `Shader`, `ImageShader`, `Skia`, and `useImage`.
