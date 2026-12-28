#ifndef NNSYS_G2D_H
#define NNSYS_G2D_H

#include "types.h"

#include <gx.h>

typedef struct NNSG2dOamManagerInstance NNSG2dOamManagerInstance;
typedef struct NNSG2dCellDataBank NNSG2dCellDataBank;
typedef struct NNSG2dAnimFrameData NNSG2dAnimFrameData;
typedef struct NNSG2dMultiCellDataBank NNSG2dMultiCellDataBank;

typedef struct {
    /* 0x00 */ u16 height;
    /* 0x02 */ u16 width;
    /* 0x04 */ u32 format;
    /* 0x08 */ u32 mapping;
    /* 0x0C */ u32 characterFormat;
    /* 0x10 */ u32 size;
    /* 0x14 */ void *pixels;
} NNSG2dCharacterData;

typedef struct {
    /* 0x00 */ u32 format;
    /* 0x04 */ BOOL extended;
    /* 0x08 */ u32 size;
    /* 0x0C */ void *colors;
} NNSG2dPaletteData;

enum {
    NNS_G2D_VRAM_TYPE_3DMAIN,
    NNS_G2D_VRAM_TYPE_2DMAIN,
    NNS_G2D_VRAM_TYPE_2DSUB,
    NNS_G2D_VRAM_TYPE_MAX
};

typedef struct {
    /* 0x00 */ u32 location[NNS_G2D_VRAM_TYPE_MAX];
    /* 0x0C */ u32 width;
    /* 0x10 */ u32 height;
    /* 0x14 */ u32 format;
    /* 0x18 */ BOOL extended;
    /* 0x1C */ u32 colorZero;
    /* 0x20 */ u32 mapping;
} NNSG2dImageProxy;

typedef struct {
    /* 0x00 */ u32 format;
    /* 0x04 */ BOOL extended;
    /* 0x08 */ u32 location[NNS_G2D_VRAM_TYPE_MAX];
} NNSG2dImagePaletteProxy;

void NNS_G2dInitImageProxy(NNSG2dImageProxy *proxy);
void NNS_G2dInitImagePaletteProxy(NNSG2dImagePaletteProxy *proxy);
void NNS_G2dSetImagePaletteLocation(NNSG2dImagePaletteProxy *proxy, s32 type, u32 offset);
void NNS_G2dLoadImage1DMapping(const NNSG2dCharacterData *data, u32 offset, s32 type, NNSG2dImageProxy *proxy);

typedef struct {
    /* 0x00 */ u16 count;
    /* 0x02 */ u16 flags;
    /* 0x04 */ const u16 (*objects)[3];
} NNSG2dCellData;

typedef struct {
    /* 0x00 */ u16 index;
    /* 0x02 */ u16 angle;
    /* 0x04 */ fx32 scaleX;
    /* 0x08 */ fx32 scaleY;
    /* 0x0C */ s16 x;
    /* 0x0E */ s16 y;
} NNSG2dAnimDataSRT;

typedef struct {
    /* 0x00 */ u16 index;
    /* 0x02 */ u16 pad;
    /* 0x04 */ s16 x;
    /* 0x06 */ s16 y;
} NNSG2dAnimDataT;

typedef struct {
    /* 0x00 */ u16 frameCount;
    /* 0x02 */ u16 loopStart;
    /* 0x04 */ u32 type;
    /* 0x08 */ u32 playMode;
    /* 0x0C */ NNSG2dAnimFrameData *frames;
} NNSG2dAnimSequenceData;

typedef struct {
    /* 0x00 */ u16 count;
    /* 0x02 */ u16 frameCount;
    /* 0x04 */ NNSG2dAnimSequenceData *sequences;
} NNSG2dAnimBankData; // prefix

typedef struct {
    /* 0x00 */ const NNSG2dAnimFrameData *frame;
    /* 0x04 */ const NNSG2dAnimFrameData *activeFrame;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ BOOL active;
    /* 0x10 */ s32 frameTime;
    /* 0x14 */ s32 speed;
    /* 0x18 */ u32 unk_18;
    /* 0x1C */ const NNSG2dAnimSequenceData *sequence;
    /* 0x20 */ u8 unk_20[0x10];
} NNSG2dAnimController;

typedef struct {
    /* 0x00 */ u32 unk_00[7];
} NNSG2dCellTransform;

typedef struct {
    /* 0x00 */ NNSG2dAnimController controller;
    /* 0x30 */ const NNSG2dCellData *cell;
    /* 0x34 */ const NNSG2dCellDataBank *bank;
    /* 0x38 */ u32 unk_38;
    /* 0x3C */ NNSG2dCellTransform transform;
} NNSG2dCellAnimation;

BOOL NNS_G2dGetUnpackedCellBank(void *file, NNSG2dCellDataBank **out);
BOOL NNS_G2dGetUnpackedAnimBank(void *file, NNSG2dAnimBankData **out);
BOOL NNS_G2dGetUnpackedMultiCellBank(void *file, NNSG2dMultiCellDataBank **out);
BOOL NNS_G2dGetUnpackedMCAnimBank(void *file, NNSG2dAnimBankData **out);
BOOL NNS_G2dGetUnpackedCharacterData(void *file, NNSG2dCharacterData **out);
BOOL NNS_G2dGetUnpackedPaletteData(void *file, NNSG2dPaletteData **out);

const void *NNS_G2dGetAnimCtrlCurrentElement(const NNSG2dCellAnimation *animation);
void NNS_G2dInitSRTControl(void *transform, int type);

const NNSG2dAnimSequenceData *NNS_G2dGetAnimSequenceByIdx(const NNSG2dAnimBankData *bank, u16 index);
void NNS_G2dInitCellAnimation(NNSG2dCellAnimation *animation, const NNSG2dAnimSequenceData *sequence,
                              const NNSG2dCellDataBank *bank);
void NNS_G2dSetCellAnimationSequence(NNSG2dCellAnimation *animation, const NNSG2dAnimSequenceData *sequence);
void NNS_G2dTickCellAnimation(NNSG2dCellAnimation *animation, s32 step);
void NNS_G2dSetCellAnimationCurrentFrame(NNSG2dCellAnimation *animation, u16 frame);
u16 NNS_G2dMakeCellToOams(GXOamAttr *objects, u16 capacity, const NNSG2dCellData *cell,
                          const MtxFx22 *matrix, const fx32 *position, u16 affineIndex, BOOL doubleSize);

// Copies the first three halfwords of each entry, leaving affine parameters intact.
// Returns FALSE without copying if the manager has too few entries left.
BOOL NNS_G2dEntryOamManagerOam(NNSG2dOamManagerInstance *manager, const GXOamAttr *objects,
                               s32 count);

// The default sprite setter copies 60 bytes. The panel sets only byte 11.
typedef struct {
    /* 0x00 */ u8 unk_00[11];
    /* 0x0B */ u8 unk_0B;
    /* 0x0C */ u32 unk_0C[12];
} NNSG2dSprite;

void NNS_G2dSetSpriteDefaultAttr(const NNSG2dSprite *sprite);
void NNS_G2dSetupSoftwareSpriteCamera(void);
// The attributes start at the width field, after the three VRAM locations.
void NNS_G2dApplyOamManagerToHWSoftEmu(NNSG2dOamManagerInstance *manager, const u32 *attrs,
                                       u32 texture, u32 palette);
void NNS_G2dResetOamManagerBuffer(NNSG2dOamManagerInstance *manager);
void NNS_G2dLoadPalette(const NNSG2dPaletteData *data, u32 offset, s32 type,
                        NNSG2dImagePaletteProxy *proxy);

#endif // NNSYS_G2D_H
