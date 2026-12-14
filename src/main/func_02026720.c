// The four 3D lights of the scripts (script object type 2, see func_02024778.c): a pool of
// UnkStruct_02026788, each run by its own commands and loaded into the light registers.
//
// The initializers of the local arrays (ids, dirs, colors) are this file's .rodata. With
// -ipa file, mwcc emits them sorted by size (colors, ids, dirs), as in the ROM; their names in
// symbols.txt are the compiler's (@NNN).
#pragma thumb on

#include "functions.h"
#include "registers.h"
#include "script.h"

typedef struct {
    /* 0x0 */ UnkStruct_02026788 *lights;
    /* 0x4 */ s32 count;
} UnkStruct_02121a14;

void func_0203ddc8(Vec16 *src, Vec16 *dest);

// The pool: a static local reached through an inline getter, as for the cameras
// (func_02025dd4.c).
static inline UnkStruct_02121a14 *GetLightPool(void) {
    static UnkStruct_02121a14 pool;

    return &pool;
}

// Allocates `count` light objects.
BOOL func_02026720(s32 count) {
    UnkStruct_02121a14 *pool = GetLightPool();

    func_020894c8(0, pool, sizeof(UnkStruct_02121a14));
    GetLightPool()->count = count;
    if (GetLightPool()->lights == NULL) {
        u32 size = count * sizeof(UnkStruct_02026788);

        pool->lights = func_02016468(size, 4, 5);
        func_020894c8(0, pool->lights, size);
    }
    return TRUE;
}

BOOL func_02026764(void) {
    UnkStruct_02121a14 *pool = GetLightPool();

    if (GetLightPool()->lights != NULL) {
        func_020164dc(pool->lights);
        pool->lights = NULL;
    }
    return TRUE;
}

// Takes a free light object, points it at the commands at `arg` and gives it the default lights.
UnkStruct_02026788 *func_02026788(u32 arg) {
    UnkStruct_02121a14 *pool = GetLightPool();
    UnkStruct_02026788 *lights;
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
    func_020894c8(0, lights, sizeof(UnkStruct_02026788));
    lights->base.pc = (u32 *)arg;
    func_02026998(lights);
    return lights;
}

BOOL func_020267d8(UnkStruct_02026788 *lights) {
    if (lights->base.pc == NULL) {
        return FALSE;
    }
    lights->base.pc = NULL;
    return TRUE;
}

// Command operands (see func_020253c4): the light index has its kind in bits 20-23 of the
// command word, the other values in bits 16-19.
#define INDEX_ARG(obj, value) func_020253c4(&(obj)->base, ((obj)->base.pc[0] >> 20) & 0xF, (value))
#define ARG(obj, value) func_020253c4(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xF, (value))

// Runs the commands for this frame: 0x30 resets the lights, 0x31 sets a light's direction,
// 0x32 its color.
BOOL func_020267ec(UnkStruct_02026788 *lights) {
    Vec16 dir;
    u32 *start = lights->base.pc;

    while (!func_02024f30(&lights->base)) {
        switch (lights->base.pc[0] >> 24) {
        case 0x30:
            func_02026998(lights);
            lights->base.pc++;
            break;
        case 0x31: {
            s32 index = INDEX_ARG(lights, lights->base.pc[0] & 0xFFFF);

            dir.x = ARG(lights, lights->base.pc[1] & 0xFFFF);
            dir.y = ARG(lights, (lights->base.pc[1] >> 16) & 0xFFFF);
            dir.z = ARG(lights, lights->base.pc[2] & 0xFFFF);
            func_0203ddc8(&dir, &dir);
            lights->lights[index].dir = dir;
            lights->base.pc += 3;
            break;
        }
        case 0x32: {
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
BOOL func_0202692c(UnkStruct_02026788 *lights) {
    u32 ids[4] = {0, 1, 2, 3};
    s32 i;

    for (i = 0; i < 4; i++) {
        UnkStruct_02026788_Light *light = &lights->lights[i];

        REG_LIGHT_VECTOR = (ids[i] << 30) | (((light->dir.x >> 3) & 0x3FF) |
                                             (((light->dir.y >> 3) & 0x3FF) << 10) |
                                             (((light->dir.z >> 3) & 0x3FF) << 20));
        REG_LIGHT_COLOR = light->color | (ids[i] << 30);
    }
    return TRUE;
}

// Four white lights from the corners of a cube.
BOOL func_02026998(UnkStruct_02026788 *lights) {
    Vec16 dirs[4] = {
        {0x800, -0x800, 0x800},
        {-0x800, -0x800, -0x800},
        {0x800, 0x800, -0x800},
        {-0x800, 0x800, 0x800},
    };
    u16 colors[4] = {0x7FFF, 0x7FFF, 0x7FFF, 0x7FFF};
    UnkStruct_02026788_Light *light;
    s32 i;

    for (i = 0; i < 4; i++) {
        light = &lights->lights[i];
        func_0203ddc8(&dirs[i], &dirs[i]);
        light->dir = dirs[i];
        light->color = colors[i];
    }
    return TRUE;
}
