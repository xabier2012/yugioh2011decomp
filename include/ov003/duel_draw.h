#ifndef OV003_DUEL_DRAW_H
#define OV003_DUEL_DRAW_H

#include "ov003/duel_last_turn.h"

typedef struct {
    /* 0x0 */ u16 cid;
    /* 0x2 */ s16 count;
} DuelDrawCount;

#define DUEL_DRAW_COUNT_ROWS 189

extern const DuelDrawCount gDuelDrawCounts[DUEL_DRAW_COUNT_ROWS];

s32 Duel_GetLinkedEffectCid(const DuelEffectSource *source);
s32 Duel_QueueEffectDraw(s32 side, s32 count);
s32 Duel_ResolveDraw(const DuelEffectSource *source, const void *context);
s32 Duel_GetDrawCount(const DuelEffectSource *source);
BOOL Duel_CanDraw(s32 side, s32 count);
BOOL Duel_CheckDrawActivation(const DuelEffectSource *source, const void *context);
s32 Duel_ResolveDrawDiscard(DuelEffectSource *source, const void *context);
void DuelSelection_StartDiscard(s32 side, s32 count, BOOL flag1, BOOL otherSide);
void DuelSelection_StartDiscardMode2(s32 side, s32 count, BOOL flag1, BOOL flag8, BOOL otherSide);

#endif // OV003_DUEL_DRAW_H
