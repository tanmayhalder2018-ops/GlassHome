---
name: cartoon-3d-characters
description: Give the people in any 3D video (Blender/bpy or Three.js) the user's standard look, polished organic Pixar-lite CGI cartoon characters with expressive faces, woven clothes and soft motion, instead of robotic primitive shapes. Use whenever a 3D video or scene contains people, or when the user types /cartoon-3d-characters.
---

# 3D cartoon characters

The user's standard for people in 3D videos. When upgrading an existing scene, change **only** the characters: environment, instancing, PBR textures, reflections, bloom, volumetric light and colour grading stay as they are. Designs are original; "Motu Patlu / Pixar-lite" is the style, not characters to copy. Flat 2D and painted styles keep their own look.

1. **Organic geometry, no raw primitives**
   - Lathed or sculpted torso, head and clothing silhouettes (`LatheGeometry`), never boxes or stiff cylinders.
   - Arms, legs and rounded joints as tubes along Catmull-Rom curves, naturally bent.
   - Bevelled or smoothly layered hair, collar, shoes and outfit details, so the silhouette feels sculpted and cohesive.
2. **Skin and fabric**
   - Skin: `MeshPhysicalMaterial` / Principled BSDF, roughness 0.45, metalness 0, clearcoat 0.12, gentle sheen.
   - Clothes: a distinct roughness for each fabric, 0.75-0.9, with subtle procedural weave or pattern textures.
3. **Expressive face**
   - Slightly recessed eye sockets, glossy white eyeballs (roughness 0.05), detailed canvas-textured iris and pupil.
   - Curved, articulated eyebrows; rounded eyelids that blink; a sculpted nose; a shaped mouth that fits the personality.
4. **Fluid secondary motion**
   - Eased sine motion: chest breathing, weight shift between the feet, soft head bob, periodic blinking, slight squash and stretch.
5. **Lighting**
   - Every character mesh casts and receives shadows (`castShadow`, `receiveShadow`) and sits in the scene's own light and grade.

## Working example (Blender)

`banaras-aarti/characters.py`: `sculpt()` blends soft volumes, `tube()` sweeps splines, `make_head()` and `Face` build faces, `fabric()` and `skin()` are the materials, `animate_priest()` and `animate_crowd()` the motion. Reuse it rather than starting again.

## Checks before the full render

- Close-ups of every design under plain light, then real frames from each shot.
- A strip of consecutive frames to check the motion.
- When upgrading: compare the same frames before and after. Only the characters, their shadows and their reflections may differ. Give characters their own random generator so the scene's random sequence stays the same.
