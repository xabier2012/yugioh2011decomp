// 3D objects of the scripts (SCRIPT_OBJECT_OBJ3D, see script.c): a pool of
// ScriptObj3d, each a polygon list or a model, run by its own commands and drawn by the
// 3D engine.
// The whole original file, 0x02026a0c-0x02028f0c. This unit is not `complete`:
// ScriptObj3d_DrawPolygon and ScriptObj3d_SetPolygonIdRanges do not match yet. The pool is a static
// local used from the start to the end of the file, so the file cannot be split into complete
// units around them, as the cameras are.
#pragma thumb on

#include "fnd.h"
#include "functions.h"
#include "fx.h"
#include "gx.h"
#include "mi.h"
#include "os.h"
#include "overlay.h"
#include "registers.h"
#include "script.h"
#include "std.h"
#include "string.h"
#include "variables.h"

typedef struct {
    /* 0x0 */ s16 start;
    /* 0x2 */ s16 count;
} PolygonIdRange;

// The texture of the models, set by SCRIPT_OBJ3D_CMD_SET_TEXTURE_DESC from a polygon description.
typedef struct {
    /* 0x00 */ u8 format;
    /* 0x01 */ u8 unk_01[3];
    /* 0x04 */ s16 width;
    /* 0x06 */ s16 height;
    /* 0x08 */ u8 unk_08[0x14];
    /* 0x1C */ BOOL color0Opaque;
} ScriptModelTexture; // size 0x20

typedef struct {
    /* 0x00 */ ScriptObj3d *objs;
    /* 0x04 */ s32 count;
    /* 0x08 */ ScriptModelTexture tex;
    /* 0x28 */ PolygonIdRange polygonIds[3]; // consecutive ranges of polygon ids
    /* 0x34 */ s16 nextPolygonId;                      // in range 1, see ScriptObj3d_DrawPolygon
} ScriptObj3dPool; // size 0x38

typedef struct {
    /* 0x0 */ s32 by;
    /* 0x4 */ void *key;
    /* 0x8 */ s32 what;
} ScriptLoadCancel;

extern const char *data_020ab3e0[4]; // "/effect/m4766eff.narc.LZ" and three more
extern const char *data_020ab3f0[8]; // "/effect/Stage_01_01.narc.LZ" ... "Stage_08_01"
extern s32 data_020ab410[]; // texture sizes: 8 << n
extern const char data_020ab580[]; // "/effect/d_cursor"
extern const char data_020ab594[]; // "/effect/s_cursor"
extern const char data_020ab5a8[]; // "/monmodel/"
extern const char data_020ab5b4[]; // "%s%s.narc.LZ"
extern const char data_020ab5c4[]; // "/effect/e"
extern const char data_020ab5d0[]; // "/effect/duel_lose"
extern const char data_020ab5e4[]; // "/effect/duel_win"
extern const char data_020ab5f8[]; // "/effect/duel_draw"
extern const char data_020ab60c[]; // "/effect/e0001_card.narc.LZ"
extern const char data_020ab628[]; // "ARC"
extern const char data_020ab62c[]; // "ARC:/%s_mdl.bin"
extern const char data_020ab63c[]; // "ARC:/%s_texptn.bin"
extern const char data_020ab650[]; // "ARC:/%s_mdlanm.bin"
extern const char data_020ab664[]; // "ARC:/%s_matanm.bin"
extern const char data_020ab678[]; // "ARC:/%s_texanm.bin"
extern const char data_020ab68c[]; // "ARC:/%s_visanm.bin"
extern s16 data_020b69e8;
extern s16 data_020b69ec;
extern u32 data_020b69f0;
extern u32 data_020b69f4;
extern char data_0211e550[]; // name of the last texture loaded by name

void *func_01ffa4c0(const char *path);
void *func_01ffa4e4(const char *path);
BOOL func_01ffa508(const char *path);
void func_01ffa630(void *arg0);
void func_01ffa6f0(void *arg0);
void *func_01ffaaa8(void *data);
void *func_01ffacdc(void *data);
void **func_01ffad58(void *data);
void **func_01ffaf54(void *data);
void **func_01ffb164(void *data);
void **func_01ffb2cc(void *data);
void *func_01ffb418(void *arg0);
void *func_01ffb454(void *arg0);
void *func_01ffb490(void *arg0);
void *func_01ffb4c8(void *arg0);
void func_01ffb764(Model *model, s32 arg1, u32 arg2, ScriptModelTexture *tex);
void func_01ffb7e8(Model *model, s32 arg1, u32 arg2, u32 arg3);
void func_01ffb9b0(Model *model, s32 arg1, u32 arg2);
void func_01ffb9f4(Model *model, s32 arg1, u32 arg2, u32 arg3);
void func_01ffbb9c(Model *model, s32 arg1, s32 frame);
void func_01ffbcc4(Model *model);
void func_01ffbdcc(Model *model, s32 arg1, s32 arg2);
void func_01ffbe14(Model *model, s32 arg1, s32 arg2);
void func_01ffbe5c(Model *model, s32 arg1, s32 arg2);
void func_01ffbea4(Model *model, s32 arg1, s32 arg2);
void func_01ffbeec(Model *model, s32 arg1, s32 arg2);
void func_01ffbf70(Model *model, s32 arg1, u32 arg2);
Model *func_01ffeab0(void *mdl);
Model *func_01ffeaf4(void *mdl, void **texPtn, s32 arg2);
Model *func_01ffeb70(void *mdl, Model *other);
Model *func_01ffebf8(void *mdl, Model *other, void **texPtn,
                                        s32 arg3);
void func_01ffec34(Model *model);
void func_01ffecc4(Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01ffed94(Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01ffeee8(Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01fff0c0(Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01fff26c(Model *model, s32 arg1, s32 frame, s32 arg3);
s32 func_01fff42c(void);
void func_01fff454(s32 *mode, u16 *color);
void func_01fff48c(s32 *mode, u16 *color);
void func_01fff4c4(s32 *mode, u16 *color);
void func_01fff4fc(s32 *mode, u16 *color);
BOOL ScriptLoad_Cancel(ScriptLoadCancel *cancel);
void ScriptState_GetCameraRotation(MtxFx43 *dest);
BOOL ScriptObj3d_StopPolygon(ScriptObj3d *obj);
void ScriptObj3d_DrawPolygon(ScriptObj3d *obj);
void ScriptObj3d_SetTexImageParam(s32 format, s32 texGen, s32 sizeS, s32 sizeT, s32 repeat, s32 flip, s32 color0,
                   u32 addr);
void ScriptObj3d_SetVertex(s16 x, s16 y, s16 z);
BOOL ScriptObj3d_LoadTexture(ScriptObj3d *obj);
BOOL ScriptObj3d_LoadNamedTexture(ScriptObj3d *obj);
void ScriptObj3d_OnTextureLoaded(ScriptObj3d *obj);
void ScriptObj3d_OnNamedTextureLoaded(ScriptObj3d *obj);
BOOL ScriptObj3d_IsCursorEffect(const char *name);
BOOL ScriptObj3d_SetModel(ScriptObj3d *obj, ScriptModelDesc *desc, s32 sharedIndex, s32 otherIndex);
BOOL ScriptObj3d_FreeModel(ScriptObj3d *obj);
BOOL ScriptObj3d_UpdateModel(ScriptObj3d *obj);
BOOL ScriptObj3d_SetAnimFrame(ScriptObj3d *obj, u32 mode, u32 flags, s32 frame);
BOOL ScriptObj3d_LoadAnims(ScriptObj3d *obj, s32 index, s32 flags, ScriptModelDesc *desc);
BOOL ScriptObj3d_FreeAnims(ScriptObj3d *obj, s32 index, s32 flags);
BOOL ScriptObj3d_SetLight(ScriptObj3d *obj, s32 light, BOOL on);
BOOL func_02028e34(ScriptObj3d *obj, s32 bit, BOOL on);
BOOL func_02028e78(ScriptObj3d *obj, s32 bit, BOOL on);
// Declared without a parameter list, as the original must have had it (or not at all, the
// function being defined at the end of the file): ScriptObj3d_InitPool passes it a second
// argument that it does not take, which a prototype would reject.
BOOL ScriptObj3d_SetPolygonIdRanges();

// The pool: a static local reached through an inline getter, as for the cameras
// (script_camera_pool.c).
static inline ScriptObj3dPool *GetObj3dPool(void) {
    static ScriptObj3dPool pool;

    return &pool;
}

// Allocates `count` 3D objects. All 64 polygon ids go to range 0.
BOOL ScriptObj3d_InitPool(s32 count) {
    ScriptObj3dPool *pool = GetObj3dPool();
    s32 counts[3] = {0x40, 0, 0};
    ScriptModelTexture *tex = &GetObj3dPool()->tex;

    MIi_CpuClear32(0, pool, sizeof(ScriptObj3dPool));
    GetObj3dPool()->count = count;
    if (GetObj3dPool()->objs == NULL) {
        u32 size = count * sizeof(ScriptObj3d);

        pool->objs = Heap_Alloc(size, 4, 5);
        MIi_CpuClear32(0, pool->objs, size);
    }
    tex->format = 5;
    tex->width = 0x80;
    tex->height = 0x80;
    tex->color0Opaque = FALSE;
    // The 0 is a second argument the function does not have: the original loads it into r1
    // before the stores and reuses it for the one above.
    ScriptObj3d_SetPolygonIdRanges(counts, 0);
    return TRUE;
}

BOOL ScriptObj3d_FreePool(void) {
    ScriptObj3dPool *pool = GetObj3dPool();
    s32 i;

    for (i = 0; i < pool->count; i++) {
        if (pool->objs[i].base.pc != NULL) {
            ScriptObj3d_Delete(&pool->objs[i]);
        }
    }
    if (pool->objs != NULL) {
        Heap_Free(pool->objs);
        pool->objs = NULL;
    }
    return TRUE;
}

// Called once per frame before the objects are drawn.
BOOL ScriptObj3d_BeginDraw(void) {
    GetObj3dPool()->nextPolygonId = 0;
    return TRUE;
}

// Takes a free 3D object and points it at the commands at `arg`.
ScriptObj3d *ScriptObj3d_Create(u32 arg) {
    ScriptObj3dPool *pool = GetObj3dPool();
    ScriptObj3d *obj;
    s32 i;

    for (i = 0; i < GetObj3dPool()->count; i++) {
        if (pool->objs[i].base.pc == NULL) {
            break;
        }
    }
    if (i >= GetObj3dPool()->count) {
        return NULL;
    }
    obj = &pool->objs[i];
    MIi_CpuClear32(0, obj, sizeof(ScriptObj3d));
    obj->base.pc = (u32 *)arg;
    return obj;
}

BOOL ScriptObj3d_Delete(ScriptObj3d *obj) {
    if (obj->base.pc == NULL) {
        return FALSE;
    }
    if (obj->isPolygon) {
        ScriptObj3d_StopPolygon(obj);
    } else {
        ScriptObj3d_FreeModel(obj);
    }
    obj->base.pc = NULL;
    return TRUE;
}

// Command operands (see ScriptObject_GetOperand): most have their kind in bits 16-23 of the command word;
// the commands with two operands have one kind in bits 20-23 and the other in bits 16-19.
#define ARG(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xFF, (value))
#define ARG_HI(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 20) & 0xF, (value))
#define ARG_LO(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xF, (value))

// Runs the object's commands for this frame: the common ones (ScriptObject_Run) and
// SCRIPT_OBJ3D_CMD_* (the commands still written as numbers set state that is not understood yet).
BOOL ScriptObj3d_Run(ScriptObj3d *obj) {
    ScriptObj3dPool *pool = GetObj3dPool();
    BOOL yield = FALSE;
    u32 *start = obj->base.pc;

    while (!yield && !ScriptObject_Run(&obj->base)) {
        switch (SCRIPT_OPCODE(obj->base.pc[0])) {
        case SCRIPT_OBJ3D_CMD_SET_POLYGON: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            ScriptObj3d_SetPolygon(obj, &((ScriptPolygonDesc *)obj->base.pc[1])[index]);
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_POLYGON_OFFSET: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 texOffset = obj->base.pc[2];
            s32 palOffset = obj->base.pc[3];
            ScriptPolygonDesc desc = ((ScriptPolygonDesc *)obj->base.pc[1])[index];

            if (texOffset != 0x80000000) {
                desc.texAddr += texOffset;
            }
            if (palOffset != 0x80000000) {
                desc.palAddr += palOffset;
            }
            ScriptObj3d_SetPolygon(obj, &desc);
            obj->base.pc += 4;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_POLYGON_VARS: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 texAddr = ScriptObject_GetVar(&obj->base, obj->base.pc[2] - 0x20) << 16;
            s32 palAddr;

            texAddr |= ScriptObject_GetVar(&obj->base, obj->base.pc[2] - 0x1F);
            palAddr = ScriptObject_GetVar(&obj->base, obj->base.pc[3] - 0x20);
            ScriptPolygonDesc desc = ((ScriptPolygonDesc *)obj->base.pc[1])[index];

            if (texAddr != 0x80000000) {
                desc.texAddr = texAddr;
            }
            if (palAddr != 0x80000000) {
                desc.palAddr = palAddr;
            }
            ScriptObj3d_SetPolygon(obj, &desc);
            obj->base.pc += 4;
            break;
        }
        case 0x74:
            obj->base.pc += 3;
            break;
        case SCRIPT_OBJ3D_CMD_SET_HEAP:
            Heap_SetCurrent(ARG(obj, obj->base.pc[0] & 0xFFFF));
            obj->base.pc++;
            break;
        case SCRIPT_OBJ3D_CMD_SET_TEX_FORMAT:
            obj->u.poly.desc.texFormat = obj->base.pc[0];
            obj->base.pc++;
            break;
        case SCRIPT_OBJ3D_CMD_SET_MODEL: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            ScriptObj3d_SetModel(obj, &((ScriptModelDesc *)obj->base.pc[1])[index], -1, -1);
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_MODEL_SHARED: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            ScriptObj3d_SetModel(obj, &((ScriptModelDesc *)obj->base.pc[1])[index],
                          (s16)obj->base.pc[2], (s16)(obj->base.pc[2] >> 16));
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_OBJ3D_CMD_FREE:
            if (obj->isPolygon) {
                if (obj->texLoading) {
                    ScriptLoadCancel cancel;

                    cancel.by = 0;
                    cancel.key = obj;
                    cancel.what = 3;
                    ScriptLoad_Cancel(&cancel);
                }
                ScriptObj3d_StopPolygon(obj);
                obj->base.pc++;
                break;
            }
            if (obj->u.model.res.renderObj != NULL && obj->u.model.res.renderObj->busy) {
                yield = TRUE;
                break;
            }
            ScriptObj3d_FreeModel(obj);
            obj->base.pc++;
            break;
        case 0x45:
            obj->unk_158_1 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_OBJ3D_CMD_SET_POS: {
            VecFx32 *vec = &obj->pos;

            vec->x = (s16)ARG(obj, obj->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF) << 4;
            vec->z = (s16)ARG(obj, obj->base.pc[2] & 0xFFFF) << 4;
            obj->tracks[0].value = *vec;
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_OBJ3D_CMD_MOVE_POS:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[0], &obj->pos)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_OBJ3D_CMD_MOVE_ROT:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[1], &obj->rot)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_OBJ3D_CMD_MOVE_SCALE:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[2], &obj->scale)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_OBJ3D_CMD_MOVE_ALPHA:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[3], &obj->alpha)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_OBJ3D_CMD_SHAKE:
            obj->tracks[4].interp = 1;
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[4], &obj->offset)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_OBJ3D_CMD_MOVE_FRAME:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[5], &obj->frame)) {
                yield = TRUE;
            }
            break;
        case 0x4D: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            if (!obj->isPolygon) {
                if (index >= 0) {
                    func_01ffbb9c(obj->u.model.res.renderObj, index, (s16)ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
                } else {
                    func_01ffbcc4(obj->u.model.res.renderObj);
                }
            }
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_TEXTURE: {
            BOOL fromVar = FALSE;

            switch ((obj->base.pc[0] >> 16) & 0xF) {
            case 0:
                obj->u.poly.desc.texName = (char *)obj->base.pc[1];
                obj->base.pc += 2;
                break;
            case 1: {
                s32 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

                obj->u.poly.desc.texName = ((char **)obj->base.pc[1])[index];
                obj->base.pc += 2;
                break;
            }
            case 2: {
                s32 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

                obj->u.poly.desc.texName = (char *)func_02025278(index);
                if (index == 0x40) {
                    fromVar = TRUE;
                }
                obj->base.pc++;
                break;
            }
            }
            if (fromVar) {
                ScriptObj3d_LoadNamedTexture(obj);
            } else {
                ScriptObj3d_LoadTexture(obj);
            }
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_VERTICES: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            obj->u.poly.desc.vertices = ((ScriptPolygonDesc *)obj->base.pc[1])[index].vertices;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_TEX_COORDS: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            obj->u.poly.desc.texCoords = ((ScriptPolygonDesc *)obj->base.pc[1])[index].texCoords;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_COLOR: {
            u32 arg = obj->base.pc[1];
            s32 r = ARG(obj, (arg >> 16) & 0xFFFF);
            s32 g = ARG(obj, obj->base.pc[2] & 0xFFFF);
            s32 b = ARG(obj, (obj->base.pc[2] >> 16) & 0xFFFF);

            switch (arg & 0xFFFF) {
            case 0:
                obj->u.poly.diffuse = r | (g << 5) | (b << 10);
                break;
            case 1:
                obj->u.poly.ambient = r | (g << 5) | (b << 10);
                break;
            case 2:
                obj->u.poly.specular = r | (g << 5) | (b << 10);
                break;
            case 3:
                obj->u.poly.emission = r | (g << 5) | (b << 10);
                break;
            }
            obj->base.pc += 3;
            break;
        }
        case 0x52:
            obj->unk_158_3 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x53:
            obj->unk_158_4 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x54:
            obj->unk_158_5 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x55:
            obj->unk_158_6 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x56:
            obj->unk_158_7 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x57:
            obj->unk_158_8 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x58:
            obj->unk_158_9 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->unk_156 = obj->base.pc[1];
            obj->base.pc += 2;
            break;
        case SCRIPT_OBJ3D_CMD_SET_USE_LIGHT_MASK:
            obj->useLightMask = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_OBJ3D_CMD_SET_LIGHT: {
            s16 light = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            ScriptObj3d_SetLight(obj, light, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x5B:
            obj->unk_158_11 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x5C: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_01ffbdcc(obj->u.model.res.renderObj, index, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x5D: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_01ffbe14(obj->u.model.res.renderObj, index, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x5E: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_01ffbe5c(obj->u.model.res.renderObj, index, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x5F: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_01ffbea4(obj->u.model.res.renderObj, index, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x60: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_01ffbeec(obj->u.model.res.renderObj, index, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x61: {
            s32 value = ARG(obj, obj->base.pc[0] & 0xFFFF);

            if (!obj->isPolygon) {
                func_01ffbf70(obj->u.model.res.renderObj, value, obj->base.pc[1]);
            }
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_ANIM_FRAME: {
            s32 frame = ARG_LO(obj, obj->base.pc[1] & 0xFFFF);

            ScriptObj3d_SetAnimFrame(obj, obj->base.pc[0] & 0xFFFF, (obj->base.pc[1] >> 16) & 0xFFFF, frame);
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_LOAD_ANIMS: {
            s32 index = ARG(obj, obj->base.pc[1] & 0xFFFF);

            ScriptObj3d_LoadAnims(obj, (s8)(obj->base.pc[1] >> 24), (u8)(obj->base.pc[1] >> 16),
                          &((ScriptModelDesc *)obj->base.pc[2])[index]);
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_OBJ3D_CMD_FREE_ANIMS:
            ScriptObj3d_FreeAnims(obj, (s8)(obj->base.pc[0] >> 8), (u8)obj->base.pc[0]);
            obj->base.pc++;
            break;
        case SCRIPT_OBJ3D_CMD_SET_TEXTURE_DESC: {
            ScriptModelTexture *tex = &pool->tex;
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptPolygonDesc *desc = &((ScriptPolygonDesc *)obj->base.pc[1])[index];

            if (obj->isPolygon) {
                obj->u.poly.desc = *desc;
            } else {
                tex->format = desc->texFormat;
                tex->width = data_020ab410[desc->texSizeS];
                tex->height = data_020ab410[desc->texSizeT];
                tex->color0Opaque = (desc->texFlags & 1) ? FALSE : TRUE;
            }
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_TEX_ADDR: {
            s32 value = ARG(obj, obj->base.pc[0] & 0xFFFF);

            if (obj->isPolygon) {
                obj->u.poly.desc.texAddr = obj->base.pc[1];
            } else {
                func_01ffb764(obj->u.model.res.renderObj, value, obj->base.pc[1], &pool->tex);
            }
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_PAL_ADDR: {
            s32 value = ARG(obj, obj->base.pc[0] & 0xFFFF);

            if (obj->isPolygon) {
                obj->u.poly.desc.palAddr = obj->base.pc[1];
            } else {
                func_01ffb9b0(obj->u.model.res.renderObj, value, obj->base.pc[1]);
            }
            obj->base.pc += 2;
            break;
        }
        case 0x68: {
            s16 bit = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_02028e34(obj, bit, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x69: {
            s16 bit = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_02028e78(obj, bit, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
            obj->base.pc += 2;
            break;
        }
        case 0x6A: {
            s32 value = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            if (!obj->isPolygon) {
                func_01ffb7e8(obj->u.model.res.renderObj, value, obj->base.pc[2], obj->base.pc[1] & 0xFFFF);
            }
            obj->base.pc += 3;
            break;
        }
        case 0x6B: {
            s32 value = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            if (!obj->isPolygon) {
                func_01ffb9f4(obj->u.model.res.renderObj, value, obj->base.pc[2], obj->base.pc[1] & 0xFFFF);
            }
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_POLYGON_ID_RANGES: {
            s32 counts[3];

            counts[0] = ARG(obj, obj->base.pc[1] & 0xFFFF);
            counts[1] = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);
            counts[2] = ARG(obj, obj->base.pc[2] & 0xFFFF);
            ScriptObj3d_SetPolygonIdRanges(counts);
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_OBJ3D_CMD_SET_POLYGON_ID:
            obj->polygonIdMode = ARG(obj, obj->base.pc[1] & 0xFFFF);
            obj->polygonId = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);
            obj->base.pc += 2;
            break;
        case SCRIPT_OBJ3D_CMD_WAIT_LOADED:
            if (ScriptObj3d_IsLoading(obj)) {
                yield = TRUE;
                break;
            }
            obj->base.pc++;
            break;
        case 0x72:
            obj->u.model.res.renderObj->unk_284 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        }
        if (obj->base.pc != start) {
            obj->base.idleFrames = 0;
        }
    }
    if (obj->active) {
        if (obj->tracks[0].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[0], &obj->pos);
        }
        if (obj->tracks[1].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[1], &obj->rot);
        }
        if (obj->tracks[2].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[2], &obj->scale);
        }
        if (obj->tracks[3].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[3], &obj->alpha);
        }
        if (obj->tracks[4].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[4], &obj->offset);
        }
        if (obj->tracks[5].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[5], &obj->frame);
        }
    }
    obj->base.idleFrames++;
    return TRUE;
}

// Draws the object. Positions, offsets and scales are kept in 1.27.4 by the commands unless
// unk_158_4 is set; the 3D engine wants 1.19.12.
BOOL ScriptObj3d_Draw(ScriptObj3d *obj) {
    if (obj->active) {
        REG_MTX_MODE = 2;
        if (!obj->unk_158_4) {
            obj->pos.x <<= 4;
            obj->pos.y <<= 4;
            obj->pos.z <<= 4;
            obj->offset.x <<= 4;
            obj->offset.y <<= 4;
            obj->offset.z <<= 4;
            obj->scale.x <<= 4;
            obj->scale.y <<= 4;
            obj->scale.z <<= 4;
        }
        if (obj->isPolygon) {
            if (obj->unk_158_1 && (obj->alpha.x >> 4) != 0) {
                BOOL draw = TRUE;

                if (obj->unk_158_9) {
                    s16 other = obj->unk_156;

                    if (other < 0) {
                        if (ScriptObj3d_IsLoading(obj)) {
                            draw = FALSE;
                        }
                    } else if (ScriptObj3d_IsLoading(Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, other))) {
                        draw = FALSE;
                    }
                }
                if (draw) {
                    ScriptObj3d_DrawPolygon(obj);
                }
            }
        } else {
            ScriptObj3d_UpdateModel(obj);
        }
        if (!obj->unk_158_4) {
            obj->pos.x >>= 4;
            obj->pos.y >>= 4;
            obj->pos.z >>= 4;
            obj->offset.x >>= 4;
            obj->offset.y >>= 4;
            obj->offset.z >>= 4;
            obj->scale.x >>= 4;
            obj->scale.y >>= 4;
            obj->scale.z >>= 4;
        }
    }
    return TRUE;
}

// Whether the object's texture or model is still being loaded.
BOOL ScriptObj3d_IsLoading(ScriptObj3d *obj) {
    if (obj->isPolygon) {
        return obj->texLoading;
    }
    if (obj->u.model.res.renderObj != NULL) {
        return obj->u.model.res.renderObj->busy;
    }
    return FALSE;
}

// Makes the object a polygon list built from `desc`, and starts loading its texture.
BOOL ScriptObj3d_SetPolygon(ScriptObj3d *obj, ScriptPolygonDesc *desc) {
    ScriptObject base = obj->base;
    s32 i;

    MIi_CpuClear32(0, obj, sizeof(ScriptObj3d));
    obj->base = base;
    obj->u.poly.desc = *desc;
    obj->pos = desc->pos;
    obj->rot.x = 0;
    obj->rot.y = 0;
    obj->rot.z = 0;
    obj->scale.x = 0x1000;
    obj->scale.y = 0x1000;
    obj->scale.z = 0x1000;
    obj->alpha.x = 0x1F0;
    obj->alpha.y = 0;
    obj->alpha.z = 0;
    obj->polygonIdMode = 2;
    obj->polygonId = 0;
    obj->isPolygon = TRUE;
    obj->unk_158_1 = TRUE;
    obj->active = TRUE;
    obj->unk_158_5 = FALSE;
    obj->useLightMask = TRUE;
    obj->lightMask = 0xF;
    for (i = 0; i < 6; i++) {
        obj->tracks[i].slot = -1;
        obj->tracks[i].active = FALSE;
    }
    obj->u.poly.diffuse = 0;
    obj->u.poly.ambient = 0;
    obj->u.poly.specular = 0;
    obj->u.poly.emission = 0x7FFF;
    ScriptObj3d_LoadTexture(obj);
    return TRUE;
}

BOOL ScriptObj3d_StopPolygon(ScriptObj3d *obj) {
    s32 i;

    for (i = 0; i < 6; i++) {
        if (obj->tracks[i].slot >= 0) {
            ScriptSlot_Free(obj->tracks[i].slot);
            obj->tracks[i].slot = -1;
            obj->tracks[i].active = FALSE;
        }
    }
    obj->active = FALSE;
    return TRUE;
}

// The product of two BGR555 colors. A macro: mwcc does not inline functions that divide.
#define MUL_COLOR(a, b)                                                                            \
    (((a) & 0x1F) * ((b) & 0x1F) / 31 | ((((a) >> 5) & 0x1F) * (((b) >> 5) & 0x1F) / 31) << 5 |   \
     ((((a) >> 10) & 0x1F) * (((b) >> 10) & 0x1F) / 31) << 10)

static inline void MtxTranslate(s32 x, s32 y, s32 z) {
    REG_MTX_TRANS = x;
    REG_MTX_TRANS = y;
    REG_MTX_TRANS = z;
}

static inline void MtxScale(s32 x, s32 y, s32 z) {
    REG_MTX_SCALE = x;
    REG_MTX_SCALE = y;
    REG_MTX_SCALE = z;
}

#define SIN(angle) data_0209d568[((angle) >> 4) * 2]
#define COS(angle) data_0209d568[((angle) >> 4) * 2 + 1]

// Draws a polygon object.
void ScriptObj3d_DrawPolygon(ScriptObj3d *obj) {
    ScriptPolygonDesc *desc = &obj->u.poly.desc;
    s32 polygonId = 0;
    VecFx16 *vertices = desc->vertices;
    s16 (*texCoords)[2] = desc->texCoords;
    BOOL override;
    s32 lightMode;
    u16 diffuse;
    u16 ambient;
    u16 specular;
    u16 emission;
    s32 lightMask;
    s32 farPlane;
    s32 i;
    s32 j;

    REG_MTX_PUSH = 0;
    MtxTranslate(obj->pos.x + obj->offset.x, obj->pos.y + obj->offset.y, obj->pos.z + obj->offset.z);
    if (obj->rot.x != 0 || obj->rot.y != 0 || obj->rot.z != 0) {
        MtxFx33 rot;
        u16 angle;

        angle = obj->rot.z << 4;
        if (angle != 0) {
            MTX_RotZ33_(&rot, SIN(angle), COS(angle));
            G3_MultMtx33(&rot);
        }
        angle = obj->rot.y << 4;
        if (angle != 0) {
            MTX_RotY33_(&rot, SIN(angle), COS(angle));
            G3_MultMtx33(&rot);
        }
        angle = obj->rot.x << 4;
        if (angle != 0) {
            MTX_RotX33_(&rot, SIN(angle), COS(angle));
            G3_MultMtx33(&rot);
        }
    }
    if (obj->scale.x != 0x1000 || obj->scale.y != 0x1000 || obj->scale.z != 0x1000) {
        MtxScale(obj->scale.x, obj->scale.y, obj->scale.z);
    }
    if (obj->unk_158_3) {
        MtxFx43 camera;

        ScriptState_GetCameraRotation(&camera);
        G3_MultMtx43(&camera);
    }
    diffuse = obj->u.poly.diffuse;
    override = FALSE;
    ambient = obj->u.poly.ambient;
    specular = obj->u.poly.specular;
    emission = obj->u.poly.emission;
    lightMode = func_01fff42c();
    if (lightMode == 1) {
        override = TRUE;
    } else if (lightMode == 2) {
        override = obj->unk_158_7;
    } else if (lightMode == 3) {
        if (!obj->unk_158_7) {
            override = TRUE;
        }
    }
    if (override) {
        s32 mode;
        u16 color;

        func_01fff454(&mode, &color);
        if (mode == 1) {
            diffuse = MUL_COLOR(diffuse, color);
        } else {
            diffuse = color;
        }
        func_01fff48c(&mode, &color);
        if (mode == 1) {
            ambient = MUL_COLOR(ambient, color);
        } else {
            ambient = color;
        }
        func_01fff4c4(&mode, &color);
        if (mode == 1) {
            specular = MUL_COLOR(specular, color);
        } else {
            specular = color;
        }
        func_01fff4fc(&mode, &color);
        if (mode == 1) {
            emission = MUL_COLOR(emission, color);
        } else {
            emission = color;
        }
    }
    REG_DIF_AMB = diffuse | (ambient << 16);
    REG_SPE_EMI = specular | (emission << 16);
    if (desc->texName != NULL && desc->texCoords != NULL) {
        s32 palAddr;

        ScriptObj3d_SetTexImageParam(desc->texFormat, 1, desc->texSizeS, desc->texSizeT, 0, 0,
                      (desc->texFlags & 1) != 0, desc->texAddr);
        palAddr = desc->palAddr;
        if (palAddr < 0) {
            palAddr = 0;
        }
        REG_PLTT_BASE = (u32)palAddr >> (4 - (desc->texFormat == 2));
    } else {
        ScriptObj3d_SetTexImageParam(0, 0, 0, 0, 0, 0, 0, 0);
    }
    switch (obj->polygonIdMode) {
    case 0:
        break;
    case 1:
        polygonId = GetObj3dPool()->polygonIds[1].start + GetObj3dPool()->nextPolygonId;
        GetObj3dPool()->nextPolygonId++;
        if (GetObj3dPool()->nextPolygonId >= GetObj3dPool()->polygonIds[1].count) {
            GetObj3dPool()->nextPolygonId = 0;
        }
        break;
    case 2:
        polygonId = GetObj3dPool()->polygonIds[2].start + obj->polygonId;
        break;
    }
    if (obj->useLightMask) {
        lightMask = obj->lightMask;
    } else {
        lightMask = 0xF;
    }
    if (obj->unk_158_8 || obj->unk_158_4) {
        farPlane = 0x800;
    } else {
        farPlane = 0;
    }
    REG_POLYGON_ATTR = lightMask | 0x80 | farPlane | (polygonId << 24) | ((obj->alpha.x >> 4) << 16);
    REG_BEGIN_VTXS = desc->primType;
    REG_NORMAL = 0x10000;
    switch (desc->primType) {
    case 0:
        for (i = 0; i < desc->primCount; i++) {
            for (j = 0; j < 3; j++) {
                VecFx16 *v = &vertices[i * 3 + j];

                ScriptObj3d_SetVertex(v->x, v->y, v->z);
            }
        }
        break;
    case 1:
        for (i = 0; i < desc->primCount; i++) {
            for (j = 0; j < 4; j++) {
                s32 k = i * 4 + j;

                if (desc->texName != NULL && desc->texCoords != NULL) {
                    REG_TEXCOORD = ((u16)(((texCoords[k][1] * data_020ab410[desc->texSizeT]) << 8) >> 16) << 16) |
                                   (u16)(((texCoords[k][0] * data_020ab410[desc->texSizeS]) << 8) >> 16);
                }
                ScriptObj3d_SetVertex(vertices[k].x, vertices[k].y, vertices[k].z);
            }
        }
        break;
    }
    REG_END_VTXS = 0;
    REG_MTX_POP = 1;
}

// The two 3D register writers below are optimized for speed: leaf functions that save
// registers without lr and return with `bx lr` (see docs/toolchain.md).
#pragma optimize_for_size off

void ScriptObj3d_SetTexImageParam(s32 format, s32 texGen, s32 sizeS, s32 sizeT, s32 repeat, s32 flip, s32 color0,
                   u32 addr) {
    REG_TEXIMAGE_PARAM = (addr >> 3) | (format << 26) | (texGen << 30) | (sizeS << 20) | (sizeT << 23) |
                         (repeat << 16) | (flip << 18) | (color0 << 29);
}

void ScriptObj3d_SetVertex(s16 x, s16 y, s16 z) {
    REG_VTX_16 = (u16)x | ((u16)y << 16);
    REG_VTX_16 = (u16)z;
}

#pragma optimize_for_size reset

// Starts loading the polygon object's texture (desc->texName) to desc->texAddr and its palette
// to desc->palAddr; an address below 0 or flagged in desc->unk_28 (bit 0: texture, bit 1:
// palette) is skipped. The object waits in texLoading until ScriptObj3d_OnTextureLoaded runs.
BOOL ScriptObj3d_LoadTexture(ScriptObj3d *obj) {
    ScriptPolygonDesc *desc = &obj->u.poly.desc;

    if (desc->texName != NULL) {
        ScriptLoadRequest request;
        BOOL skip;

        MIi_CpuClear32(0, &request, sizeof(request));
        request.type = 0;
        strcpy(request.path, desc->texName);
        skip = TRUE;
        if (desc->texAddr >= 0 && !(desc->unk_28 & 1)) {
            skip = FALSE;
        }
        request.textureOffset = skip ? -1 : desc->texAddr;
        skip = TRUE;
        if (desc->palAddr >= 0 && !(desc->unk_28 & 2)) {
            skip = FALSE;
        }
        request.paletteOffset = skip ? -1 : desc->palAddr;
        request.callback = (void (*)(void *))ScriptObj3d_OnTextureLoaded;
        request.callbackArg = obj;
        if (request.textureOffset >= 0 || request.paletteOffset >= 0) {
            ScriptLoad_Queue(&request);
            obj->texLoading = TRUE;
        }
    }
    return TRUE;
}

// The same for a texture name built at run time (script variable 0x40, see SCRIPT_OBJ3D_CMD_SET_TEXTURE): the
// name is freed when the load ends (ScriptObj3d_OnNamedTextureLoaded).
BOOL ScriptObj3d_LoadNamedTexture(ScriptObj3d *obj) {
    ScriptPolygonDesc *desc = &obj->u.poly.desc;

    if (desc->texName != NULL) {
        ScriptLoadRequest request;
        BOOL skip;

        MIi_CpuClear32(0, &request, sizeof(request));
        request.type = 0;
        strcpy(request.path, desc->texName);
        skip = TRUE;
        if (desc->texAddr >= 0 && !(desc->unk_28 & 1)) {
            skip = FALSE;
        }
        request.textureOffset = skip ? -1 : desc->texAddr;
        skip = TRUE;
        if (desc->palAddr >= 0 && !(desc->unk_28 & 2)) {
            skip = FALSE;
        }
        request.paletteOffset = skip ? -1 : desc->palAddr;
        request.callback = (void (*)(void *))ScriptObj3d_OnNamedTextureLoaded;
        request.callbackArg = obj;
        if (request.textureOffset >= 0 || request.paletteOffset >= 0) {
            ScriptLoad_Queue(&request);
            obj->texLoading = TRUE;
        }
    }
    return TRUE;
}

void ScriptObj3d_OnTextureLoaded(ScriptObj3d *obj) {
    obj->texLoading = FALSE;
}

void ScriptObj3d_OnNamedTextureLoaded(ScriptObj3d *obj) {
    obj->texLoading = FALSE;
    STD_CopyString(data_0211e550, obj->u.poly.desc.texName);
}

// Whether `name` is one of the cursor effects.
BOOL ScriptObj3d_IsCursorEffect(const char *name) {
    BOOL found = FALSE;

    if (Str_Find(name, data_020ab580) >= 0) {
        found = TRUE;
    }
    if (Str_Find(name, data_020ab594) >= 0) {
        found = TRUE;
    }
    return found;
}

// Makes the object a model built from `desc`. With sharedIndex >= 0 it uses the model file of
// that ScriptObj3d; otherwise it loads "<dir><name>.narc.LZ" (from heap 1 for monster models
// and some effects). The file is mounted as "ARC:" to read the model and the animations that
// desc->flags asks for. With otherIndex >= 0 the render object is built together with that
// ScriptObj3d's (what the model library does with the two is not known yet).
BOOL ScriptObj3d_SetModel(ScriptObj3d *obj, ScriptModelDesc *desc, s32 sharedIndex, s32 otherIndex) {
    ScriptObject base;
    ScriptModelRes *res;
    char path[64];
    NNSFndArchive arc;
    void *mdl;
    s32 i;
    // One variable per value, in this order: the first one declared gets the highest stack slot.
    u32 unk_144;
    u32 unk_148;
    BOOL switched1;
    s32 heap1;
    u32 j1;
    u32 j2;
    BOOL stage;
    BOOL switched2;
    s32 heap2;
    BOOL monster;
    BOOL effect;
    Heap_GetCurrent();
    base = obj->base;
    unk_144 = obj->unk_144;
    unk_148 = obj->unk_148;
    MIi_CpuClear32(0, obj, sizeof(ScriptObj3d));
    obj->base = base;
    obj->unk_144 = unk_144;
    obj->unk_148 = unk_148;
    obj->u.model.desc = *desc;
    obj->pos = desc->pos;
    obj->rot.x = 0;
    obj->rot.y = 0;
    obj->rot.z = 0;
    obj->scale.x = 0x1000;
    obj->scale.y = 0x1000;
    obj->scale.z = 0x1000;
    obj->alpha.x = 0x1F0;
    obj->alpha.y = 0;
    obj->alpha.z = 0;
    obj->polygonIdMode = 0;
    obj->isPolygon = FALSE;
    obj->unk_158_1 = TRUE;
    obj->active = TRUE;
    obj->unk_158_5 = TRUE;
    obj->useLightMask = TRUE;
    obj->lightMask = 0xF;
    for (i = 0; i < 6; i++) {
        obj->tracks[i].slot = -1;
        obj->tracks[i].active = FALSE;
    }
    res = &obj->u.model.res;
    if (sharedIndex >= 0) {
        ScriptObj3d *owner = Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, sharedIndex);

        res->modelFile = owner->u.model.res.modelFile;
        res->sharedIndex = sharedIndex;
        res->shared = TRUE;
    } else {
        monster = Str_Find(desc->dir, data_020ab5a8) >= 0;
        OS_SPrintf(path, data_020ab5b4, desc->dir, desc->name);
        effect = FALSE;
        for (j1 = 0; j1 < 4; j1++) {
            if (STD_CompareString(data_020ab3e0[j1], path) == 0) {
                effect = TRUE;
                break;
            }
        }
        effect |= Str_Find(path, data_020ab5c4) >= 0;
        effect |= Str_Find(path, data_020ab5d0) >= 0;
        effect |= Str_Find(path, data_020ab5e4) >= 0;
        effect |= Str_Find(path, data_020ab5f8) >= 0;
        if (STD_CompareString(path, data_020ab60c) == 0) {
            effect = FALSE;
        }
        if (Str_Find(path, data_020ab580) >= 0) {
            effect = FALSE;
        }
        if (Str_Find(path, data_020ab594) >= 0) {
            effect = FALSE;
        }
        if (monster || effect) {
            Heap_SetCurrent(1);
        }
        heap1 = Heap_GetCurrent();
        switched1 = ScriptObj3d_IsCursorEffect(path);
        if (switched1) {
            Heap_SetCurrent(0);
        }
        if (func_01ffa508(path)) {
            stage = FALSE;
            for (j2 = 0; j2 < 8; j2++) {
                if (STD_CompareString(data_020ab3f0[j2], path) == 0) {
                    stage = TRUE;
                    break;
                }
            }
            if (stage) {
                res->modelFile = func_01ffa4e4(path);
            } else {
                res->modelFile = func_01ffa4c0(path);
            }
            res->shared = FALSE;
            ScriptState_SetVar(0x1C, 0);
        } else {
            obj->active = FALSE;
            ScriptState_SetVar(0x1C, 1);
            return FALSE;
        }
        if (switched1) {
            Heap_SetCurrent(heap1);
        }
        if (monster || effect) {
            Heap_SetCurrent(0);
        }
    }
    heap2 = Heap_GetCurrent();
    switched2 = ScriptObj3d_IsCursorEffect(path); // path is not set when the files are shared (as in the ROM)
    if (switched2) {
        Heap_SetCurrent(0);
    }
    if (!NNS_FndMountArchive(&arc, data_020ab628, res->modelFile)) {
        return FALSE;
    }
    if (Overlay_GetModelState()) {
        data_020b69f0 = obj->unk_144;
        data_020b69f4 = obj->unk_148;
    }
    if (desc->flags & 2) {
        OS_SPrintf(path, data_020ab62c, desc->name);
        res->mdlFile = NNS_FndGetArchiveFileByName(path);
    }
    mdl = func_01ffaaa8(res->mdlFile);
    if (desc->flags & 0x20) {
        void **texPtn;

        OS_SPrintf(path, data_020ab63c, desc->name);
        texPtn = func_01ffb164(NNS_FndGetArchiveFileByName(path));
        res->anims |= 8;
        if (otherIndex >= 0) {
            ScriptObj3d *other = Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, otherIndex);

            res->renderObj = func_01ffebf8(mdl, other->u.model.res.renderObj, texPtn, 1);
        } else {
            res->renderObj = func_01ffeaf4(mdl, texPtn, 1);
        }
        res->renderObj->unk_0A0 = func_01ffb490(*texPtn);
        func_01fff0c0(res->renderObj, 0, 0, 1);
        func_01fff0c0(res->renderObj, 1, 0, 1);
        Heap_SetCurrent(heap2);
    } else if (otherIndex >= 0) {
        ScriptObj3d *other = Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, otherIndex);

        res->renderObj = func_01ffeb70(mdl, other->u.model.res.renderObj);
    } else {
        res->renderObj = func_01ffeab0(mdl);
    }
    Heap_Free(mdl);
    if (desc->flags & 4) {
        OS_SPrintf(path, data_020ab650, desc->name);
        res->renderObj->unk_080 = func_01ffacdc(NNS_FndGetArchiveFileByName(path));
        res->anims |= 1;
        func_01ffecc4(res->renderObj, 0, 0, 1);
        func_01ffecc4(res->renderObj, 1, 0, 1);
    }
    if (desc->flags & 8) {
        void **anim;

        OS_SPrintf(path, data_020ab664, desc->name);
        anim = func_01ffaf54(NNS_FndGetArchiveFileByName(path));
        res->renderObj->unk_090 = anim;
        res->renderObj->unk_094 = func_01ffb418(*anim);
        res->anims |= 2;
        func_01ffeee8(res->renderObj, 0, 0, 1);
        func_01ffeee8(res->renderObj, 1, 0, 1);
    }
    if (desc->flags & 0x10) {
        void **anim;

        OS_SPrintf(path, data_020ab678, desc->name);
        anim = func_01ffad58(NNS_FndGetArchiveFileByName(path));
        res->renderObj->unk_088 = anim;
        res->renderObj->unk_08C = func_01ffb454(*anim);
        res->anims |= 4;
        func_01ffed94(res->renderObj, 0, 0, 1);
        func_01ffed94(res->renderObj, 1, 0, 1);
    }
    if (desc->flags & 0x40) {
        void **anim;

        OS_SPrintf(path, data_020ab68c, desc->name);
        anim = func_01ffb2cc(NNS_FndGetArchiveFileByName(path));
        res->renderObj->unk_0A4 = anim;
        res->renderObj->unk_0A8 = func_01ffb4c8(*anim);
        res->anims |= 0x10;
        func_01fff26c(res->renderObj, 0, 0, 1);
        func_01fff26c(res->renderObj, 1, 0, 1);
    }
    NNS_FndUnmountArchive(&arc);
    if (switched2) {
        Heap_SetCurrent(heap2);
    }
    return TRUE;
}

// Frees the model object's model, its files (unless they belong to another object) and its
// tracks.
BOOL ScriptObj3d_FreeModel(ScriptObj3d *obj) {
    ScriptModelRes *res = &obj->u.model.res;
    s32 i;

    if (res->renderObj != NULL) {
        func_01ffec34(res->renderObj);
        res->renderObj = NULL;
    }
    if (res->modelFile != NULL && !res->shared) {
        File_Free(res->modelFile);
        res->modelFile = NULL;
    }
    for (i = 0; i < 2; i++) {
        if (res->texFiles[i] != NULL && !res->shared) {
            File_Free(res->texFiles[i]);
            res->texFiles[i] = NULL;
        }
    }
    for (i = 0; i < 6; i++) {
        if (obj->tracks[i].slot >= 0) {
            ScriptSlot_Free(obj->tracks[i].slot);
            obj->tracks[i].slot = -1;
            obj->tracks[i].active = FALSE;
        }
    }
    obj->active = FALSE;
    return TRUE;
}

static inline void Model_SetPos(Model *model, s32 x, s32 y, s32 z) {
    model->pos.x = x;
    model->pos.y = y;
    model->pos.z = z;
}

// The ROM computes the angles in the order y, z, x, and arguments are evaluated from the last
// one: so the parameters go x, z, y.
static inline void Model_SetRot(Model *model, u16 x, u16 z, u16 y) {
    model->rot[0] = x;
    model->rot[1] = y;
    model->rot[2] = z;
}

// Copies the object's state to its render object: position plus offset, rotation, scale,
// polygon id, alpha, animation frame and the drawing flags.
BOOL ScriptObj3d_UpdateModel(ScriptObj3d *obj) {
    ScriptModelRes *res = &obj->u.model.res;
    ScriptObj3dPool *pool = GetObj3dPool();
    s32 polygonId = 0;
    s32 alpha;
    s32 now;
    s32 frame;

    Model_SetPos(res->renderObj, obj->pos.x + obj->offset.x, obj->pos.y + obj->offset.y,
                 obj->pos.z + obj->offset.z);
    Model_SetRot(res->renderObj, (obj->rot.x & 0xFFF) << 4, (obj->rot.z & 0xFFF) << 4,
                 (obj->rot.y & 0xFFF) << 4);
    res->renderObj->scale.x = obj->scale.x;
    res->renderObj->scale.y = obj->scale.y;
    res->renderObj->scale.z = obj->scale.z;
    res->renderObj->unk_07C_25 = obj->unk_158_3;
    switch (obj->polygonIdMode) {
    case 0:
        break;
    case 1:
        polygonId = pool->polygonIds[1].start + pool->nextPolygonId;
        pool->nextPolygonId++;
        if (pool->nextPolygonId >= pool->polygonIds[1].count) {
            pool->nextPolygonId = 0;
        }
        break;
    case 2:
        polygonId = pool->polygonIds[2].start + obj->polygonId;
        break;
    }
    res->renderObj->polygonId = polygonId;
    res->renderObj->unk_07C_29 = obj->polygonIdMode == 0;
    alpha = obj->alpha.x >> 4;
    if (!obj->unk_158_1) {
        alpha = 0;
    }
    if (obj->unk_158_9) {
        s16 other = obj->unk_156;

        if (other < 0) {
            if (ScriptObj3d_IsLoading(obj)) {
                alpha = 0;
            }
        } else if (ScriptObj3d_IsLoading(Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, other))) {
            alpha = 0;
        }
    }
    if (alpha != 31) {
        res->renderObj->alpha = alpha;
        res->renderObj->translucent = TRUE;
    } else {
        res->renderObj->translucent = FALSE;
    }
    now = ScriptState_GetFrame();
    frame = obj->frame.x >> 4;
    if (frame != obj->lastFrame) {
        func_01ffbb9c(res->renderObj, 0, frame);
        obj->lastFrame = frame;
    }
    obj->unk_14C = now;
    if (obj->unk_158_5) {
        res->renderObj->unk_064 = 0x7FFF;
        res->renderObj->unk_060_13 = TRUE;
    } else {
        res->renderObj->unk_060_13 = FALSE;
    }
    res->renderObj->unk_07C_30 = obj->unk_158_6;
    res->renderObj->unk_060_17 = obj->unk_158_7;
    res->renderObj->farPlane = obj->unk_158_8 || obj->unk_158_4;
    res->renderObj->unk_060_4 = obj->unk_158_11;
    if (obj->useLightMask) {
        res->renderObj->lightMask = obj->lightMask;
        res->renderObj->useLightMask = TRUE;
    } else {
        res->renderObj->useLightMask = FALSE;
    }
    res->renderObj->unk_07C_21 = obj->unk_158_4 ? 1 : 0;
    return TRUE;
}

// Sets the frame of every animation the model has (res->anims, one bit per kind). Mode 0
// sets kinds 6 and 1, modes 1 and 2 set kind 5. Bit 0 of `flags` is passed on to the model
// library with each frame.
BOOL ScriptObj3d_SetAnimFrame(ScriptObj3d *obj, u32 mode, u32 flags, s32 frame) {
    ScriptModelRes *res = &obj->u.model.res;
    Model *model = res->renderObj;
    s32 flag = flags & 1;

    switch (mode) {
    case 0:
        if (res->anims & 1) {
            func_01ffecc4(model, 6, frame, flag);
            func_01ffecc4(model, 1, frame, flag);
        }
        if (res->anims & 2) {
            func_01ffeee8(model, 6, frame, flag);
            func_01ffeee8(model, 1, frame, flag);
        }
        if (res->anims & 4) {
            func_01ffed94(model, 6, frame, flag);
            func_01ffed94(model, 1, frame, flag);
        }
        if (res->anims & 8) {
            func_01fff0c0(model, 6, frame, flag);
            func_01fff0c0(model, 1, frame, flag);
        }
        if (res->anims & 0x10) {
            func_01fff26c(model, 6, frame, flag);
            func_01fff26c(model, 1, frame, flag);
        }
        break;
    case 1:
    case 2:
        if (res->anims & 1) {
            func_01ffecc4(model, 5, frame, flag);
        }
        if (res->anims & 2) {
            func_01ffeee8(model, 5, frame, flag);
        }
        if (res->anims & 4) {
            func_01ffed94(model, 5, frame, flag);
        }
        if (res->anims & 8) {
            func_01fff0c0(model, 5, frame, flag);
        }
        if (res->anims & 0x10) {
            func_01fff26c(model, 5, frame, flag);
        }
        break;
    }
    return TRUE;
}

// Loads file `index` of the model from "<dir><name>.narc.LZ" (index < 0: the model file) and
// replaces its model animation (flags bit 0) and texture animation (bit 2) with the ones in
// it. Flags bit 7 keeps an animation that is already loaded.
BOOL ScriptObj3d_LoadAnims(ScriptObj3d *obj, s32 index, s32 flags, ScriptModelDesc *desc) {
    ScriptModelRes *res = &obj->u.model.res;
    char path[64];
    NNSFndArchive arc;
    void *file;

    index = (s8)index; // both the caller and this function narrow it
    if (index >= 0 && res->texFiles[index] != NULL) {
        File_Free(res->texFiles[index]);
        res->texFiles[index] = NULL;
    }
    if (res->shared) {
        ScriptObj3d *owner = Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, res->sharedIndex);

        file = owner->u.model.res.texFiles[index];
        res->texFiles[index] = file;
    } else if (index >= 0) {
        OS_SPrintf(path, data_020ab5b4, desc->dir, desc->name);
        file = func_01ffa4c0(path);
        res->texFiles[index] = file;
    } else {
        file = res->modelFile;
    }
    if (!NNS_FndMountArchive(&arc, data_020ab628, file)) {
        return FALSE;
    }
    if (flags & 1) {
        void *anim = res->renderObj->unk_080;

        if (anim == NULL || !(flags & 0x80)) {
            if (anim != NULL) {
                func_01ffa630(anim);
                res->renderObj->unk_080 = NULL;
                res->anims &= ~1;
            }
            if (desc->flags & 4) {
                OS_SPrintf(path, data_020ab650, desc->name);
                res->renderObj->unk_080 = func_01ffacdc(NNS_FndGetArchiveFileByName(path));
                res->anims |= 1;
                func_01ffecc4(res->renderObj, 0, 0, 1);
                func_01ffecc4(res->renderObj, 1, 0, 1);
            }
        }
    }
    if (flags & 4) {
        void *anim = res->renderObj->unk_088;

        if (anim == NULL || !(flags & 0x80)) {
            if (anim != NULL) {
                func_01ffa6f0(anim);
                res->renderObj->unk_088 = NULL;
                res->anims &= ~4;
            }
            if (desc->flags & 0x10) {
                void *data;

                OS_SPrintf(path, data_020ab678, desc->name);
                data = NNS_FndGetArchiveFileByName(path);
                if (data == NULL) {
                    NNS_FndUnmountArchive(&arc);
                    return FALSE;
                }
                res->renderObj->unk_088 = func_01ffad58(data);
                res->anims |= 4;
                func_01ffed94(res->renderObj, 0, 0, 1);
                func_01ffed94(res->renderObj, 1, 0, 1);
            }
        }
    }
    NNS_FndUnmountArchive(&arc);
    return TRUE;
}

// Releases what the model uses from file `index` (index < 0: the model file): with flags bit 0,
// renderObj->unk_080; with bit 2, renderObj->unk_088. A texture file of its own is freed too.
BOOL ScriptObj3d_FreeAnims(ScriptObj3d *obj, s32 index, s32 flags) {
    ScriptModelRes *res = &obj->u.model.res;
    void *file;

    index = (s8)index; // both the caller and this function narrow it

    if (res->shared) {
        ScriptObj3d *owner = Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_OBJ3D, res->sharedIndex);

        file = owner->u.model.res.texFiles[index];
    } else if (index >= 0) {
        file = res->texFiles[index];
    } else {
        file = res->modelFile;
    }
    if (file == NULL) {
        return TRUE;
    }
    if ((flags & 1) && res->renderObj->unk_080 != NULL) {
        func_01ffa630(res->renderObj->unk_080);
        res->renderObj->unk_080 = NULL;
    }
    if ((flags & 4) && res->renderObj->unk_088 != NULL) {
        func_01ffa6f0(res->renderObj->unk_088);
        res->renderObj->unk_088 = NULL;
    }
    if (!res->shared && index >= 0 && res->texFiles[index] != NULL) {
        File_Free(res->texFiles[index]);
        res->texFiles[index] = NULL;
    }
    return TRUE;
}

// Turns light `light` (0-3) of the object on or off; light < 0: all of them.
BOOL ScriptObj3d_SetLight(ScriptObj3d *obj, s32 light, BOOL on) {
    if (light < 0) {
        obj->lightMask = on ? 0xF : 0;
    } else if (on) {
        obj->lightMask |= 1 << light;
    } else {
        obj->lightMask &= ~(1 << light);
    }
    return TRUE;
}

BOOL func_02028e34(ScriptObj3d *obj, s32 bit, BOOL on) {
    if (bit < 0) {
        u32 all;

        if (on) {
            all = -1;
        } else {
            all = 0;
        }
        obj->unk_144 = all;
    } else if (on) {
        obj->unk_144 |= 1 << bit;
    } else {
        obj->unk_144 &= ~(1 << bit);
    }
    return TRUE;
}

BOOL func_02028e78(ScriptObj3d *obj, s32 bit, BOOL on) {
    if (bit < 0) {
        u32 all;

        if (on) {
            all = -1;
        } else {
            all = 0;
        }
        obj->unk_148 = all;
    } else if (on) {
        obj->unk_148 |= 1 << bit;
    } else {
        obj->unk_148 &= ~(1 << bit);
    }
    return TRUE;
}

// Splits the 64 polygon ids into three consecutive ranges of counts[0], counts[1] and
// counts[2] ids.
BOOL ScriptObj3d_SetPolygonIdRanges(s32 *counts) {
    ScriptObj3dPool *pool = GetObj3dPool();
    s32 start = 0;
    s32 i;

    for (i = 0; i < 3; i++) {
        pool->polygonIds[i].start = start;
        pool->polygonIds[i].count = counts[i];
        start += pool->polygonIds[i].count;
        if (i == 0 && Overlay_GetModelState()) {
            data_020b69e8 = pool->polygonIds[i].start;
            data_020b69ec = pool->polygonIds[i].count;
        }
    }
    return TRUE;
}
