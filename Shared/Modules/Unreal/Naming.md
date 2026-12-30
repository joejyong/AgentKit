---
type: guide
authority: supporting
retrieval: normal
updated: 2026-12-20
summary: "Unreal asset names, including mesh, skeleton, widget, struct and texture examples."
---

# Unreal asset naming

Use this guide when creating, importing, duplicating, generating or renaming
assets in the Content Browser. Check the final names of any extra assets the
importer creates, including skeletons, materials and physics assets.
Editing or reimporting an existing asset keeps its name unless the task includes a rename.

## Meshes, skeletons, widgets and structs

| Type | Prefix | Example |
| --- | --- | --- |
| Skeletal mesh | `SKM_` | `SKM_DockWorker` |
| Skeleton | `SK_` | `SK_DockWorker` |
| Static mesh | `SM_` | `SM_Toolbox` |
| Widget Blueprint | `WBP_` | `WBP_Toolbox` |
| Blueprint struct | `S` | `SItemStats` |
| C++ struct | `F` | `FItemStats` |

Use the language where the struct is defined. Exposing a C++ struct to
Blueprint leaves its `F` prefix intact. Neither struct prefix takes an
underscore. Reserve `SK_` for the skeleton.

## Build the name

1. Pick one short base name for related assets. Use the same spelling in
   `SM_DockGate`, `M_DockGate` and `T_DockGate_N`. Write words together as
   `DockGate`. Stick to ASCII letters, digits and underscores.
2. Add variants after the base. Use a meaningful name for a specific version,
   as in `MI_DockGate_Rusted`. For interchangeable versions start at `01`,
   as in `SM_DockGate_Rusted_01` and `SM_DockGate_Rusted_02`.
   If two digits run out, look for a more specific grouping first.
3. Apply the type's prefix and suffix exactly as shown below. Omit unused
   parts. A texture for the second gate could be `T_DockGate_Rusted_02_N`.
   Some suffixes join directly to the name, as in `BP_CargoComponent`.

## Type reference

Use the most specific row that fits. For a data asset, use its class to
choose the prefix. Redirectors have no naming pattern. For a type the
table does not cover, check the project's rules and examples for that class.

### Blueprints and data

| Type | Example |
| --- | --- |
| Blueprint | `BP_Cargo` |
| Blueprint component | `BP_CargoComponent` |
| Interface | `BPI_Cargo` |
| Function library | `BPFL_Cargo` |
| Macro library | `BPML_Cargo` |
| Tutorial | `TBP_LoadCrane` |
| Enumeration | `ECargoState` |
| Data table | `DT_Cargo` |
| Curve table | `Curve_Cargo_Table` |
| Float, vector and colour curves | `Curve_Lift_Float`, `Curve_Lift_Vector`, `Curve_Lift_Color` |
| Object library | `OL_Cargo` |

### Levels and sequences

| Type | Example |
| --- | --- |
| Map without a role suffix | `Shipyard` |
| Persistent level | `Shipyard_P` |
| Audio and lighting levels | `Shipyard_Audio`, `Shipyard_Lighting` |
| Geometry and gameplay levels | `Shipyard_Geo`, `Shipyard_Gameplay` |
| Level sequence | `LS_CraneLift` |
| Camera animation | `CA_CraneLift` |
| Matinee data | `Matinee_CraneLift` |

### Animation, physics and Paper 2D

| Type | Example |
| --- | --- |
| Animation Blueprint | `ABP_DockWorker` |
| Sequence, montage and composite | `A_DockWorker_Lift`, `AM_DockWorker_Lift`, `AC_DockWorker_Lift` |
| Aim offset, including 1D | `AO_DockWorker` |
| Blend space, including 1D | `BS_DockWorker_Walk` |
| Rig and morph target | `Rig_DockWorker`, `MT_DockWorker_Smile` |
| Physics asset | `PHYS_DockWorker` |
| Physical material | `PM_Steel` |
| Destructible mesh | `DM_Crate` |
| Sprite and flipbook | `SPR_Spark_01`, `PFB_Spark` |
| Sprite sheet and atlas group | `SS_Spark`, `SPRG_Spark` |
| Tile map and tile set | `TM_Shipyard`, `TS_Shipyard` |

### Materials, effects and environment

| Type | Example |
| --- | --- |
| Material and instance | `M_Steel`, `MI_Steel_Brushed` |
| Decal material and instance | `M_Spill_Decal`, `MI_Spill_Oil_Decal` |
| Material function and parameter collection | `MF_Rust`, `MPC_Weather` |
| Post process material | `PP_Fog` |
| Subsurface profile | `SP_Wax` |
| Particle system | `PS_Welding` |
| Static and animated vector fields | `VF_Wind`, `VFA_Wind` |
| Foliage type, landscape grass and layer | `FT_Reeds`, `LG_Reeds`, `LL_Mud` |
| Substance graph instance and instance factory | `SGI_Rust`, `SIF_Rust` |

### Textures

Start a regular texture with `T_`. Put its use at the end of the name.

| Use | Suffix |
| --- | --- |
| Base colour, albedo or diffuse | `_D` |
| Normal | `_N` |
| Roughness | `_R` |
| Opacity or alpha | `_A` |
| Ambient occlusion | `_O` |
| Bump | `_B` |
| Emissive | `_E` |
| Mask or metallic | `_M` |
| Specular | `_S` |

For packed textures, read the channels in RGB order and join their letters.
`T_Steel_ORM` stores occlusion in red, roughness in green and metallic in blue.
For base colour with opacity in alpha, either `_D` or `_DA` works.

| Other texture type | Example |
| --- | --- |
| Cube and media textures | `TC_Harbour`, `MT_Monitor` |
| Render target and cube render target | `RT_Monitor`, `RTC_Harbour` |
| Light profile | `TLPFloodlight` |

### Artificial intelligence

| Type | Example |
| --- | --- |
| Controller | `AIC_Guard` |
| Behaviour tree and blackboard | `BT_Guard`, `BB_Guard` |
| Decorator, service and task | `BTDecorator_HasKey`, `BTService_FindGate`, `BTTask_OpenGate` |
| Environment query and query context | `EQS_Patrol`, `EQS_PatrolContext` |

### Sound and media

| Type | Example |
| --- | --- |
| Sound wave and cue | `A_Foghorn`, `A_Foghorn_Cue` |
| Sound class and its concurrency asset | `Machinery`, `Machinery_SC` |
| Attenuation, mix and reverb | `ATT_Foghorn`, `Mix_Docks`, `Reverb_Warehouse` |
| Dialogue voice and wave | `DV_Foreman`, `DW_Foreman_Greeting` |
| Media sound wave, player and file source | `MSW_Training`, `MP_Training`, `FMS_Training` |

### Interface and input

| Type | Example |
| --- | --- |
| Font | `Font_Signage` |
| Slate brush and widget style | `Brush_Panel`, `Style_Panel` |
| Touch interface | `TI_Crane` |
| Force feedback effect | `FFE_CraneLift` |

## Source and scope

Based on [Allar's Unreal style guide, section 1](https://github.com/Allar/ue5-style-guide/blob/198a8550947de91f19362dabf57fbd1f1cdf0904/README.md#1)
by Gamemakin LLC ([MIT licence](https://github.com/Allar/ue5-style-guide/blob/198a8550947de91f19362dabf57fbd1f1cdf0904/LICENSE)).
The table at the top takes precedence over upstream examples. It changes the
three mesh and skeleton prefixes, selects the struct prefix by language and
retains `WBP_`. Folder layout is a separate project decision.
