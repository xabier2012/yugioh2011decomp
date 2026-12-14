// The four 3D lights of the scripts (SCRIPT_OBJECT_LIGHTS, see script.c): a pool of
// ScriptLights, each run by its own commands and loaded into the light registers.
//
// The initializers of the local arrays (ids, dirs, colors) are this file's .rodata. With
// -ipa file, mwcc emits them sorted by size (colors, ids, dirs), as in the ROM; their names in
// symbols.txt are the compiler's (@NNN).
#pragma thumb on

#include "functions.h"
#include "fx.h"
#include "mi.h"
#include "registers.h"
#include "script.h"

typedef struct {
    /* 0x0 */ ScriptLights *lights;
    /* 0x4 */ s32 count;
} ScriptLightsPool;


// The pool: a static local reached through an inline getter, as for the cameras
// (script_camera_pool.c).
static inline ScriptLightsPool *GetLightPool(void) {
    static ScriptLightsPool pool;

    return &pool;
}

// Allocates `count` light objects.
BOOL ScriptLights_InitPool(s32 count) {
    ScriptLightsPool *pool = GetLightPool();

    MIi_CpuClear32(0, pool, sizeof(ScriptLightsPool));
    GetLightPool()->count = count;
    if (GetLightPool()->lights == NULL) {
        u32 size = count * sizeof(ScriptLights);

        pool->lights = Heap_Alloc(size, 4, 5);
        MIi_CpuClear32(0, pool->lights, size);
    }
    return TRUE;
}

BOOL ScriptLights_FreePool(void) {
    ScriptLightsPool *pool = GetLightPool();

    if (GetLightPool()->lights != NULL) {
        Heap_Free(pool->lights);
        pool->lights = NULL;
    }
    return TRUE;
}

// Takes a free light object, points it at the commands at `arg` and gives it the default lights.
ScriptLights *ScriptLights_Create(u32 arg) {
    ScriptLightsPool *pool = GetLightPool();
    ScriptLights *lights;
    s32 i;

    for (i = 0; i < GetLightPool()->count; i++) {
        if (pool->lights[i].base.pc == NULL) {
            break;
        }
    }
    if (i >= GetLightPool()->count) {
        return NULL;
    }
    lights = &pool->lights[i];
    MIi_CpuClear32(0, lights, sizeof(ScriptLights));
    lights->base.pc = (u32 *)arg;
    ScriptLights_Reset(lights);
    return lights;
}

BOOL ScriptLights_Delete(ScriptLights *lights) {
    if (lights->base.pc == NULL) {
        return FALSE;
    }
    lights->base.pc = NULL;
    return TRUE;
}

// Command operands (see ScriptObject_GetOperand): the light index has its kind in bits 20-23 of the
// command word, the other values in bits 16-19.
#define INDEX_ARG(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 20) & 0xF, (value))
#define ARG(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xF, (value))

// Runs the commands for this frame: the common ones (ScriptObject_Run) and SCRIPT_LIGHTS_CMD_*.
BOOL ScriptLights_Run(ScriptLights *lights) {
    VecFx16 dir;
    u32 *start = lights->base.pc;

    while (!ScriptObject_Run(&lights->base)) {
        switch (SCRIPT_OPCODE(lights->base.pc[0])) {
        case SCRIPT_LIGHTS_CMD_RESET:
            ScriptLights_Reset(lights);
            lights->base.pc++;
            break;
        case SCRIPT_LIGHTS_CMD_SET_DIR: {
            s32 index = INDEX_ARG(lights, lights->base.pc[0] & 0xFFFF);

            dir.x = ARG(lights, lights->base.pc[1] & 0xFFFF);
            dir.y = ARG(lights, (lights->base.pc[1] >> 16) & 0xFFFF);
            dir.z = ARG(lights, lights->base.pc[2] & 0xFFFF);
            VEC_Fx16Normalize(&dir, &dir);
            lights->lights[index].dir = dir;
            lights->base.pc += 3;
            break;
        }
        case SCRIPT_LIGHTS_CMD_SET_COLOR: {
            s32 index = INDEX_ARG(lights, lights->base.pc[0] & 0xFFFF);
            s32 r = ARG(lights, lights->base.pc[1] & 0xFFFF);
            s32 g = ARG(lights, (lights->base.pc[1] >> 16) & 0xFFFF);
            s32 b = ARG(lights, lights->base.pc[2] & 0xFFFF);

            lights->lights[index].color = r | (g << 5) | (b << 10);
            lights->base.pc += 3;
            break;
        }
        }
        if (lights->base.pc != start) {
            lights->base.idleFrames = 0;
        }
    }
    lights->base.idleFrames++;
    return TRUE;
}

// Loads the four lights into the 3D engine.
BOOL ScriptLights_Draw(ScriptLights *lights) {
    u32 ids[4] = {0, 1, 2, 3};
    s32 i;

    for (i = 0; i < 4; i++) {
        ScriptLight *light = &lights->lights[i];

        REG_LIGHT_VECTOR = (ids[i] << 30) | (((light->dir.x >> 3) & 0x3FF) |
                                             (((light->dir.y >> 3) & 0x3FF) << 10) |
                                             (((light->dir.z >> 3) & 0x3FF) << 20));
        REG_LIGHT_COLOR = light->color | (ids[i] << 30);
    }
    return TRUE;
}

// Four white lights from the corners of a cube.
BOOL ScriptLights_Reset(ScriptLights *lights) {
    VecFx16 dirs[4] = {
        {0x800, -0x800, 0x800},
        {-0x800, -0x800, -0x800},
        {0x800, 0x800, -0x800},
        {-0x800, 0x800, 0x800},
    };
    u16 colors[4] = {0x7FFF, 0x7FFF, 0x7FFF, 0x7FFF};
    ScriptLight *light;
    s32 i;

    for (i = 0; i < 4; i++) {
        light = &lights->lights[i];
        VEC_Fx16Normalize(&dirs[i], &dirs[i]);
        light->dir = dirs[i];
        light->color = colors[i];
    }
    return TRUE;
}
