# Where the VPX source answers a table-authoring question

The repo is VPX itself, so the truth about a part or the file format is in the code, not in forum memory. Paths are
relative to the repo root (checked 2026-12-20).

| Question | Read |
|:--|:--|
| What fields does part X have, and its defaults? | `src/parts/<part>.cpp`: `SetDefaults`, `Save`/`Load` (BIFF tags) — spinner, trigger, light, primitive, ramp, surface (wall), kicker, hittarget, gate, flasher, rubber, flipper, bumper, plunger |
| What is a field called in the JSON pack? | `src/utils/JSONSerializer.cpp` (tag-to-JSON maps; `$type` names); an unknown key is silently dropped (`:1857-1864`) |
| How does a pack load? (images, sounds, meshes, materials, orphan files) | `src/parts/pintable.cpp` around `:2700-2990`; the spec is `docs/VPZ File Format.md` (preliminary) |
| Good part JSON to copy | `src/assets/exampleTable.vpz/parts/` (Spinner, Ramp1, Kicker1 ...), `src/assets/blankTable.vpz/` |
| Which property can the script set at run time? | `src/core/vpinball.idl` (e.g. ball `X/Y/Z/VelX/VelY/VelZ`, `GetBalls`, `CreateBall`) and `docs/Script API Reference.md` |
| Why does a trigger or light fire/glow in the wrong place? | `src/parts/trigger.cpp`, `light.cpp`: wire/polygon triggers and classic lights use their drag-point outline, not `radius` (builder lessons 5, 11) |
| Command-line options (`-Convert`, `-Audit`, `-PrefPath`, `-Ini`, `-TableIni`, `-CaptureAttract`) | `src/core/AppCommands.cpp:697-765`, `docs/Command Line.md` |
| Where do logs and settings live? | `src/core/FileLocator.cpp` (`SetupPrefPath`, `SetPrefPath`), `src/utils/Logger.cpp:160`; `docs/FileLayout.md` |
| `Debug.Print` silent? | `src/core/ScriptInterpreter.cpp:717-745`: skipped for locked tables |
| Physics values and conventions | `docs/JP's VPX Physics 2026.pdf` and its `.vpp`/`.mat` presets, `docs/PhysicValues.txt`, `docs/PhysicsPM5.txt` |
| Lights, views, upgrading old tables | `docs/Lights.md`, `docs/View Setup.md`, `docs/Upgrading Table 10.8.md`, `docs/Upgrading Table 10.9.0.md` |
| Fork-only features that change play (Ball History, cupped inserts) | `CLAUDE.md` at the repo root |

## Image and mesh work in a pack (measured on the NBC pack, 2026-12-20)

- `images/<name>.<ext>` plus `images/<name>.json` (`import_path`, `width`, `height`, `alpha_test`, `opaque`).
  **The size comes from the JSON when present** (`pintable.cpp:2910-2926`): when you replace an image with one of a
  different size, update `width`/`height` or delete those two keys so VPX measures the file. A file with no JSON
  sidecar loads with default properties under its file name.
- Keep image sizes multiples of 4: Direct3D 12 can't BC7-compress others and warns per image (4x GPU memory).
- Primitives with `use_mesh: true` keep their vertices in `meshes/<part>.glb` (`"mesh": "meshes/X.glb"`); edit those
  with a glTF tool and keep the file name. `mesh_file` is only the original import name.
- NBC's pack held 785 png, 206 webp, 1 exr, 2 hdr images: plenty of real tables store baked lighting as images, so a
  look change can mean re-baking, not just swapping a texture.
