#ifndef OV005_DUEL_AI_LISTS_H
#define OV005_DUEL_AI_LISTS_H

#include "types.h"

typedef struct {
    /* 0x00 */ s16 cid;
    /* 0x02 */ s16 value;
} DuelAICardPair;

extern const s16 gDuelAIFieldDragonVotes[24];
extern const DuelAICardPair gDuelAIAttributePreferences[133];
extern const s16 gDuelAIConditionalCids[34];
extern const s16 gDuelAIExtraPriorityCids[14];
extern const s16 gDuelAISecondaryDefenseCids[26];
extern const s16 gDuelAIPrimaryDefenseCids[32];

s32 DuelAI_ResolveSpeedSpell(s16 cid);
BOOL DuelAI_CardListContains(s32 cid, const s16 *list, s32 bytes, BOOL resolve);
const DuelAICardPair *DuelAI_FindCardPair(s32 cid, const DuelAICardPair *table, s32 bytes, BOOL resolve);
u32 DuelAI_GetGraveyardRacePreference(s32 cid, BOOL resolve);
u32 DuelAI_GetFieldRacePreference(s32 cid, BOOL resolve);
s32 DuelAI_ChooseGraveyardRace(s32 side, s32 cid, u32 mask, BOOL allowNone);
s32 DuelAI_ChooseDnaRace(s32 side, s32 cid, u32 mask, BOOL allowNone);
s32 DuelAI_GetAttributePreference(s32 cid, BOOL resolve);
u32 DuelAI_RankAttributes(s32 side, s32 cid, s32 count, u32 mask, BOOL allowNone);
BOOL DuelAI_IsPrimaryDefenseCard(s32 cid);
BOOL DuelAI_IsDefenseCard(s32 cid);
BOOL DuelAI_IsExtraPriorityCard(s32 cid);
BOOL DuelAI_InConditionalList(s32 cid, BOOL resolve);
BOOL DuelAI_HasConditionalPriority(s32 cid, s32 param);

#endif // OV005_DUEL_AI_LISTS_H
