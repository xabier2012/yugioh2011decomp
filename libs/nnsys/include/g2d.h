#ifndef NNSYS_G2D_H
#define NNSYS_G2D_H

#include "types.h"

typedef struct NNSG2dOamManagerInstance NNSG2dOamManagerInstance;

typedef struct {
    /* 0x00 */ u32 attr01;
    /* 0x04 */ u16 attr2;
    /* 0x06 */ u16 affineParam;
} GXOamAttr;

// Copies the first three halfwords of each entry, leaving affine parameters intact.
// Returns FALSE without copying if the manager has too few entries left.
BOOL NNS_G2dEntryOamManagerOam(NNSG2dOamManagerInstance *manager, const GXOamAttr *objects,
                               s32 count);

#endif // NNSYS_G2D_H
