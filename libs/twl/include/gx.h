#ifndef TWL_GX_H
#define TWL_GX_H

// TwlSDK graphics functions (GX, G2, G3, G3X), declared from what the binary shows
// (docs/arm9_main.md). Only the ones that decompiled code calls.

#include "fx.h"
#include "types.h"

typedef union {
    struct {
        /* 0x00 */ u32 attr01;
        /* 0x04 */ u16 attr2;
        /* 0x06 */ u16 affineParam;
    };
    struct {
        /* 0x00 */ u16 attributes[3];
        /* 0x06 */ s16 coefficient;
    };
    struct {
        /* 0x00 */ u32 y : 8;
        /* 0x00 */ u32 affineMode : 2;
        /* 0x00 */ u32 mode : 2;
        /* 0x00 */ u32 mosaic : 1;
        /* 0x00 */ u32 color256 : 1;
        /* 0x00 */ u32 shape : 2;
        /* 0x02 */ u32 x : 9;
        /* 0x02 */ u32 params : 5;
        /* 0x02 */ u32 size : 2;
        /* 0x04 */ u32 tile : 10;
        /* 0x04 */ u32 priority : 2;
        /* 0x04 */ u32 palette : 4;
        /* 0x04 */ u32 affineParam : 16;
    } fields;
} GXOamAttr;

// Set DISPSTAT bit 3 and return its previous mask.
u16 GX_VBlankIntr(BOOL enable);

// DISPCNT: display mode (bits 16-17), BG mode (bits 0-2) and whether BG0 is the 3D engine
// (bit 3). The sub screen only has a BG mode.
void GX_DispOn(void);
void GX_SetGraphicsMode(s32 dispMode, s32 bgMode, s32 bg0Is3d);
void GXS_SetGraphicsMode(s32 bgMode);

// Bank masks use one bit per VRAM bank, A through I.
#define VRAM_BANK_A (1 << 0)
#define VRAM_BANK_B (1 << 1)
#define VRAM_BANK_C (1 << 2)
#define VRAM_BANK_D (1 << 3)
#define VRAM_BANK_I (1 << 8)
#define VRAM_BANK_ALL 0x1FF

void GX_SetBankForLCDC(u32 banks);
u32 GX_DisableBankForLCDC(void);
void GX_SetBankForBG(u32 banks);
void GX_SetBankForOBJ(u32 banks);
void GX_SetBankForSubBG(u32 banks);
void GX_SetBankForSubOBJ(u32 banks);
void GX_SetBankForSubOBJExtPltt(u32 banks);

// Reset maps the selected banks back to LCDC and returns the previous mask.
u32 GX_ResetBankForBG(void);
u32 GX_ResetBankForSubBG(void);
u32 GX_ResetBankForOBJ(void);
u32 GX_ResetBankForSubOBJ(void);
u32 GX_ResetBankForBGExtPltt(void);
u32 GX_ResetBankForOBJExtPltt(void);
u32 GX_ResetBankForSubBGExtPltt(void);
u32 GX_ResetBankForSubOBJExtPltt(void);
u32 GX_ResetBankForTex(void);
u32 GX_ResetBankForTexPltt(void);
u32 GX_ResetBankForClearImage(void);

// The functions behind the per-screen calls of the SDK: the register of the screen comes
// first (MASTER_BRIGHT or BLDCNT, or their sub screen copies).
// brightness: -16 (black) to 16 (white), 0 for none.
void GXx_SetMasterBrightness_(vu16 *reg, s32 brightness);
// Alpha blending of the first target layers over the second ones (BLDCNT and BLDALPHA).
void G2x_SetBlendAlpha_(vu16 *reg, s32 targets1, s32 targets2, s32 coef1, s32 coef2);
// Set BLDCNT and BLDY without changing the alpha coefficients.
void G2x_SetBlendBrightness_(vu16 *reg, s32 planes, s32 brightness);
// Brightness change of the first target layers, with the blend settings kept (BLDCNT,
// BLDALPHA and BLDY).
void G2x_SetBlendBrightnessExt_(vu16 *reg, s32 targets1, s32 targets2, s32 coef1, s32 coef2, s32 brightness);

// Geometry commands: multiply the current matrix by `mtx` (MTX_MULT_4x3, MTX_MULT_3x3).
void G3_MultMtx43(const MtxFx43 *mtx);
void G3_MultMtx33(const MtxFx33 *mtx);

// The 3D engine: full initialization, reset at the start of a frame, and the matrix stacks.
void G3X_Init(void);
void G3X_Reset(void);
void G3X_InitMtxStack(void);
// DISP3DCNT fog bits and FOG_OFFSET.
void G3X_SetFog(BOOL enable, s32 mode, s32 shift, s32 offset);
// CLEAR_COLOR and CLEAR_DEPTH.
void G3X_SetClearColor(u16 color, s32 alpha, s32 depth, s32 polygonId, BOOL fog);
// DISP_1DOT_DEPTH.
void G3X_SetDisp1DotDepth(fx32 w);

// Screen maps and palettes use byte offsets from the selected engine's base.
void GX_LoadBGPltt(const void *src, u32 destOffset, u32 size);
void GXS_LoadBGPltt(const void *src, u32 destOffset, u32 size);
void GX_LoadOBJPltt(const void *src, u32 destOffset, u32 size);
void GXS_LoadOBJPltt(const void *src, u32 destOffset, u32 size);
void GX_LoadOBJ(const void *src, u32 destOffset, u32 size);
void GXS_LoadOBJ(const void *src, u32 destOffset, u32 size);
void GX_LoadBG0Scr(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG0Scr(const void *src, u32 destOffset, u32 size);
void GX_LoadBG1Scr(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG1Scr(const void *src, u32 destOffset, u32 size);
void GX_LoadBG2Scr(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG2Scr(const void *src, u32 destOffset, u32 size);
void GX_LoadBG3Scr(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG3Scr(const void *src, u32 destOffset, u32 size);
void GX_LoadBG0Char(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG0Char(const void *src, u32 destOffset, u32 size);
void GX_LoadBG1Char(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG1Char(const void *src, u32 destOffset, u32 size);
void GX_LoadBG2Char(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG2Char(const void *src, u32 destOffset, u32 size);
void GX_LoadBG3Char(const void *src, u32 destOffset, u32 size);
void GXS_LoadBG3Char(const void *src, u32 destOffset, u32 size);

void GX_LoadOAM(const void *src, u32 destOffset, u32 size);
void GXS_LoadOAM(const void *src, u32 destOffset, u32 size);
void GX_BeginLoadBGExtPltt(void);
void GX_LoadBGExtPltt(const void *src, u32 destOffset, u32 size);
void GX_EndLoadBGExtPltt(void);
void GXS_BeginLoadBGExtPltt(void);
void GXS_LoadBGExtPltt(const void *src, u32 destOffset, u32 size);
void GXS_EndLoadBGExtPltt(void);
void GX_BeginLoadOBJExtPltt(void);
void GX_LoadOBJExtPltt(const void *src, u32 destOffset, u32 size);
void GX_EndLoadOBJExtPltt(void);
void GX_BeginLoadTex(void);
void GX_LoadTex(const void *src, u32 destOffset, u32 size);
void GX_EndLoadTex(void);
void GX_BeginLoadTexPltt(void);
void GX_LoadTexPltt(const void *src, u32 destOffset, u32 size);
void GX_EndLoadTexPltt(void);

// Upload to the extended OBJ palettes of the sub screen (VRAM I, mapped at 0x068A0000 while
// loading): `destOffset` is a byte offset into them.
void GXS_BeginLoadOBJExtPltt(void);
void GXS_LoadOBJExtPltt(const void *src, u32 destOffset, u32 size);
void GXS_EndLoadOBJExtPltt(void);

// Current background addresses derived from DISPCNT and BGxCNT.
u16 *G2_GetBG0ScrPtr(void);
u16 *G2S_GetBG0ScrPtr(void);
u16 *G2_GetBG1ScrPtr(void);
u16 *G2S_GetBG1ScrPtr(void);
u16 *G2_GetBG2ScrPtr(void);
u16 *G2S_GetBG2ScrPtr(void);
u16 *G2_GetBG3ScrPtr(void);
u16 *G2S_GetBG3ScrPtr(void);
u8 *G2_GetBG0CharPtr(void);
u8 *G2S_GetBG0CharPtr(void);
u8 *G2_GetBG1CharPtr(void);
u8 *G2S_GetBG1CharPtr(void);
u8 *G2_GetBG2CharPtr(void);
u8 *G2S_GetBG2CharPtr(void);
u8 *G2_GetBG3CharPtr(void);
u8 *G2S_GetBG3CharPtr(void);

#endif // TWL_GX_H
