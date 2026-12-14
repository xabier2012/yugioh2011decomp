#ifndef SCRIPT_H
#define SCRIPT_H

// Types and functions shared by the script files: the script contexts
// (src/main/func_02024778.c), the interpreter (src/main/func_02024e34.c), the queue of
// resource loads it feeds (src/main/func_02025ab4.c) and the camera objects
// (src/main/func_02025dd4.c).

#include "types.h"

// Three fixed-point components (1.19.12: 0x1000 = 1.0).
typedef struct {
    /* 0x0 */ s32 x;
    /* 0x4 */ s32 y;
    /* 0x8 */ s32 z;
} Vec32;

// Three fixed-point components (1.3.12).
typedef struct {
    /* 0x0 */ s16 x;
    /* 0x2 */ s16 y;
    /* 0x4 */ s16 z;
} Vec16;

// A 4x3 fixed-point matrix: rows 0-2 rotate and scale, row 3 translates.
typedef struct {
    /* 0x00 */ s32 m[4][3];
} Mtx43; // size 0x30

// A value moved by script commands: three components eased towards a target over some
// frames. While a move runs, it holds a data slot with the start frame as its id.
typedef struct {
    /* 0x0 */ Vec32 value;
    /* 0xC */ s16 slot;  // -1: none
    /* 0xE */ s8 interp; // index into data_020ab39c; 1 also ends the move at 0
    /* 0xF */ u8 active : 1;
} UnkStruct_020254d0;

typedef struct {
    /* 0x00 */ u32 unk_00;
    /* 0x04 */ u32 unk_04;
    /* 0x08 */ u32 *target;
} UnkStruct_02024e34_Trigger;

// Object of type 0 (created by func_02024ec4, run by func_02024f30).
typedef struct {
    /* 0x00 */ u32 *pc;
    /* 0x04 */ s32 idleFrames;
    /* 0x08 */ s16 vars[0x20]; // variables 0x20-0x3F
    /* 0x48 */ UnkStruct_02024e34_Trigger *triggers[4];
    /* 0x58 */ u32 *returnStack[4];
} UnkStruct_02024e34_Obj; // size 0x68

typedef struct {
    /* 0x00 */ s32 id; // -1 when free
    /* 0x04 */ u32 data[3];
} UnkStruct_02024e34_Slot;

typedef struct {
    /* 0x00 */ void *handle;
    /* 0x04 */ u8 unk_04[0x08];
    /* 0x0C */ s32 unk_0C;
    /* 0x10 */ s16 unk_10;
    /* 0x12 */ u16 unk_12;
    /* 0x14 */ u16 unk_14_0 : 4;
    /* 0x14 */ u16 unk_14_4 : 1;
} UnkStruct_0211e564_RequestTarget;

// A queued load. type 0: a card or monster picture picked by the path ("/card16/1234...");
// 1, 2: a file whose handle goes to target->handle; 3: like 2, with the callback on cancel;
// 4: callbackArg is a {size at +8, data at +0xC} block uploaded to VRAM.
typedef struct {
    /* 0x00 */ s32 type;
    /* 0x04 */ char path[0x20];
    /* 0x24 */ s32 unk_24;
    /* 0x28 */ s32 unk_28;
    /* 0x2C */ UnkStruct_0211e564_RequestTarget *target;
    /* 0x30 */ void (*callback)(void *arg);
    /* 0x34 */ void *callbackArg;
    /* 0x38 */ void *handle;
} UnkStruct_0211e564_Request; // size 0x3C

typedef struct {
    /* 0x0000 */ s32 frame;
    /* 0x0004 */ u32 seed;
    /* 0x0008 */ s16 vars[0x20]; // variables 0x00-0x1F
    /* 0x0048 */ UnkStruct_02024e34_Slot slots[0x100];
    /* 0x1048 */ UnkStruct_02024e34_Obj objs[1]; // data_020ab380[0] objects (1)
    /* 0x10B0 */ s32 objCount;
    /* 0x10B4 */ u32 unk_10B4[0x80];
    /* 0x12B4 */ UnkStruct_0211e564_Request requests[0x90]; // ring buffer
    /* 0x3474 */ s16 requestTail; // next entry to fill
    /* 0x3476 */ s16 requestHead; // next entry to run
    /* 0x3478 */ Mtx43 unk_3478; // camera rotation, saved by func_020263c8
} UnkStruct_0211e564; // size 0x34A8

extern UnkStruct_0211e564 data_0211e564;

// A camera (script object type 1): a type-0 object with its own commands (0x20-0x2C, see
// func_02025fdc). It looks from pos + offset at target + offset; moves of the offset end back
// at 0. The 3D engine draws on BG0 of the main screen.
typedef struct {
    /* 0x00 */ UnkStruct_02024e34_Obj base;
    /* 0x68 */ Vec32 pos;
    /* 0x74 */ Vec32 target;
    /* 0x80 */ Vec32 up;
    /* 0x8C */ Vec32 offset;
    /* 0x98 */ UnkStruct_020254d0 tracks[3]; // moves of pos, target and offset
    /* 0xC8 */ s16 bg0Priority;
    /* 0xCA */ s16 clearAlpha;
    /* 0xCC */ u16 clearColor; // BGR555
    /* 0xCE */ u16 active : 1;
    /* 0xCE */ u16 bg0Visible : 1;
} UnkStruct_02025f78; // size 0xD0

typedef struct {
    /* 0x0 */ Vec16 dir; // normalized
    /* 0x6 */ u16 color; // BGR555
} UnkStruct_02026788_Light;

// The four 3D lights (script object type 2): a type-0 object with its own commands (0x30-0x32,
// see func_020267ec).
typedef struct {
    /* 0x00 */ UnkStruct_02024e34_Obj base;
    /* 0x68 */ UnkStruct_02026788_Light lights[4];
} UnkStruct_02026788; // size 0x88

// How a polygon object (see UnkStruct_02026ac8) is built: a list of triangles or quads with an
// optional texture, loaded by name. The scripts keep tables of these (0x2C bytes each).
typedef struct {
    /* 0x00 */ s16 primType;  // 0: triangles, 1: quads
    /* 0x02 */ s16 primCount;
    /* 0x04 */ Vec16 *vertices; // 3 or 4 per primitive
    /* 0x08 */ s16 (*texCoords)[2];
    /* 0x0C */ char *texName;    // NULL: no texture
    /* 0x10 */ u8 texFormat;
    /* 0x11 */ u8 texSizeS;
    /* 0x12 */ u8 texSizeT;
    /* 0x13 */ u8 texFlags; // bit 0: color 0 is transparent
    /* 0x14 */ s32 texAddr; // in texture VRAM
    /* 0x18 */ s32 palAddr; // in palette VRAM
    /* 0x1C */ Vec32 pos;
    /* 0x28 */ u32 unk_28;
} UnkStruct_020278d4_Desc; // size 0x2C

// How a model object is built: a model file and its animations, loaded by name.
typedef struct {
    /* 0x00 */ char *dir;  // "/monmodel/..." for the monster models
    /* 0x04 */ char *name; // of the files inside the archive: "<name>_mdlanm.bin", ...
    /* 0x08 */ Vec32 pos;
    /* 0x14 */ u32 flags;
} UnkStruct_0202817c_Desc; // size 0x18

// The loaded model of a 3D object (see func_0202817c). Only the fields the script objects use.
typedef struct {
    /* 0x000 */ u8 unk_000[0x34];
    /* 0x034 */ Vec32 pos;
    /* 0x040 */ u16 rot[3];
    /* 0x046 */ u8 unk_046[2];
    /* 0x048 */ Vec32 scale;
    /* 0x054 */ u8 unk_054[0xC];
    /* 0x060 */ u32 unk_060_0 : 1;
    /* 0x060 */ u32 busy : 1;
    /* 0x060 */ u32 unk_060_2 : 2;
    /* 0x060 */ u32 unk_060_4 : 1;
    /* 0x060 */ u32 unk_060_5 : 1;
    /* 0x060 */ u32 translucent : 1; // alpha below 31
    /* 0x060 */ u32 useLightMask : 1;
    /* 0x060 */ u32 farPlane : 1;
    /* 0x060 */ u32 unk_060_9 : 4;
    /* 0x060 */ u32 unk_060_13 : 1;
    /* 0x060 */ u32 unk_060_14 : 3;
    /* 0x060 */ u32 unk_060_17 : 1;
    /* 0x060 */ u32 lightMask : 4;
    /* 0x064 */ u16 unk_064;
    /* 0x066 */ u8 unk_066[0x16];
    /* 0x07C */ u32 alpha : 5;
    /* 0x07C */ u32 polygonId : 6;
    /* 0x07C */ u32 unk_07C_11 : 10;
    /* 0x07C */ u32 unk_07C_21 : 4;
    /* 0x07C */ u32 unk_07C_25 : 1;
    /* 0x07C */ u32 unk_07C_26 : 3;
    /* 0x07C */ u32 unk_07C_29 : 1;
    /* 0x07C */ u32 unk_07C_30 : 1;
    /* 0x080 */ void *unk_080; // from "<name>_mdlanm.bin", freed with func_01ffa630
    /* 0x084 */ u8 unk_084[4];
    /* 0x088 */ void *unk_088; // from "<name>_texanm.bin", freed with func_01ffa6f0
    /* 0x08C */ void *unk_08C;
    /* 0x090 */ void *unk_090; // from "<name>_matanm.bin"
    /* 0x094 */ void *unk_094;
    /* 0x098 */ u8 unk_098[8];
    /* 0x0A0 */ void *unk_0A0; // from "<name>_texptn.bin"
    /* 0x0A4 */ void *unk_0A4; // from "<name>_visanm.bin"
    /* 0x0A8 */ void *unk_0A8;
    /* 0x0AC */ u8 unk_0AC[0x1D8];
    /* 0x284 */ s16 unk_284;
} UnkStruct_02026ac8_Model;

// The loaded files and the render object of a model object (func_0202817c, freed by
// func_02028708).
typedef struct {
    /* 0x00 */ void *modelFile;
    /* 0x04 */ void *texFiles[2];
    /* 0x0C */ void *mdlFile; // "<name>_mdl.bin" inside the model file
    /* 0x10 */ UnkStruct_02026ac8_Model *renderObj;
    /* 0x14 */ s16 sharedIndex; // of the type-3 object whose files it uses
    /* 0x16 */ u8 shared : 1;
    /* 0x17 */ u8 anims;
} UnkStruct_02026ac8_ModelRes; // size 0x18

// A 3D object (script object type 3): a type-0 object with its own commands (0x40-0x76, see
// func_02026b40). It is either a polygon list (isPolygon) or a model.
typedef struct {
    /* 0x000 */ UnkStruct_02024e34_Obj base;
    union {
        struct {
            /* 0x068 */ UnkStruct_020278d4_Desc desc;
            /* 0x094 */ u16 diffuse; // BGR555
            /* 0x096 */ u16 ambient;
            /* 0x098 */ u16 specular;
            /* 0x09A */ u16 emission;
        } poly;
        struct {
            /* 0x068 */ UnkStruct_0202817c_Desc desc;
            /* 0x080 */ UnkStruct_02026ac8_ModelRes res;
        } model;
    } u;
    /* 0x09C */ Vec32 pos;
    /* 0x0A8 */ Vec32 rot;
    /* 0x0B4 */ Vec32 scale;
    /* 0x0C0 */ Vec32 alpha; // x only, 1.27.4
    /* 0x0CC */ Vec32 offset;
    /* 0x0D8 */ Vec32 frame; // x only, 1.27.4
    /* 0x0E4 */ UnkStruct_020254d0 tracks[6]; // moves of pos, rot, scale, alpha, offset, frame
    /* 0x144 */ u32 unk_144;
    /* 0x148 */ u32 unk_148;
    /* 0x14C */ u32 unk_14C;
    /* 0x150 */ s16 lastFrame;
    /* 0x152 */ s16 polygonIdMode; // 0: id 0; 1: next of range 1; 2: range 2 + polygonId
    /* 0x154 */ s16 polygonId;
    /* 0x156 */ s16 unk_156;
    /* 0x158 */ u16 active : 1;
    /* 0x158 */ u16 unk_158_1 : 1;
    /* 0x158 */ u16 isPolygon : 1;
    /* 0x158 */ u16 unk_158_3 : 1;
    /* 0x158 */ u16 unk_158_4 : 1;
    /* 0x158 */ u16 unk_158_5 : 1;
    /* 0x158 */ u16 unk_158_6 : 1;
    /* 0x158 */ u16 unk_158_7 : 1;
    /* 0x158 */ u16 unk_158_8 : 1;
    /* 0x158 */ u16 unk_158_9 : 1;
    /* 0x158 */ u16 useLightMask : 1;
    /* 0x158 */ u16 unk_158_11 : 1;
    /* 0x158 */ u16 texLoading : 1;
    /* 0x15A */ u16 lightMask : 4;
} UnkStruct_02026ac8; // size 0x15C

// A 2D screen effect (script object type 6): a type-0 object with its own commands (0xB0-0xBA,
// see func_02028fe4) that sets, depending on `mode`, the master brightness of both screens, a
// window of one screen, or the color blending of one screen. Values are 1.27.4 fixed point.
typedef struct {
    /* 0x00 */ UnkStruct_02024e34_Obj base;
    /* 0x68 */ Vec32 brightness; // x: main screen, y: sub screen
    /* 0x74 */ Vec32 winStart;   // x, y: left and top of the window
    /* 0x80 */ Vec32 winEnd;     // x, y: right and bottom
    /* 0x8C */ Vec32 blend;      // x, y: blend coefficients of the two targets; z: brightness
    /* 0x98 */ UnkStruct_020254d0 tracks[4]; // moves of brightness, winStart, winEnd and blend
    /* 0xD8 */ s32 mode;          // 0: none, 1: brightness, 2: window, 3: blending
    /* 0xDC */ s16 window;        // 0, 1: window 0 or 1 of the main screen; 2, 3: of the sub screen
    /* 0xDE */ u16 winInside;     // layers shown inside the window (bits 0-5)
    /* 0xE0 */ u16 winOutside;    // layers shown outside it
    /* 0xE2 */ s16 blendScreen;   // 0: main, 1: sub
    /* 0xE4 */ u16 blendTargets1; // first target layers
    /* 0xE6 */ u16 blendTargets2; // second target layers
    /* 0xE8 */ s16 blendMode;     // 0: alpha blending; 1: alpha blending with brightness
    /* 0xEA */ u16 active : 1;
    /* 0xEA */ u16 winEnabled : 1; // the window has an area
} UnkStruct_02028f7c; // size 0xEC

// One object of a script context: its type (0-6), the object and the word it was created from.
typedef struct {
    /* 0x00 */ s32 type;
    /* 0x04 */ void *obj;
    /* 0x08 */ u32 arg;
} UnkStruct_0211a79c_Entry;

// A script context: one running script and its objects.
typedef struct {
    /* 0x000 */ u32 paused : 1;
    /* 0x000 */ u32 unk_000_1 : 1;
    /* 0x004 */ u32 *script;
    /* 0x008 */ u32 requests; // 1: stop, 2: pause, 4: resume, 8: restarted
    /* 0x00C */ void (*callback)(void *arg);
    /* 0x010 */ void *callbackArg;
    /* 0x014 */ s32 entryCount;
    /* 0x018 */ UnkStruct_0211a79c_Entry entries[162];
} UnkStruct_0211a79c_Elem; // size 0x7B0

// func_02024778.c
BOOL func_02024a2c(UnkStruct_0211a79c_Elem *elem, u32 *script);
BOOL func_02024afc(u32 requests);
UnkStruct_0211a79c_Elem *func_02024b28(void);
void *func_02024b48(UnkStruct_0211a79c_Elem *elem, s32 type, s32 nth);

// func_02024e34.c
BOOL func_02024e34(s32 objCount);
BOOL func_02024e7c(void);
BOOL func_02024eb0(void);
BOOL func_02024ec0(void);
UnkStruct_02024e34_Obj *func_02024ec4(u32 *pc);
BOOL func_02024f1c(UnkStruct_02024e34_Obj *obj);
BOOL func_02024f30(UnkStruct_02024e34_Obj *obj);
BOOL func_02025250(UnkStruct_02024e34_Obj *obj, s32 index, s16 value);
s16 func_0202525c(UnkStruct_02024e34_Obj *obj, s32 index);
BOOL func_02025284(UnkStruct_02024e34_Obj *obj, s32 op, s32 dest, s32 value);
BOOL func_0202535c(UnkStruct_02024e34_Obj *obj, u8 cond, u8 index, s16 value);
s32 func_020253c4(UnkStruct_02024e34_Obj *obj, s32 kind, s32 value);
u32 func_020253f0(void);
BOOL func_02025450(s32 slot);
BOOL func_020254d0(UnkStruct_02024e34_Obj *obj, UnkStruct_020254d0 *track, Vec32 *out);
BOOL func_02025688(UnkStruct_02024e34_Obj *obj, UnkStruct_020254d0 *track, Vec32 *out);
s32 func_02025228(void);
BOOL func_02025234(s32 index, s16 value);
u32 func_02025278(s32 index);
BOOL func_0202582c(UnkStruct_0211e564_Request *request);

// func_02025ab4.c
BOOL func_02025d4c(void);
BOOL func_02025da4(Mtx43 *src);

// func_02025dd4.c
BOOL func_02025dd4(s32 count);
BOOL func_02025f24(void);
UnkStruct_02025f78 *func_02025f78(u32 arg);
BOOL func_02025fc0(UnkStruct_02025f78 *cam);
BOOL func_02025fdc(UnkStruct_02025f78 *cam);
BOOL func_020263c8(UnkStruct_02025f78 *cam);
BOOL func_020265a0(UnkStruct_02025f78 *cam, Vec32 *pos, Vec32 *target, Vec32 *up);
BOOL func_020265d8(UnkStruct_02025f78 *cam);
BOOL func_02026670(UnkStruct_02025f78 *cam);
BOOL func_020266b8(UnkStruct_02025f78 *cam);
BOOL func_02026708(UnkStruct_02025f78 *cam);

// func_02026720.c
BOOL func_02026720(s32 count);
BOOL func_02026764(void);
UnkStruct_02026788 *func_02026788(u32 arg);
BOOL func_020267d8(UnkStruct_02026788 *lights);
BOOL func_020267ec(UnkStruct_02026788 *lights);
BOOL func_0202692c(UnkStruct_02026788 *lights);
BOOL func_02026998(UnkStruct_02026788 *lights);

// func_02026a0c.c
BOOL func_02026a0c(s32 count);
BOOL func_02026a7c(void);
BOOL func_02026ab8(void);
UnkStruct_02026ac8 *func_02026ac8(u32 arg);
BOOL func_02026b14(UnkStruct_02026ac8 *obj);
BOOL func_02026b40(UnkStruct_02026ac8 *obj);
BOOL func_0202771c(UnkStruct_02026ac8 *obj);
BOOL func_020278ac(UnkStruct_02026ac8 *obj);
BOOL func_020278d4(UnkStruct_02026ac8 *obj, UnkStruct_020278d4_Desc *desc);

// func_02028f0c.c
BOOL func_02028f0c(s32 count);
BOOL func_02028f54(void);
UnkStruct_02028f7c *func_02028f7c(u32 arg);
BOOL func_02028fcc(UnkStruct_02028f7c *obj);
BOOL func_02028fe4(UnkStruct_02028f7c *obj);
BOOL func_020292b4(UnkStruct_02028f7c *obj);

#endif // SCRIPT_H
