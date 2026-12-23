#ifndef NNSYS_G2D_H
#define NNSYS_G2D_H

#include "types.h"

typedef struct NNSG2dOamManagerInstance NNSG2dOamManagerInstance;
typedef struct NNSG2dCellDataBank NNSG2dCellDataBank;
typedef struct NNSG2dCellData NNSG2dCellData;
typedef struct NNSG2dAnimFrameData NNSG2dAnimFrameData;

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
    /* 0x30 */ const NNSG2dCellData *cell;
    /* 0x34 */ const NNSG2dCellDataBank *bank;
    /* 0x38 */ u32 unk_38;
    /* 0x3C */ u8 transform[0x1C];
} NNSG2dCellAnimation;

typedef struct {
    /* 0x00 */ u32 attr01;
    /* 0x04 */ u16 attr2;
    /* 0x06 */ u16 affineParam;
} GXOamAttr;

const NNSG2dAnimSequenceData *NNS_G2dGetAnimSequenceByIdx(const NNSG2dAnimBankData *bank, u16 index);
void NNS_G2dInitCellAnimation(NNSG2dCellAnimation *animation, const NNSG2dAnimSequenceData *sequence,
                              const NNSG2dCellDataBank *bank);
void NNS_G2dSetCellAnimationSequence(NNSG2dCellAnimation *animation, const NNSG2dAnimSequenceData *sequence);
void NNS_G2dTickCellAnimation(NNSG2dCellAnimation *animation, s32 step);
void NNS_G2dSetCellAnimationCurrentFrame(NNSG2dCellAnimation *animation, u16 frame);
u16 NNS_G2dMakeCellToOams(GXOamAttr *objects, u16 capacity, const NNSG2dCellData *cell,
                          const s32 *matrix, const s32 *position, u16 affineIndex, BOOL doubleSize);

// Copies the first three halfwords of each entry, leaving affine parameters intact.
// Returns FALSE without copying if the manager has too few entries left.
BOOL NNS_G2dEntryOamManagerOam(NNSG2dOamManagerInstance *manager, const GXOamAttr *objects,
                               s32 count);

#endif // NNSYS_G2D_H
