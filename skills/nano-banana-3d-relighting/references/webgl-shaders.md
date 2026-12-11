# WebGL GLSL Shaders

Drop-in WebGL 1 fragment shader matching the React Native Skia shader visually 1:1.

## Texture Binding Rules
- `uAlbedo`, `uDepth`, `uNormals`: `gl.LINEAR` + `gl.CLAMP_TO_EDGE`
- `uIdMap`: **`gl.NEAREST` + `gl.CLAMP_TO_EDGE`** (mandatory to prevent ghost IDs on borders)
- Use `coverUv` so any viewport aspect ratio crops identically to CSS `object-fit: cover` and aligns 1:1 with DOM overlay pins.

## Interactive Room Fragment Shader (WebGL 1 GLSL)

```glsl
precision highp float;

varying vec2 vUv;
uniform sampler2D uAlbedo;
uniform sampler2D uDepth;
uniform sampler2D uNormals;
uniform sampler2D uIdMap;
uniform vec2 uCanvasSize;
uniform vec2 uImgSize;
uniform vec3 uLightPos;
uniform vec3 uSecondaryLight;
uniform float uSecondaryStrength;
uniform float uAmbient;
uniform float uOutlineStrength;
uniform vec4 uMaskA;
uniform vec4 uMaskB;

vec2 coverUv(vec2 uv) {
    float cAspect = uCanvasSize.x / max(uCanvasSize.y, 1.0);
    float iAspect = uImgSize.x / max(uImgSize.y, 1.0);
    vec2 outUv = uv;
    if (cAspect > iAspect) {
        float scale = iAspect / cAspect;
        outUv.y = (uv.y - 0.5) * scale + 0.5;
    } else {
        float scale = cAspect / iAspect;
        outUv.x = (uv.x - 0.5) * scale + 0.5;
    }
    return outUv;
}

float readId(vec2 uv) {
    float r = texture2D(uIdMap, clamp(uv, 0.001, 0.999)).r * 255.0;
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

float softRaymarchShadow(vec3 surfPos, vec3 lightPos) {
    vec3 delta = lightPos - surfPos;
    if (length(delta.xy) < 0.005) return 1.0;

    float jitter = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    float occ = 0.0;
    const int STEPS = 20;
    for (int i = 0; i < STEPS; i++) {
        float t = (float(i) + 0.35 + jitter * 0.65) / float(STEPS + 1);
        vec3 p = surfPos + delta * t;
        if (p.x < 0.002 || p.x > 0.998 || p.y < 0.002 || p.y > 0.998) break;
        float sceneZ = texture2D(uDepth, coverUv(p.xy)).r * 0.48;
        float diff = sceneZ - p.z;
        if (diff > 0.025) {
            float distFade = 1.0 - smoothstep(0.18, 0.85, t);
            occ = max(occ, smoothstep(0.025, 0.13, diff) * distFade);
        }
    }
    return 1.0 - occ * 0.46;
}

void main() {
    vec2 uv = coverUv(vUv);
    float depth = texture2D(uDepth, uv).r;
    float idC = readId(uv);
    float act = objActive(idC);

    vec3 rawAlbedo = texture2D(uAlbedo, uv).rgb;
    vec3 albedo = pow(max(rawAlbedo, vec3(0.001)), vec3(1.12));

    vec3 nRaw = texture2D(uNormals, uv).rgb * 2.0 - 1.0;
    vec3 normal = normalize(vec3(nRaw.x, nRaw.y, max(nRaw.z, 0.16)));

    vec3 surfPos = vec3(vUv.x, vUv.y, depth * 0.48);

    vec3 l1Vec = uLightPos - surfPos;
    float d1 = length(l1Vec);
    vec3 l1Dir = normalize(vec3(l1Vec.x, -l1Vec.y, l1Vec.z));
    float ndl1 = max(dot(normal, l1Dir), 0.0);
    float wrap1 = clamp((dot(normal, l1Dir) + 0.28) / 1.28, 0.0, 1.0);
    float atten1 = 1.0 / (1.0 + d1 * d1 * 10.5);
    float shadow1 = softRaymarchShadow(surfPos, uLightPos);

    vec3 half1 = normalize(l1Dir + vec3(0.0, 0.0, 1.0));
    float spec1 = pow(max(dot(normal, half1), 0.0), 28.0) * atten1 * shadow1;

    vec3 lightCol1 = vec3(1.0, 0.86, 0.68);
    vec3 lit1 = albedo * lightCol1 * (0.26 * wrap1 + 0.88 * ndl1) * atten1 * shadow1
              + lightCol1 * spec1 * 0.34;

    vec3 l2Vec = uSecondaryLight - surfPos;
    float d2 = length(l2Vec);
    vec3 l2Dir = normalize(vec3(l2Vec.x, -l2Vec.y, l2Vec.z));
    float wrap2 = clamp((dot(normal, l2Dir) + 0.25) / 1.25, 0.0, 1.0);
    float atten2 = 1.0 / (1.0 + d2 * d2 * 16.0);
    vec3 lit2 = albedo * vec3(1.0, 0.80, 0.58) * wrap2 * atten2 * uSecondaryStrength;

    vec3 ambient = albedo * uAmbient * vec3(0.76, 0.78, 0.88);
    vec2 vigUv = (vUv - 0.5) * vec2(1.14, 1.06);
    float vig = clamp(1.0 - dot(vigUv, vigUv) * 0.55, 0.38, 1.0);
    vec3 roomColor = (ambient + lit1 + lit2) * vig;

    vec2 stepUv = vec2(1.25) / max(uImgSize, vec2(1.0));
    float maxN = max(
        max(max(objActive(readId(uv + vec2(stepUv.x, 0.0))), objActive(readId(uv + vec2(-stepUv.x, 0.0)))),
            max(objActive(readId(uv + vec2(0.0, stepUv.y))), objActive(readId(uv + vec2(0.0, -stepUv.y))))),
        max(max(objActive(readId(uv + stepUv * 0.72)), objActive(readId(uv - stepUv * 0.72))),
            max(objActive(readId(uv + vec2(stepUv.x, -stepUv.y) * 0.72)), objActive(readId(uv + vec2(-stepUv.x, stepUv.y) * 0.72))))
    );
    float outerLine = clamp(maxN - act, 0.0, 1.0);

    vec2 g1 = vec2(3.4) / max(uImgSize, vec2(1.0));
    float h1 = (
        objActive(readId(uv + vec2(g1.x, 0.0))) + objActive(readId(uv + vec2(-g1.x, 0.0))) +
        objActive(readId(uv + vec2(0.0, g1.y))) + objActive(readId(uv + vec2(0.0, -g1.y))) +
        objActive(readId(uv + g1 * 0.71)) + objActive(readId(uv - g1 * 0.71)) +
        objActive(readId(uv + vec2(g1.x, -g1.y) * 0.71)) + objActive(readId(uv + vec2(-g1.x, g1.y) * 0.71))
    ) * 0.125;

    vec2 g2 = vec2(6.5) / max(uImgSize, vec2(1.0));
    float h2 = (
        objActive(readId(uv + vec2(g2.x, 0.0))) + objActive(readId(uv + vec2(-g2.x, 0.0))) +
        objActive(readId(uv + vec2(0.0, g2.y))) + objActive(readId(uv + vec2(0.0, -g2.y))) +
        objActive(readId(uv + g2 * 0.71)) + objActive(readId(uv - g2 * 0.71)) +
        objActive(readId(uv + vec2(g2.x, -g2.y) * 0.71)) + objActive(readId(uv + vec2(-g2.x, g2.y) * 0.71))
    ) * 0.125;
    float softGlow = clamp((h1 * 0.65 + h2 * 0.35) * (1.0 - act), 0.0, 1.0);

    vec3 selectedLit = albedo * vec3(1.05, 0.99, 0.92) * (0.68 + 0.42 * wrap1)
                     + vec3(1.0, 0.90, 0.74) * spec1 * 0.26;
    vec3 color = mix(roomColor, max(roomColor, selectedLit), act * 0.88);
    color = clamp(color / (color + vec3(0.56)) * 1.32, 0.0, 1.0);

    vec3 accentColor = vec3(0.965, 0.765, 0.525);
    color = mix(color, accentColor, softGlow * 0.22 * uOutlineStrength);
    color = mix(color, accentColor, outerLine * 0.82 * uOutlineStrength);
    gl_FragColor = vec4(clamp(color, 0.0, 1.0), 1.0);
}
```
