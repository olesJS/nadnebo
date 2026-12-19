import { ShaderMaterial, TextureLoader, Vector3 } from "three";

export const DAY_TEXTURE = "/textures/earth-day.jpg";
export const NIGHT_TEXTURE = "/textures/earth-night.jpg";

const vertexShader = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormalWorld;

  void main() {
    vUv = uv;
    // World space: three-globe rotates the globe mesh, the sun direction is given in world space.
    vNormalWorld = normalize(mat3(modelMatrix) * normal);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform sampler2D dayMap;
  uniform sampler2D nightMap;
  uniform vec3 sunDirection;
  uniform float sunKnown; // 0 until the subsolar point is loaded: show the day side everywhere
  uniform float redMode;  // 1 in the night theme: monochrome red, as the rest of the page

  varying vec2 vUv;
  varying vec3 vNormalWorld;

  // Half-width of the twilight band in cos(solar zenith angle): sin 6° ≈ 0.105, civil twilight.
  const float TWILIGHT = 0.105;

  void main() {
    // cos of the solar zenith angle at this surface point; 0 on the geometric terminator.
    float cosZenith = dot(normalize(vNormalWorld), sunDirection);
    float dayWeight = mix(1.0, smoothstep(-TWILIGHT, TWILIGHT, cosZenith), sunKnown);
    vec3 day = texture2D(dayMap, vUv).rgb;
    vec3 night = texture2D(nightMap, vUv).rgb;
    vec3 color = mix(night, day, dayWeight);
    // Red filter: keep only the brightness and tint it, dimmed so the globe does not dazzle.
    float luma = dot(color, vec3(0.299, 0.587, 0.114));
    vec3 red = vec3(1.0, 0.18, 0.1) * luma * 0.7;
    gl_FragColor = vec4(mix(color, red, redMode), 1.0);
  }
`;

/**
 * Globe material that blends the NASA day (Blue Marble) and night (Black Marble) textures
 * by the direction to the Sun. Textures stay in their stored (sRGB) encoding and are written
 * out unchanged, as with an unlit material.
 */
export function createDayNightMaterial(): ShaderMaterial {
  const loader = new TextureLoader();
  return new ShaderMaterial({
    uniforms: {
      dayMap: { value: loader.load(DAY_TEXTURE) },
      nightMap: { value: loader.load(NIGHT_TEXTURE) },
      sunDirection: { value: new Vector3(1, 0, 0) },
      sunKnown: { value: 0 },
      redMode: { value: 0 },
    },
    vertexShader,
    fragmentShader,
  });
}

/**
 * Points the terminator at the Sun. `toSun` is any vector from the globe centre towards the
 * subsolar point in world coordinates (e.g. `getCoords(lat, lon)`); `null` lights the whole globe.
 */
export function setSunDirection(material: ShaderMaterial, toSun: { x: number; y: number; z: number } | null): void {
  material.uniforms.sunKnown.value = toSun ? 1 : 0;
  if (toSun) (material.uniforms.sunDirection.value as Vector3).set(toSun.x, toSun.y, toSun.z).normalize();
}

/** Red filter of the night theme: the textures keep only their brightness, tinted red. */
export function setRedMode(material: ShaderMaterial, on: boolean): void {
  material.uniforms.redMode.value = on ? 1 : 0;
}

export function disposeDayNightMaterial(material: ShaderMaterial): void {
  material.uniforms.dayMap.value.dispose();
  material.uniforms.nightMap.value.dispose();
  material.dispose();
}
