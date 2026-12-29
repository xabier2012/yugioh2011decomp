#ifndef TWL_FX_H
#define TWL_FX_H

// TwlSDK fixed-point math (FX): types and functions, declared from what the binary shows
// (docs/arm9_main.md). Only the functions that decompiled code calls.

#include "types.h"

// Fixed-point numbers with 12 fractional bits: 0x1000 is 1.0.
typedef s16 fx16; // 1.3.12
typedef s32 fx32; // 1.19.12

typedef struct {
    /* 0x0 */ fx32 x;
    /* 0x4 */ fx32 y;
    /* 0x8 */ fx32 z;
} VecFx32;

typedef struct {
    /* 0x0 */ fx16 x;
    /* 0x2 */ fx16 y;
    /* 0x4 */ fx16 z;
} VecFx16;

typedef struct {
    /* 0x00 */ fx32 m[2][2];
} MtxFx22;

typedef struct {
    /* 0x00 */ fx32 m[3][3];
} MtxFx33; // size 0x24

// Rows 0-2 rotate and scale, row 3 translates.
typedef struct {
    /* 0x00 */ fx32 m[4][3];
} MtxFx43; // size 0x30

fx32 FX_Div(fx32 numerator, fx32 denominator);
fx32 FX_Inv(fx32 value);
fx32 FX_Mul(fx32 value, fx32 factor);
void MTX_ScaleApply22(const MtxFx22 *source, MtxFx22 *out, fx32 x, fx32 y);
void MTX_Concat22(const MtxFx22 *left, const MtxFx22 *right, MtxFx22 *out);

// Rotation matrices around one axis, from the sine and the cosine of the angle.
void MTX_RotX33_(MtxFx33 *mtx, fx32 sin, fx32 cos);
void MTX_RotY33_(MtxFx33 *mtx, fx32 sin, fx32 cos);
void MTX_RotZ33_(MtxFx33 *mtx, fx32 sin, fx32 cos);

// `dest` gets `src` scaled to length 1.0 (hardware divider and square root).
void VEC_Fx16Normalize(const VecFx16 *src, VecFx16 *dest);

#endif // TWL_FX_H
