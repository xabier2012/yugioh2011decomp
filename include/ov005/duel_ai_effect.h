#ifndef OV005_DUEL_AI_EFFECT_H
#define OV005_DUEL_AI_EFFECT_H

#include "ov003/duel_last_turn.h"

typedef struct {
    /* 0x00 */ u16 zonePlusOne : 3;
    /* 0x00 */ u16 unk_00 : 6;
    /* 0x00 */ u16 marked : 1;
    /* 0x00 */ u16 unk_01 : 2;
    /* 0x00 */ u16 status : 4;
} DuelAIPlanEntry;

// Optional snapshots copied out after the final step.
typedef struct {
    u32 unk_00[0x24 / 4];
} DuelAIEffectResult;

typedef struct {
    /* 0x00 */ s16 ownDeck : 8;
               s16 otherDeck : 8;
    /* 0x02 */ u16 ownCount : 3;
               u16 otherCount : 3;
               u16 ownGroup : 3;
               u16 otherGroup : 3;
               u16 unk_02 : 3;
               u16 priority : 1;
    /* 0x04 */ u16 flags;
    /* 0x06 */ u16 followUpCid;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ s32 value;
    /* 0x10 */ s16 ownLP;
    /* 0x12 */ s16 otherLP;
    /* 0x14 */ s16 score;
    /* 0x16 */ s16 secondaryScore;
    /* 0x18 */ u8 unk_18[0xE8 - 0x18];
    /* 0xE8 */ DuelAIPlanEntry entries[10];
} DuelAIEffectDetails;

s32 DuelAI_ChoosePreliminaryOption(DuelEffectSource *source, u32 mask);
s32 DuelAI_SelectEffectOption(DuelEffectSource *source, u32 mask);
s32 DuelAI_RecordEffectOption(DuelEffectSource *source, u32 mask);
s32 DuelAI_ChooseDeclaration(DuelEffectSource *source, u32 mask);
// Override only Ordeal of a Traveler. -1 shares the normal hand predictor with Ominous.
#define DUEL_AI_ORDEAL_HIDDEN_CALL (-1)
#if DUEL_AI_ORDEAL_HIDDEN_CALL < -1 || DUEL_AI_ORDEAL_HIDDEN_CALL > 2
#error DUEL_AI_ORDEAL_HIDDEN_CALL must be -1, 0, 1 or 2
#endif

s32 DuelAI_GuessHandCardType(s32 side, s32 index);
#if DUEL_AI_ORDEAL_HIDDEN_CALL >= 0
s32 DuelAI_GuessOminousType(s32 side, s32 index);
#endif
BOOL DuelAI_IsColumnOpen(const DuelEffectSource *source, s32 offset);
s32 DuelAI_FindOpenColumn(const DuelEffectSource *source);
s32 DuelAI_ChooseAlienMove(const DuelEffectSource *source, s32 cid, s32 side);
s32 DuelAI_CallOminousType(const DuelEffectSource *source, s32 cid, u32 mask);
u32 DuelAI_CompareEffectDetails(const DuelAIEffectDetails *next, const DuelAIEffectDetails *best);

s32 DuelAI_RunEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 allowRetry,
                          DuelAIEffectResult *result, DuelAIEffectDetails *details);

#endif // OV005_DUEL_AI_EFFECT_H
