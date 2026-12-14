// Script cameras (SCRIPT_OBJECT_CAMERA, see script.c), part 1 of 3: the pool of
// ScriptCamera. ScriptCamera_InitPool also sets up the 3D engine on BG0 of the main screen.
// The original file ran from 0x02025dd4 to 0x02026720; it is split because ScriptCamera_InitPool and
// ScriptCamera_Draw do not match yet. The rest is in script_camera_run.c and
// script_camera_state.c. This unit is not `complete`: it holds ScriptCamera_InitPool and the pool, a static
// local that the matched functions after it cannot share across objects.
#pragma thumb on

#include "fnd.h"
#include "functions.h"
#include "g3d.h"
#include "gfd.h"
#include "gx.h"
#include "mi.h"
#include "registers.h"
#include "script.h"

typedef struct {
    /* 0x0 */ ScriptCamera *cameras;
    /* 0x4 */ s32 count;
} ScriptCameraPool;

typedef struct {
    /* 0x00 */ u8 unk_00[0x2C];
    /* 0x2C */ void *unk_2C; // an expanded heap of NNS_Fnd
} UnkStruct_020b9970;

extern UnkStruct_020b9970 data_020b9970;

void func_02001cb8(s32 view, s32 arg1);

// The pool is a static local of an inline getter. Every function that uses it loads its
// address from two literal pool entries, one for the address and one for direct accesses: mwcc
// does that for a function-local static, not for a file-level one. `inline` keeps the getter
// itself out of the object. The pools of the other script object types (2-6) look the same.
static inline ScriptCameraPool *GetCameraPool(void) {
    static ScriptCameraPool pool;

    return &pool;
}

// Allocates `count` cameras and sets up the 3D engine.
BOOL ScriptCamera_InitPool(s32 count) {
    NNSFndAllocator unused;
    ScriptCameraPool *pool = GetCameraPool();
    u32 planes;

    MIi_CpuClear32(0, pool, sizeof(ScriptCameraPool));
    GetCameraPool()->count = count;
    if (GetCameraPool()->cameras == NULL) {
        u32 size = count * sizeof(ScriptCamera);

        pool->cameras = Heap_Alloc(size, 4, 5);
        MIi_CpuClear32(0, pool->cameras, size);
    }
    func_02001cb8(0, 0);
    func_02001cb8(1, 1);
    REG_DB_DISPCNT = (REG_DB_DISPCNT & 0xFFCFFFEF) | 0x200010;
    NNS_G3dInit();
    NNS_FndInitAllocatorForExpHeap(&unused, data_020b9970.unk_2C, 4);
    NNS_GfdInitFrmTexVramManager(2, 1);
    NNS_GfdInitFrmPlttVramManager(0x8000, 1);
    G3X_Init();
    G3X_InitMtxStack();
    REG_SWAP_BUFFERS = 2;
    GX_SetGraphicsMode(1, 0, 1);
    GXS_SetGraphicsMode(0);
    planes = (REG_DISPCNT & 0x1F00) >> 8;
    planes |= 1;
    REG_DISPCNT = (REG_DISPCNT & ~0x1F00) | (planes << 8);
    REG_BG0CNT = (REG_BG0CNT & ~3) | 2;
    // DISP3DCNT bits 12-13 are acknowledged by writing 1, so every write leaves them at 0.
    // Toon shading, no alpha test, alpha blending, anti-aliasing, no edge marking.
    REG_DISP3DCNT = REG_DISP3DCNT & ~0x3002;
    REG_DISP3DCNT &= ~0x3004;
    REG_DISP3DCNT = (REG_DISP3DCNT & ~0x3000) | 8;
    REG_DISP3DCNT = (REG_DISP3DCNT & ~0x3000) | 0x10;
    REG_DISP3DCNT &= ~0x3020;
    G3X_SetFog(0, 0, 0, 0);
    G3X_SetClearColor(0, 0, 0x7FFF, 0x3F, FALSE);
    G3X_SetDisp1DotDepth(0);
    REG_VIEWPORT = 0xBFFF0000;
    return TRUE;
}

// Frees the cameras and hides BG0.
BOOL ScriptCamera_FreePool(void) {
    ScriptCameraPool *pool = GetCameraPool();
    u32 planes;

    if (GetCameraPool()->cameras != NULL) {
        Heap_Free(pool->cameras);
        pool->cameras = NULL;
    }
    planes = (REG_DISPCNT & 0x1F00) >> 8;
    REG_DISPCNT = (REG_DISPCNT & ~0x1F00) | ((planes & ~1) << 8);
    G3X_SetClearColor(0, 0, 0x7FFF, 0x3F, FALSE);
    return TRUE;
}

// Takes a free camera and points it at the commands at `arg`. NULL if none is free.
ScriptCamera *ScriptCamera_Create(u32 arg) {
    ScriptCameraPool *pool = GetCameraPool();
    ScriptCamera *cam;
    s32 i;

    for (i = 0; i < GetCameraPool()->count; i++) {
        if (pool->cameras[i].base.pc == NULL) {
            break;
        }
    }
    if (i >= GetCameraPool()->count) {
        return NULL;
    }
    cam = &pool->cameras[i];
    MIi_CpuClear32(0, cam, sizeof(ScriptCamera));
    cam->base.pc = (u32 *)arg;
    return cam;
}
