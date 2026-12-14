// 3D objects of the scripts (script object type 3, see func_02024778.c): a pool of
// UnkStruct_02026ac8, each a polygon list or a model, run by its own commands and drawn by the
// 3D engine.
// The whole original file, 0x02026a0c-0x02028f0c. This unit is not `complete`: func_02026a0c,
// func_02027a6c and func_02028ebc do not match yet (notas: intentos.md). The pool is a static
// local used from the start to the end of the file, so the file cannot be split into complete
// units around them, as the cameras are.
#pragma thumb on

#include "functions.h"
#include "registers.h"
#include "script.h"
#include "variables.h"

typedef struct {
    /* 0x0 */ s16 start;
    /* 0x2 */ s16 count;
} UnkStruct_02121a1c_Range;

// The texture of the models, set by command 0x65 from a polygon description.
typedef struct {
    /* 0x00 */ u8 format;
    /* 0x01 */ u8 unk_01[3];
    /* 0x04 */ s16 width;
    /* 0x06 */ s16 height;
    /* 0x08 */ u8 unk_08[0x14];
    /* 0x1C */ BOOL color0Opaque;
} UnkStruct_02121a1c_Tex; // size 0x20

typedef struct {
    /* 0x00 */ UnkStruct_02026ac8 *objs;
    /* 0x04 */ s32 count;
    /* 0x08 */ UnkStruct_02121a1c_Tex tex;
    /* 0x28 */ UnkStruct_02121a1c_Range polygonIds[3]; // consecutive ranges of polygon ids
    /* 0x34 */ s16 nextPolygonId;                      // in range 1, see func_02027a6c
} UnkStruct_02121a1c; // size 0x38

typedef struct {
    /* 0x0 */ s32 by;
    /* 0x4 */ void *key;
    /* 0x8 */ s32 what;
} UnkStruct_020259b4;

typedef struct {
    /* 0x00 */ s32 m[3][3];
} Mtx33; // size 0x24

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
extern u32 data_0211e550;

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
void func_01ffb764(UnkStruct_02026ac8_Model *model, s32 arg1, u32 arg2, UnkStruct_02121a1c_Tex *tex);
void func_01ffb7e8(UnkStruct_02026ac8_Model *model, s32 arg1, u32 arg2, u32 arg3);
void func_01ffb9b0(UnkStruct_02026ac8_Model *model, s32 arg1, u32 arg2);
void func_01ffb9f4(UnkStruct_02026ac8_Model *model, s32 arg1, u32 arg2, u32 arg3);
void func_01ffbb9c(UnkStruct_02026ac8_Model *model, s32 arg1, s32 frame);
void func_01ffbcc4(UnkStruct_02026ac8_Model *model);
void func_01ffbdcc(UnkStruct_02026ac8_Model *model, s32 arg1, s32 arg2);
void func_01ffbe14(UnkStruct_02026ac8_Model *model, s32 arg1, s32 arg2);
void func_01ffbe5c(UnkStruct_02026ac8_Model *model, s32 arg1, s32 arg2);
void func_01ffbea4(UnkStruct_02026ac8_Model *model, s32 arg1, s32 arg2);
void func_01ffbeec(UnkStruct_02026ac8_Model *model, s32 arg1, s32 arg2);
void func_01ffbf70(UnkStruct_02026ac8_Model *model, s32 arg1, u32 arg2);
UnkStruct_02026ac8_Model *func_01ffeab0(void *mdl);
UnkStruct_02026ac8_Model *func_01ffeaf4(void *mdl, void **texPtn, s32 arg2);
UnkStruct_02026ac8_Model *func_01ffeb70(void *mdl, UnkStruct_02026ac8_Model *other);
UnkStruct_02026ac8_Model *func_01ffebf8(void *mdl, UnkStruct_02026ac8_Model *other, void **texPtn,
                                        s32 arg3);
void func_01ffec34(UnkStruct_02026ac8_Model *model);
void func_01ffecc4(UnkStruct_02026ac8_Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01ffed94(UnkStruct_02026ac8_Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01ffeee8(UnkStruct_02026ac8_Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01fff0c0(UnkStruct_02026ac8_Model *model, s32 arg1, s32 frame, s32 arg3);
void func_01fff26c(UnkStruct_02026ac8_Model *model, s32 arg1, s32 frame, s32 arg3);
s32 func_01fff42c(void);
void func_01fff454(s32 *mode, u16 *color);
void func_01fff48c(s32 *mode, u16 *color);
void func_01fff4c4(s32 *mode, u16 *color);
void func_01fff4fc(s32 *mode, u16 *color);
void func_02016450(s32 heap);
s32 func_0201645c(void);
BOOL func_0201757c(void);
BOOL func_020259b4(UnkStruct_020259b4 *cancel);
void func_02025dbc(Mtx43 *dest);
void func_0203c558(Mtx33 *mtx, s16 sin, s16 cos);
void func_0203c574(Mtx33 *mtx, s16 sin, s16 cos);
void func_0203c590(Mtx33 *mtx, s16 sin, s16 cos);
BOOL func_0207c714(void *arc, const char *name, void *file);
void func_0207c7e0(void *arc);
void *func_0207c7fc(const char *path);
void func_02082a58(Mtx43 *mtx);
void func_02082a6c(Mtx33 *mtx);
void func_0208c988(void *heap, void *ptr);
s32 func_0208cbbc(const char *a, const char *b); // strcmp-like
BOOL func_02027a24(UnkStruct_02026ac8 *obj);
void func_02027a6c(UnkStruct_02026ac8 *obj);
void func_02027fa8(s32 format, s32 texGen, s32 sizeS, s32 sizeT, s32 repeat, s32 flip, s32 color0,
                   u32 addr);
void func_02027fe4(s16 x, s16 y, s16 z);
BOOL func_02028000(UnkStruct_02026ac8 *obj);
BOOL func_0202808c(UnkStruct_02026ac8 *obj);
void func_02028118(UnkStruct_02026ac8 *obj);
void func_0202812c(UnkStruct_02026ac8 *obj);
BOOL func_02028150(const char *name);
BOOL func_0202817c(UnkStruct_02026ac8 *obj, UnkStruct_0202817c_Desc *desc, s32 sharedIndex, s32 arg3);
BOOL func_02028708(UnkStruct_02026ac8 *obj);
BOOL func_02028798(UnkStruct_02026ac8 *obj);
BOOL func_02028a70(UnkStruct_02026ac8 *obj, u32 mode, u32 arg2, s32 frame);
BOOL func_02028b94(UnkStruct_02026ac8 *obj, s32 index, s32 flags, UnkStruct_0202817c_Desc *desc);
BOOL func_02028d24(UnkStruct_02026ac8 *obj, s32 index, s32 flags);
BOOL func_02028dc4(UnkStruct_02026ac8 *obj, s32 light, BOOL on);
BOOL func_02028e34(UnkStruct_02026ac8 *obj, s32 bit, BOOL on);
BOOL func_02028e78(UnkStruct_02026ac8 *obj, s32 bit, BOOL on);
BOOL func_02028ebc(s32 *counts);

// The pool: a static local reached through an inline getter, as for the cameras
// (func_02025dd4.c).
static inline UnkStruct_02121a1c *GetObj3dPool(void) {
    static UnkStruct_02121a1c pool;

    return &pool;
}

// Allocates `count` 3D objects. All 64 polygon ids go to range 0.
BOOL func_02026a0c(s32 count) {
    UnkStruct_02121a1c *pool = GetObj3dPool();
    s32 counts[3] = {0x40, 0, 0};
    UnkStruct_02121a1c_Tex *tex = &GetObj3dPool()->tex;

    func_020894c8(0, pool, sizeof(UnkStruct_02121a1c));
    GetObj3dPool()->count = count;
    if (GetObj3dPool()->objs == NULL) {
        u32 size = count * sizeof(UnkStruct_02026ac8);

        pool->objs = func_02016468(size, 4, 5);
        func_020894c8(0, pool->objs, size);
    }
    tex->format = 5;
    tex->width = 0x80;
    tex->height = 0x80;
    tex->color0Opaque = FALSE;
    func_02028ebc(counts);
    return TRUE;
}

BOOL func_02026a7c(void) {
    UnkStruct_02121a1c *pool = GetObj3dPool();
    s32 i;

    for (i = 0; i < pool->count; i++) {
        if (pool->objs[i].base.pc != NULL) {
            func_02026b14(&pool->objs[i]);
        }
    }
    if (pool->objs != NULL) {
        func_020164dc(pool->objs);
        pool->objs = NULL;
    }
    return TRUE;
}

// Called once per frame before the objects are drawn.
BOOL func_02026ab8(void) {
    GetObj3dPool()->nextPolygonId = 0;
    return TRUE;
}

// Takes a free 3D object and points it at the commands at `arg`.
UnkStruct_02026ac8 *func_02026ac8(u32 arg) {
    UnkStruct_02121a1c *pool = GetObj3dPool();
    UnkStruct_02026ac8 *obj;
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
    func_020894c8(0, obj, sizeof(UnkStruct_02026ac8));
    obj->base.pc = (u32 *)arg;
    return obj;
}

BOOL func_02026b14(UnkStruct_02026ac8 *obj) {
    if (obj->base.pc == NULL) {
        return FALSE;
    }
    if (obj->isPolygon) {
        func_02027a24(obj);
    } else {
        func_02028708(obj);
    }
    obj->base.pc = NULL;
    return TRUE;
}

// Command operands (see func_020253c4): most have their kind in bits 16-23 of the command word;
// the commands with two operands have one kind in bits 20-23 and the other in bits 16-19.
#define ARG(obj, value) func_020253c4(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xFF, (value))
#define ARG_HI(obj, value) func_020253c4(&(obj)->base, ((obj)->base.pc[0] >> 20) & 0xF, (value))
#define ARG_LO(obj, value) func_020253c4(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xF, (value))

// Runs the object's commands for this frame: the common ones (func_02024f30) and 0x40-0x76.
BOOL func_02026b40(UnkStruct_02026ac8 *obj) {
    UnkStruct_02121a1c *pool = GetObj3dPool();
    BOOL yield = FALSE;
    u32 *start = obj->base.pc;

    while (!yield && !func_02024f30(&obj->base)) {
        switch (obj->base.pc[0] >> 24) {
        case 0x40: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            func_020278d4(obj, &((UnkStruct_020278d4_Desc *)obj->base.pc[1])[index]);
            obj->base.pc += 2;
            break;
        }
        case 0x41: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 texOffset = obj->base.pc[2];
            s32 palOffset = obj->base.pc[3];
            UnkStruct_020278d4_Desc desc = ((UnkStruct_020278d4_Desc *)obj->base.pc[1])[index];

            if (texOffset != 0x80000000) {
                desc.texAddr += texOffset;
            }
            if (palOffset != 0x80000000) {
                desc.palAddr += palOffset;
            }
            func_020278d4(obj, &desc);
            obj->base.pc += 4;
            break;
        }
        case 0x73: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 texAddr = func_0202525c(&obj->base, obj->base.pc[2] - 0x20) << 16;
            s32 palAddr;

            texAddr |= func_0202525c(&obj->base, obj->base.pc[2] - 0x1F);
            palAddr = func_0202525c(&obj->base, obj->base.pc[3] - 0x20);
            UnkStruct_020278d4_Desc desc = ((UnkStruct_020278d4_Desc *)obj->base.pc[1])[index];

            if (texAddr != 0x80000000) {
                desc.texAddr = texAddr;
            }
            if (palAddr != 0x80000000) {
                desc.palAddr = palAddr;
            }
            func_020278d4(obj, &desc);
            obj->base.pc += 4;
            break;
        }
        case 0x74:
            obj->base.pc += 3;
            break;
        case 0x75:
            func_02016450(ARG(obj, obj->base.pc[0] & 0xFFFF));
            obj->base.pc++;
            break;
        case 0x76:
            obj->u.poly.desc.texFormat = obj->base.pc[0];
            obj->base.pc++;
            break;
        case 0x42: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            func_0202817c(obj, &((UnkStruct_0202817c_Desc *)obj->base.pc[1])[index], -1, -1);
            obj->base.pc += 2;
            break;
        }
        case 0x43: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            func_0202817c(obj, &((UnkStruct_0202817c_Desc *)obj->base.pc[1])[index],
                          (s16)obj->base.pc[2], (s16)(obj->base.pc[2] >> 16));
            obj->base.pc += 3;
            break;
        }
        case 0x44:
            if (obj->isPolygon) {
                if (obj->texLoading) {
                    UnkStruct_020259b4 cancel;

                    cancel.by = 0;
                    cancel.key = obj;
                    cancel.what = 3;
                    func_020259b4(&cancel);
                }
                func_02027a24(obj);
                obj->base.pc++;
                break;
            }
            if (obj->u.model.res.renderObj != NULL && obj->u.model.res.renderObj->busy) {
                yield = TRUE;
                break;
            }
            func_02028708(obj);
            obj->base.pc++;
            break;
        case 0x45:
            obj->unk_158_1 = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x46: {
            Vec32 *vec = &obj->pos;

            vec->x = (s16)ARG(obj, obj->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF) << 4;
            vec->z = (s16)ARG(obj, obj->base.pc[2] & 0xFFFF) << 4;
            obj->tracks[0].value = *vec;
            obj->base.pc += 3;
            break;
        }
        case 0x47:
            if (func_020254d0(&obj->base, &obj->tracks[0], &obj->pos)) {
                yield = TRUE;
            }
            break;
        case 0x48:
            if (func_020254d0(&obj->base, &obj->tracks[1], &obj->rot)) {
                yield = TRUE;
            }
            break;
        case 0x49:
            if (func_020254d0(&obj->base, &obj->tracks[2], &obj->scale)) {
                yield = TRUE;
            }
            break;
        case 0x4A:
            if (func_020254d0(&obj->base, &obj->tracks[3], &obj->alpha)) {
                yield = TRUE;
            }
            break;
        case 0x4B:
            obj->tracks[4].interp = 1;
            if (func_020254d0(&obj->base, &obj->tracks[4], &obj->offset)) {
                yield = TRUE;
            }
            break;
        case 0x4C:
            if (func_020254d0(&obj->base, &obj->tracks[5], &obj->frame)) {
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
        case 0x4E: {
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
                func_0202808c(obj);
            } else {
                func_02028000(obj);
            }
            break;
        }
        case 0x4F: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            obj->u.poly.desc.vertices = ((UnkStruct_020278d4_Desc *)obj->base.pc[1])[index].vertices;
            obj->base.pc += 2;
            break;
        }
        case 0x50: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);

            obj->u.poly.desc.texCoords = ((UnkStruct_020278d4_Desc *)obj->base.pc[1])[index].texCoords;
            obj->base.pc += 2;
            break;
        }
        case 0x51: {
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
        case 0x59:
            obj->useLightMask = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case 0x5A: {
            s16 light = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

            func_02028dc4(obj, light, ARG_LO(obj, obj->base.pc[1] & 0xFFFF));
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
        case 0x62: {
            s32 frame = ARG_LO(obj, obj->base.pc[1] & 0xFFFF);

            func_02028a70(obj, obj->base.pc[0] & 0xFFFF, (obj->base.pc[1] >> 16) & 0xFFFF, frame);
            obj->base.pc += 2;
            break;
        }
        case 0x63: {
            s32 index = ARG(obj, obj->base.pc[1] & 0xFFFF);

            func_02028b94(obj, (s8)(obj->base.pc[1] >> 24), (u8)(obj->base.pc[1] >> 16),
                          &((UnkStruct_0202817c_Desc *)obj->base.pc[2])[index]);
            obj->base.pc += 3;
            break;
        }
        case 0x64:
            func_02028d24(obj, (s8)(obj->base.pc[0] >> 8), (u8)obj->base.pc[0]);
            obj->base.pc++;
            break;
        case 0x65: {
            UnkStruct_02121a1c_Tex *tex = &pool->tex;
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            UnkStruct_020278d4_Desc *desc = &((UnkStruct_020278d4_Desc *)obj->base.pc[1])[index];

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
        case 0x66: {
            s32 value = ARG(obj, obj->base.pc[0] & 0xFFFF);

            if (obj->isPolygon) {
                obj->u.poly.desc.texAddr = obj->base.pc[1];
            } else {
                func_01ffb764(obj->u.model.res.renderObj, value, obj->base.pc[1], &pool->tex);
            }
            obj->base.pc += 2;
            break;
        }
        case 0x67: {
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
        case 0x6C: {
            s32 counts[3];

            counts[0] = ARG(obj, obj->base.pc[1] & 0xFFFF);
            counts[1] = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);
            counts[2] = ARG(obj, obj->base.pc[2] & 0xFFFF);
            func_02028ebc(counts);
            obj->base.pc += 3;
            break;
        }
        case 0x6D:
            obj->polygonIdMode = ARG(obj, obj->base.pc[1] & 0xFFFF);
            obj->polygonId = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);
            obj->base.pc += 2;
            break;
        case 0x71:
            if (func_020278ac(obj)) {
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
            func_02025688(&obj->base, &obj->tracks[0], &obj->pos);
        }
        if (obj->tracks[1].active) {
            func_02025688(&obj->base, &obj->tracks[1], &obj->rot);
        }
        if (obj->tracks[2].active) {
            func_02025688(&obj->base, &obj->tracks[2], &obj->scale);
        }
        if (obj->tracks[3].active) {
            func_02025688(&obj->base, &obj->tracks[3], &obj->alpha);
        }
        if (obj->tracks[4].active) {
            func_02025688(&obj->base, &obj->tracks[4], &obj->offset);
        }
        if (obj->tracks[5].active) {
            func_02025688(&obj->base, &obj->tracks[5], &obj->frame);
        }
    }
    obj->base.idleFrames++;
    return TRUE;
}

// Draws the object. Positions, offsets and scales are kept in 1.27.4 by the commands unless
// unk_158_4 is set; the 3D engine wants 1.19.12.
BOOL func_0202771c(UnkStruct_02026ac8 *obj) {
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
                        if (func_020278ac(obj)) {
                            draw = FALSE;
                        }
                    } else if (func_020278ac(func_02024b48(func_02024b28(), 3, other))) {
                        draw = FALSE;
                    }
                }
                if (draw) {
                    func_02027a6c(obj);
                }
            }
        } else {
            func_02028798(obj);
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
BOOL func_020278ac(UnkStruct_02026ac8 *obj) {
    if (obj->isPolygon) {
        return obj->texLoading;
    }
    if (obj->u.model.res.renderObj != NULL) {
        return obj->u.model.res.renderObj->busy;
    }
    return FALSE;
}

// Makes the object a polygon list built from `desc`, and starts loading its texture.
BOOL func_020278d4(UnkStruct_02026ac8 *obj, UnkStruct_020278d4_Desc *desc) {
    UnkStruct_02024e34_Obj base = obj->base;
    s32 i;

    func_020894c8(0, obj, sizeof(UnkStruct_02026ac8));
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
    func_02028000(obj);
    return TRUE;
}

BOOL func_02027a24(UnkStruct_02026ac8 *obj) {
    s32 i;

    for (i = 0; i < 6; i++) {
        if (obj->tracks[i].slot >= 0) {
            func_02025450(obj->tracks[i].slot);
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
void func_02027a6c(UnkStruct_02026ac8 *obj) {
    UnkStruct_020278d4_Desc *desc = &obj->u.poly.desc;
    s32 polygonId = 0;
    Vec16 *vertices = desc->vertices;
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
        Mtx33 rot;
        u16 angle;

        angle = obj->rot.z << 4;
        if (angle != 0) {
            func_0203c590(&rot, SIN(angle), COS(angle));
            func_02082a6c(&rot);
        }
        angle = obj->rot.y << 4;
        if (angle != 0) {
            func_0203c574(&rot, SIN(angle), COS(angle));
            func_02082a6c(&rot);
        }
        angle = obj->rot.x << 4;
        if (angle != 0) {
            func_0203c558(&rot, SIN(angle), COS(angle));
            func_02082a6c(&rot);
        }
    }
    if (obj->scale.x != 0x1000 || obj->scale.y != 0x1000 || obj->scale.z != 0x1000) {
        MtxScale(obj->scale.x, obj->scale.y, obj->scale.z);
    }
    if (obj->unk_158_3) {
        Mtx43 camera;

        func_02025dbc(&camera);
        func_02082a58(&camera);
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

        func_02027fa8(desc->texFormat, 1, desc->texSizeS, desc->texSizeT, 0, 0,
                      (desc->texFlags & 1) != 0, desc->texAddr);
        palAddr = desc->palAddr;
        if (palAddr < 0) {
            palAddr = 0;
        }
        REG_PLTT_BASE = (u32)palAddr >> (4 - (desc->texFormat == 2));
    } else {
        func_02027fa8(0, 0, 0, 0, 0, 0, 0, 0);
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
                Vec16 *v = &vertices[i * 3 + j];

                func_02027fe4(v->x, v->y, v->z);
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
                func_02027fe4(vertices[k].x, vertices[k].y, vertices[k].z);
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

void func_02027fa8(s32 format, s32 texGen, s32 sizeS, s32 sizeT, s32 repeat, s32 flip, s32 color0,
                   u32 addr) {
    REG_TEXIMAGE_PARAM = (addr >> 3) | (format << 26) | (texGen << 30) | (sizeS << 20) | (sizeT << 23) |
                         (repeat << 16) | (flip << 18) | (color0 << 29);
}

void func_02027fe4(s16 x, s16 y, s16 z) {
    REG_VTX_16 = (u16)x | ((u16)y << 16);
    REG_VTX_16 = (u16)z;
}

#pragma optimize_for_size reset

// Starts loading the polygon object's texture (desc->texName) to desc->texAddr and its palette
// to desc->palAddr; an address below 0 or flagged in desc->unk_28 (bit 0: texture, bit 1:
// palette) is skipped. The object waits in texLoading until func_02028118 runs.
BOOL func_02028000(UnkStruct_02026ac8 *obj) {
    UnkStruct_020278d4_Desc *desc = &obj->u.poly.desc;

    if (desc->texName != NULL) {
        UnkStruct_0211e564_Request request;
        BOOL skip;

        func_020894c8(0, &request, sizeof(request));
        request.type = 0;
        func_02094b14(request.path, desc->texName);
        skip = TRUE;
        if (desc->texAddr >= 0 && !(desc->unk_28 & 1)) {
            skip = FALSE;
        }
        request.unk_24 = skip ? -1 : desc->texAddr;
        skip = TRUE;
        if (desc->palAddr >= 0 && !(desc->unk_28 & 2)) {
            skip = FALSE;
        }
        request.unk_28 = skip ? -1 : desc->palAddr;
        request.callback = (void (*)(void *))func_02028118;
        request.callbackArg = obj;
        if (request.unk_24 >= 0 || request.unk_28 >= 0) {
            func_0202582c(&request);
            obj->texLoading = TRUE;
        }
    }
    return TRUE;
}

// The same for a texture name built at run time (script variable 0x40, see command 0x4E): the
// name is freed when the load ends (func_0202812c).
BOOL func_0202808c(UnkStruct_02026ac8 *obj) {
    UnkStruct_020278d4_Desc *desc = &obj->u.poly.desc;

    if (desc->texName != NULL) {
        UnkStruct_0211e564_Request request;
        BOOL skip;

        func_020894c8(0, &request, sizeof(request));
        request.type = 0;
        func_02094b14(request.path, desc->texName);
        skip = TRUE;
        if (desc->texAddr >= 0 && !(desc->unk_28 & 1)) {
            skip = FALSE;
        }
        request.unk_24 = skip ? -1 : desc->texAddr;
        skip = TRUE;
        if (desc->palAddr >= 0 && !(desc->unk_28 & 2)) {
            skip = FALSE;
        }
        request.unk_28 = skip ? -1 : desc->palAddr;
        request.callback = (void (*)(void *))func_0202812c;
        request.callbackArg = obj;
        if (request.unk_24 >= 0 || request.unk_28 >= 0) {
            func_0202582c(&request);
            obj->texLoading = TRUE;
        }
    }
    return TRUE;
}

void func_02028118(UnkStruct_02026ac8 *obj) {
    obj->texLoading = FALSE;
}

void func_0202812c(UnkStruct_02026ac8 *obj) {
    obj->texLoading = FALSE;
    func_0208c988(&data_0211e550, obj->u.poly.desc.texName);
}

// Whether `name` is one of the cursor effects.
BOOL func_02028150(const char *name) {
    BOOL found = FALSE;

    if (func_02016c98(name, data_020ab580) >= 0) {
        found = TRUE;
    }
    if (func_02016c98(name, data_020ab594) >= 0) {
        found = TRUE;
    }
    return found;
}

// Makes the object a model built from `desc`. With sharedIndex >= 0 it uses the model file of
// that type-3 object; otherwise it loads "<dir><name>.narc.LZ" (from heap 1 for monster models
// and some effects). The file is mounted as "ARC:" to read the model and the animations that
// desc->flags asks for. With arg3 >= 0 the render object is built together with that object's.
BOOL func_0202817c(UnkStruct_02026ac8 *obj, UnkStruct_0202817c_Desc *desc, s32 sharedIndex, s32 arg3) {
    UnkStruct_02024e34_Obj base;
    UnkStruct_02026ac8_ModelRes *res;
    char path[64];
    u8 arc[0x68];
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
    func_0201645c();
    base = obj->base;
    unk_144 = obj->unk_144;
    unk_148 = obj->unk_148;
    func_020894c8(0, obj, sizeof(UnkStruct_02026ac8));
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
        UnkStruct_02026ac8 *owner = func_02024b48(func_02024b28(), 3, sharedIndex);

        res->modelFile = owner->u.model.res.modelFile;
        res->sharedIndex = sharedIndex;
        res->shared = TRUE;
    } else {
        monster = func_02016c98(desc->dir, data_020ab5a8) >= 0;
        func_020508f0(path, data_020ab5b4, desc->dir, desc->name);
        effect = FALSE;
        for (j1 = 0; j1 < 4; j1++) {
            if (func_0208cbbc(data_020ab3e0[j1], path) == 0) {
                effect = TRUE;
                break;
            }
        }
        effect |= func_02016c98(path, data_020ab5c4) >= 0;
        effect |= func_02016c98(path, data_020ab5d0) >= 0;
        effect |= func_02016c98(path, data_020ab5e4) >= 0;
        effect |= func_02016c98(path, data_020ab5f8) >= 0;
        if (func_0208cbbc(path, data_020ab60c) == 0) {
            effect = FALSE;
        }
        if (func_02016c98(path, data_020ab580) >= 0) {
            effect = FALSE;
        }
        if (func_02016c98(path, data_020ab594) >= 0) {
            effect = FALSE;
        }
        if (monster || effect) {
            func_02016450(1);
        }
        heap1 = func_0201645c();
        switched1 = func_02028150(path);
        if (switched1) {
            func_02016450(0);
        }
        if (func_01ffa508(path)) {
            stage = FALSE;
            for (j2 = 0; j2 < 8; j2++) {
                if (func_0208cbbc(data_020ab3f0[j2], path) == 0) {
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
            func_02025234(0x1C, 0);
        } else {
            obj->active = FALSE;
            func_02025234(0x1C, 1);
            return FALSE;
        }
        if (switched1) {
            func_02016450(heap1);
        }
        if (monster || effect) {
            func_02016450(0);
        }
    }
    heap2 = func_0201645c();
    switched2 = func_02028150(path); // path is not set when the files are shared (as in the ROM)
    if (switched2) {
        func_02016450(0);
    }
    if (!func_0207c714(arc, data_020ab628, res->modelFile)) {
        return FALSE;
    }
    if (func_0201757c()) {
        data_020b69f0 = obj->unk_144;
        data_020b69f4 = obj->unk_148;
    }
    if (desc->flags & 2) {
        func_020508f0(path, data_020ab62c, desc->name);
        res->mdlFile = func_0207c7fc(path);
    }
    mdl = func_01ffaaa8(res->mdlFile);
    if (desc->flags & 0x20) {
        void **texPtn;

        func_020508f0(path, data_020ab63c, desc->name);
        texPtn = func_01ffb164(func_0207c7fc(path));
        res->anims |= 8;
        if (arg3 >= 0) {
            UnkStruct_02026ac8 *other = func_02024b48(func_02024b28(), 3, arg3);

            res->renderObj = func_01ffebf8(mdl, other->u.model.res.renderObj, texPtn, 1);
        } else {
            res->renderObj = func_01ffeaf4(mdl, texPtn, 1);
        }
        res->renderObj->unk_0A0 = func_01ffb490(*texPtn);
        func_01fff0c0(res->renderObj, 0, 0, 1);
        func_01fff0c0(res->renderObj, 1, 0, 1);
        func_02016450(heap2);
    } else if (arg3 >= 0) {
        UnkStruct_02026ac8 *other = func_02024b48(func_02024b28(), 3, arg3);

        res->renderObj = func_01ffeb70(mdl, other->u.model.res.renderObj);
    } else {
        res->renderObj = func_01ffeab0(mdl);
    }
    func_020164dc(mdl);
    if (desc->flags & 4) {
        func_020508f0(path, data_020ab650, desc->name);
        res->renderObj->unk_080 = func_01ffacdc(func_0207c7fc(path));
        res->anims |= 1;
        func_01ffecc4(res->renderObj, 0, 0, 1);
        func_01ffecc4(res->renderObj, 1, 0, 1);
    }
    if (desc->flags & 8) {
        void **anim;

        func_020508f0(path, data_020ab664, desc->name);
        anim = func_01ffaf54(func_0207c7fc(path));
        res->renderObj->unk_090 = anim;
        res->renderObj->unk_094 = func_01ffb418(*anim);
        res->anims |= 2;
        func_01ffeee8(res->renderObj, 0, 0, 1);
        func_01ffeee8(res->renderObj, 1, 0, 1);
    }
    if (desc->flags & 0x10) {
        void **anim;

        func_020508f0(path, data_020ab678, desc->name);
        anim = func_01ffad58(func_0207c7fc(path));
        res->renderObj->unk_088 = anim;
        res->renderObj->unk_08C = func_01ffb454(*anim);
        res->anims |= 4;
        func_01ffed94(res->renderObj, 0, 0, 1);
        func_01ffed94(res->renderObj, 1, 0, 1);
    }
    if (desc->flags & 0x40) {
        void **anim;

        func_020508f0(path, data_020ab68c, desc->name);
        anim = func_01ffb2cc(func_0207c7fc(path));
        res->renderObj->unk_0A4 = anim;
        res->renderObj->unk_0A8 = func_01ffb4c8(*anim);
        res->anims |= 0x10;
        func_01fff26c(res->renderObj, 0, 0, 1);
        func_01fff26c(res->renderObj, 1, 0, 1);
    }
    func_0207c7e0(arc);
    if (switched2) {
        func_02016450(heap2);
    }
    return TRUE;
}

// Frees the model object's model, its files (unless they belong to another object) and its
// tracks.
BOOL func_02028708(UnkStruct_02026ac8 *obj) {
    UnkStruct_02026ac8_ModelRes *res = &obj->u.model.res;
    s32 i;

    if (res->renderObj != NULL) {
        func_01ffec34(res->renderObj);
        res->renderObj = NULL;
    }
    if (res->modelFile != NULL && !res->shared) {
        func_02016aa8(res->modelFile);
        res->modelFile = NULL;
    }
    for (i = 0; i < 2; i++) {
        if (res->texFiles[i] != NULL && !res->shared) {
            func_02016aa8(res->texFiles[i]);
            res->texFiles[i] = NULL;
        }
    }
    for (i = 0; i < 6; i++) {
        if (obj->tracks[i].slot >= 0) {
            func_02025450(obj->tracks[i].slot);
            obj->tracks[i].slot = -1;
            obj->tracks[i].active = FALSE;
        }
    }
    obj->active = FALSE;
    return TRUE;
}

static inline void Model_SetPos(UnkStruct_02026ac8_Model *model, s32 x, s32 y, s32 z) {
    model->pos.x = x;
    model->pos.y = y;
    model->pos.z = z;
}

// The ROM computes the angles in the order y, z, x, and arguments are evaluated from the last
// one: so the parameters go x, z, y.
static inline void Model_SetRot(UnkStruct_02026ac8_Model *model, u16 x, u16 z, u16 y) {
    model->rot[0] = x;
    model->rot[1] = y;
    model->rot[2] = z;
}

// Copies the object's state to its render object: position plus offset, rotation, scale,
// polygon id, alpha, animation frame and the drawing flags.
BOOL func_02028798(UnkStruct_02026ac8 *obj) {
    UnkStruct_02026ac8_ModelRes *res = &obj->u.model.res;
    UnkStruct_02121a1c *pool = GetObj3dPool();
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
            if (func_020278ac(obj)) {
                alpha = 0;
            }
        } else if (func_020278ac(func_02024b48(func_02024b28(), 3, other))) {
            alpha = 0;
        }
    }
    if (alpha != 31) {
        res->renderObj->alpha = alpha;
        res->renderObj->translucent = TRUE;
    } else {
        res->renderObj->translucent = FALSE;
    }
    now = func_02025228();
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
// sets kinds 6 and 1, modes 1 and 2 set kind 5.
BOOL func_02028a70(UnkStruct_02026ac8 *obj, u32 mode, u32 arg2, s32 frame) {
    UnkStruct_02026ac8_ModelRes *res = &obj->u.model.res;
    UnkStruct_02026ac8_Model *model = res->renderObj;
    s32 flag = arg2 & 1;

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
BOOL func_02028b94(UnkStruct_02026ac8 *obj, s32 index, s32 flags, UnkStruct_0202817c_Desc *desc) {
    UnkStruct_02026ac8_ModelRes *res = &obj->u.model.res;
    char path[64];
    u8 arc[0x68];
    void *file;

    index = (s8)index; // both the caller and this function narrow it
    if (index >= 0 && res->texFiles[index] != NULL) {
        func_02016aa8(res->texFiles[index]);
        res->texFiles[index] = NULL;
    }
    if (res->shared) {
        UnkStruct_02026ac8 *owner = func_02024b48(func_02024b28(), 3, res->sharedIndex);

        file = owner->u.model.res.texFiles[index];
        res->texFiles[index] = file;
    } else if (index >= 0) {
        func_020508f0(path, data_020ab5b4, desc->dir, desc->name);
        file = func_01ffa4c0(path);
        res->texFiles[index] = file;
    } else {
        file = res->modelFile;
    }
    if (!func_0207c714(arc, data_020ab628, file)) {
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
                func_020508f0(path, data_020ab650, desc->name);
                res->renderObj->unk_080 = func_01ffacdc(func_0207c7fc(path));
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

                func_020508f0(path, data_020ab678, desc->name);
                data = func_0207c7fc(path);
                if (data == NULL) {
                    func_0207c7e0(arc);
                    return FALSE;
                }
                res->renderObj->unk_088 = func_01ffad58(data);
                res->anims |= 4;
                func_01ffed94(res->renderObj, 0, 0, 1);
                func_01ffed94(res->renderObj, 1, 0, 1);
            }
        }
    }
    func_0207c7e0(arc);
    return TRUE;
}

// Releases what the model uses from file `index` (index < 0: the model file): with flags bit 0,
// renderObj->unk_080; with bit 2, renderObj->unk_088. A texture file of its own is freed too.
BOOL func_02028d24(UnkStruct_02026ac8 *obj, s32 index, s32 flags) {
    UnkStruct_02026ac8_ModelRes *res = &obj->u.model.res;
    void *file;

    index = (s8)index; // both the caller and this function narrow it

    if (res->shared) {
        UnkStruct_02026ac8 *owner = func_02024b48(func_02024b28(), 3, res->sharedIndex);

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
        func_02016aa8(res->texFiles[index]);
        res->texFiles[index] = NULL;
    }
    return TRUE;
}

// Turns light `light` (0-3) of the object on or off; light < 0: all of them.
BOOL func_02028dc4(UnkStruct_02026ac8 *obj, s32 light, BOOL on) {
    if (light < 0) {
        obj->lightMask = on ? 0xF : 0;
    } else if (on) {
        obj->lightMask |= 1 << light;
    } else {
        obj->lightMask &= ~(1 << light);
    }
    return TRUE;
}

BOOL func_02028e34(UnkStruct_02026ac8 *obj, s32 bit, BOOL on) {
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

BOOL func_02028e78(UnkStruct_02026ac8 *obj, s32 bit, BOOL on) {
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
BOOL func_02028ebc(s32 *counts) {
    UnkStruct_02121a1c *pool = GetObj3dPool();
    s32 start = 0;
    s32 i;

    for (i = 0; i < 3; i++) {
        pool->polygonIds[i].start = start;
        pool->polygonIds[i].count = counts[i];
        start += pool->polygonIds[i].count;
        if (i == 0 && func_0201757c()) {
            data_020b69e8 = pool->polygonIds[i].start;
            data_020b69ec = pool->polygonIds[i].count;
        }
    }
    return TRUE;
}
