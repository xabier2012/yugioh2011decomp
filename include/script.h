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

#endif // SCRIPT_H
