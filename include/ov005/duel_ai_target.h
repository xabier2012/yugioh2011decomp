#ifndef OV005_DUEL_AI_TARGET_H
#define OV005_DUEL_AI_TARGET_H

#include "types.h"
#include "ov005/duel_ai_effect.h"

typedef struct {
    /* 0x00 */ s16 side;
    /* 0x02 */ u16 cid;
    /* 0x04 */ u8 unk_04[4];
    /* 0x08 */ u32 flags;
    /* 0x0C */ s16 originalCid;
    /* 0x0E */ s16 referenceStat;
    /* 0x10 */ u8 unk_10[6];
    /* 0x16 */ s16 genreDamageOffset;
    /* 0x18 */ s16 attackThreshold;
    /* 0x1A */ s16 damageOffset;
    /* 0x1C */ u8 unk_1C[2];
    /* 0x1E */ s16 upperThreshold;
    /* 0x20 */ u8 unk_20[0x2C - 0x20];
} DuelAITargetWork;

typedef struct {
    /* 0x00 */ s16 stage;
    /* 0x02 */ s16 step;
    /* 0x04 */ u8 unk_04[0x204 - 4];
    /* 0x204 */ DuelAIEffectDetails details;
} DuelAIFallback;

typedef struct {
    /* 0x00 */ s16 stage;
    /* 0x02 */ s16 count;
    /* 0x04 */ s16 mode;
    /* 0x06 */ u8 unk_06[2];
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ DuelAIEffectResult result;
    /* 0x30 */ DuelAITargetWork work;
    /* 0x5C */ DuelAIFallback fallback; // Cleared on the first fallback step.
} DuelAITargetSearch;

typedef struct {
    /* 0x00 */ s16 phase;
    /* 0x02 */ s16 subphase;
    /* 0x04 */ s16 stage;
    /* 0x06 */ s16 limit;
    /* 0x08 */ s16 required;
    /* 0x0A */ s16 targetSlot;
    /* 0x0C */ s16 savedSlot;
    /* 0x0E */ s16 context;
    /* 0x10 */ DuelAITargetSearch search;
} DuelAIEffectState;

typedef struct {
    /* 0x00 */ u8 unk_00[0x0C];
    /* 0x0C */ s16 options; // The high byte holds the selected effect option.
    /* 0x0E */ u8 unk_0E[0x16 - 0x0E];
    /* 0x16 */ u16 flags;
} EffectRequest;

typedef struct {
    /* 0x00 */ u8 unk_00[0x58];
    /* 0x58 */ EffectRequest *current;
} EffectRequests;

extern EffectRequests data_ov003_022c432c;

s32 DuelAI_SelectMultipleTargets(s32 side, s32 cid, s32 argument, s32 limit, s32 retry, BOOL flexible,
                                 DuelAIEffectState *state);
s32 DuelAI_SelectOneTarget(s32 side, s32 cid, s32 argument, s32 flags, DuelAIEffectState *selection);
s32 DuelAI_SearchEffectTargets(s32 side, s32 mode, s32 cid, s32 argument, s32 retry, DuelAIEffectState *state);

s32 DuelAI_GetCopyLimit(s32 cid);
BOOL DuelAI_IsPriorityCard(s32 cid, s32 param);
s32 DuelAI_FindPriorityTarget(DuelAITargetWork *work, BOOL skipMonsters);
s32 DuelAI_FindAnyPriorityTarget(DuelAITargetWork *work);
s32 DuelAI_FindNonMonsterPriorityTarget(DuelAITargetWork *work);
BOOL DuelAI_IsTargetAvailable(DuelAITargetWork *work, s32 index);
s32 DuelAI_GetTargetCid(s32 index);
s32 DuelAI_GetTargetCidAfterFieldCheck(s32 index);
s32 DuelAI_GetTargetOwner(s32 index);
s32 DuelAI_GetTargetInstance(s32 index);
void DuelAI_GetTargetStats(s32 side, s32 index, s32 mode, s32 *attack, s32 *defense);
s32 DuelAI_StepTargetFallback(s32 side, s32 count, s32 mode, DuelAITargetWork *work, u32 param, s32 flags, DuelAIFallback *state);

#endif // OV005_DUEL_AI_TARGET_H
