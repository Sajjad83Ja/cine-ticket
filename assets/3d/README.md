# CineTicket 3D hero (`assets/3d/`)

Procedural, cinema-themed hero centrepiece for the CineTicket landing page: a **retro film
projector** on a dark round stage, casting a warm amber beam onto a **glowing curved cinema
screen** framed by red velvet curtains, with a perforated **film strip** looping out of the
top reel and a floating **ticket stub** in front. One readable silhouette, built for a
near-black page (`#07070b`).

Everything is generated from Blender primitives by `build_hero.py` — no external assets,
no image textures, no cameras/lights inside the GLB.

## Deliverables

| File | What | Size |
|---|---|---|
| `hero.glb` | Runtime model for React Three Fiber (glTF 2.0 binary, plain, no Draco/meshopt) | **538,432 bytes (~0.53 MB)** |
| `hero-poster.webp` | Fallback poster rendered from the hero camera, 1920x1080, dark `#07070b` background | **86,232 bytes (~84 KB)** |
| `build_hero.py` | Re-runnable bpy generator (model + poster render + GLB export) | — |
| `README.md` | This file | — |

Budgets (AC-47): GLB <= 3 MB (actual 0.53 MB), <= 200k triangles (actual **22,546**),
poster <= 400 KB (actual 84 KB), >= 1600 px wide (actual 1920 px).

## Model facts

- **Triangles:** 22,546 (verts 12,719). **Draw calls:** 33 primitives across 7 mesh nodes.
- **Materials:** 25, Principled BSDF only, solid colours (no textures, `images: 0`). Uses one
  glTF extension: `KHR_materials_emissive_strength` (supported by three.js `GLTFLoader`).
- **Nodes (7):**

| Node | Tris | Role |
|---|---|---|
| `Stage` | 6,120 | Round dark platform (r 1.95 m), red carpet runner, brass rim, projector pedestal, teal accent arcs |
| `Screen` | 7,360 | Curved charcoal frame, emissive amber screen face with retro-sunset motif, gold rim, red velvet curtains + valance |
| `Projector` | 6,492 | Projector body, lamp house, two reels (big r 0.39 m, small r 0.20 m), lens barrel with emissive glass |
| `Beam` | 336 | Three nested translucent emissive cones (soft / mid / core) from lens to screen |
| `FilmStrip` | 470 | Continuous curved ribbon with real perforation holes and 10 emissive frames (amber / red / teal / gold) |
| `Ticket` | 1,008 | Floating cream + red ticket stub with brass text bars and teal seal |
| `Motes` | 760 | Amber dust glints in and around the beam |

### Bounding box (glTF, Y-up, metres)

```
min = (-1.850, 0.000, -1.970)
max = ( 2.108, 2.525,  1.930)
size = 3.958 (X) x 2.525 (Y, height) x 3.900 (Z, depth)
```

- **Orientation:** built Z-up in Blender, exported with `export_yup=True` -> Y-up in glTF.
  The composition faces **+Z in glTF** (Blender -Y -> glTF +Z), i.e. toward the default
  glTF front camera that sits on +Z looking at the origin: projector, screen and ticket
  are visible from the front; the back of the screen is a closed charcoal slab + curtains.
- **Grounded:** the stage bottom is at **Y = 0** in glTF (`min Y = 0.000`); X/Z are centred
  on the stage (origin at stage centre, slightly offset by the composition).
- **Scale:** ~4.0 m wide, ~2.5 m tall — "table-top diorama" scale, sensible for a hero object.

## Emissive materials

| Material | Where | Emissive strength |
|---|---|---|
| `LensGlow` | projector lens glass | 6.0 |
| `MoteAmber` | dust motes | 3.4 |
| `BeamSoft` / `BeamGlow` / `BeamCore` | beam cones (alpha 0.10 / 0.15 / 0.20, `BLEND`) | 2.2 / 2.6 / 3.6 |
| `ScreenSun` | sun disc + halo + title bars on screen | 2.6 |
| `TealGlow` | stage accents, projector vents, ticket seal | 1.48 |
| `ScreenAmber` / `ScreenStripe` | screen face / maroon stripes | 1.0 / 1.0 |
| `FilmFrameAmber/Red/Teal/Gold` | film frames | 1.0 |
| `BrassGlow` | stage ring, curtain fringe, ticket text bars | 1.0 |

All other materials are non-emissive (charcoal, dark metal, brass, red velvet, red carpet,
red film, ticket paper, ink).

## React Three Fiber — framing and lighting

The GLB contains **no lights and no camera**; light it in the scene.

**Camera / framing (perspective, 35-45° FOV):**
- Model is ~4.0 m wide x 2.5 m tall x 3.9 m deep, grounded at Y=0, front facing +Z.
- Front hero framing: camera at roughly `position={[-0.8, 2.6, 7.2]}` looking at
  `[0.0, 1.15, 0.0]`, FOV 38-42°, `model.position={[0, -1.1, 0]}` if you want it vertically
  centred in the viewport. The poster camera (Blender, 50 mm / 36 mm sensor ≈ 39.6° horizontal
  FOV) sits at `(-3.35, 2.85, 7.35)` looking at `(0.05, 1.14, -0.0)` in glTF axes — use
  that as the reference "poster" angle.
- The three-quarter angle (camera around `x = -3.3, z = +7.3`, slightly above) shows the
  projector reels, beam, screen and ticket all at once — recommended default.
- Model fits a 360 px-wide container cleanly; the silhouette reads from front and 3/4.
- For an interactive hero: slow `useFrame` Y-rotation of ±15-20° (or pointer parallax) around
  the stage centre works well; the back of the screen is closed (charcoal slab + curtains), so
  keep rotation modest (< 45°) if you want the screen always readable.

**Lighting suggestion (matches the poster):**
- `scene.background = new THREE.Color('#07070b')`; fog optional.
- Key: warm amber `#ffb347` spot/point from the projector lens toward the screen
  (the model's own emissives + `KHR_materials_emissive_strength` carry the glow in the
  browser; add a small warm `pointLight` just past the lens barrel at about `[-0.20, 1.0, 0.0]`
  for spill).
- Cool teal rim: `#2fd6c9` directional/spot from back-left (behind the projector, high).
- Warm rim: `#ffd9a0` from back-right (behind the screen).
- Soft cool front fill: `#cfd6ff` area/hemisphere at low intensity so the charcoal body reads
  against the dark background.
- Use ACES Filmic / AgX tone mapping (`gl.toneMapping = THREE.ACESFilmicToneMapping`,
  exposure ~1.0-1.15) and `renderer.outputColorSpace = SRGBColorSpace`; the emissive
  strengths are tuned for a tone-mapped pipeline. Optionally add a bloom pass (UnrealBloomPass)
  with threshold ~0.85, strength ~0.5, radius ~0.6 to match the poster's glow.
- `useGLTF` materials are standard `MeshStandardMaterial`; `Beam*` materials arrive with
  `transparent: true, depthWrite: false`-able alpha (alphaMode BLEND). Set
  `beamMesh.material.depthWrite = false` and `renderOrder = 2` if you see sorting artifacts.
- Environment: a dark `Environment` preset at low `environmentIntensity` (~0.25-0.4) gives the
  brass and dark metal some reflections; no HDRI is required.

## Regenerating

Requirements: Blender 5.x (built and tested on **5.3.1**, EEVEE). From the repo root:

```bash
# full build: renders hero-poster.webp and exports hero.glb into assets/3d/
blender -b --factory-startup -P assets/3d/build_hero.py

# fast preview only (1280x720 PNG, no GLB, no poster) — for iterating on the look
blender -b --factory-startup -P assets/3d/build_hero.py -- --preview
blender -b --factory-startup -P assets/3d/build_hero.py -- --preview --view three_quarter
blender -b --factory-startup -P assets/3d/build_hero.py -- --preview --fog 0.0
```

On Windows the binary is usually
`"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`.

Flags (after `--`): `--preview`, `--view poster|front|three_quarter|left|right|back|top`,
`--no-export`, `--no-render`, `--out PATH`, `--vt`, `--look`, `--exp`, `--fog FLOAT`,
`--samples N`.

The script writes the poster directly as **WebP** (`scene.render.image_settings.file_format
= 'WEBP'`, quality 88, 1920x1080) — no post-conversion step is needed on Blender 5.3. The
poster render uses a temporary volumetric fog box and bloom compositor (EEVEE) that are **not**
part of the exported GLB; the GLB is exported with `use_selection=True` on the 7 hero meshes
only (`export_cameras=False`, `export_lights=False`, `export_animations=False`,
`export_apply=True`, `export_yup=True`, no Draco/meshopt, no textures).

Output is deterministic (fixed geometry, fixed light setup); a full run takes ~40 s on this
machine (EEVEE, 96 samples, 1920x1080).

## Verification

- GLB header `glTF`, version 2, length matches file size; 7 meshes, 25 materials, 0 images,
  0 cameras, no lights extension.
- Re-imported `hero.glb` into a clean Blender 5.3 scene: 7 meshes, 22,546 triangles, same
  bounding box and materials; renders correctly with a simple three-light setup.
- Poster: 1920x1080 WebP, background corners `rgb(7, 8, 14)` vs site `#07070b` (7, 7, 11).
