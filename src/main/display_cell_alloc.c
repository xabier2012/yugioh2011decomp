// Allocate one cell animation per sequence in the animation bank.
#pragma thumb on

#include "display_cell.h"
#include "heap.h"

void Display_AllocCellAnimations(const NNSG2dAnimBankData *animations, const NNSG2dCellDataBank *cells,
                                NNSG2dCellAnimation **out) {
    NNSG2dCellAnimation *animation;
    s32 i;

    animation = Heap_Alloc(animations->count * sizeof(NNSG2dCellAnimation), 4, 0);
    *out = animation;
    i = 0;
    // A for loop matches too unless the file is built with -ipa file, which adds a count > 0
    // guard before it.
    while (i < animations->count) {
        NNS_G2dInitCellAnimation(animation, NNS_G2dGetAnimSequenceByIdx(animations, i), cells);
        i++;
        animation++;
    }
}
