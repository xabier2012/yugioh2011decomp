#ifndef CARD_LISTS_H
#define CARD_LISTS_H

#include "types.h"

// card_lists.c: what the game knows about a card beyond its CARD_Prop.bin record. Most of it is
// kept in tables of card ids (cids) sorted in ascending order.

// The Speed Spell test accepts Spells between 0xD49 and 0xE0F, excluding Speed World.
// The records cover 0xDAD-0xE10 followed by 0xD49-0xD82. Some slots have no card.
#define SPEED_SPELL_CID_FIRST 0xD49
#define SPEED_SPELL_CID_END 0xE10
#define SPEED_SPELL_TABLE_CID_FIRST 0xDAD
#define SPEED_SPELL_LOW_CID_SHIFT 200
#define SPEED_SPELL_COUNT 0x9E

typedef struct {
    /* 0x0 */ s8 minimumCounters; // Speed Counters needed for activation
    /* 0x1 */ s8 counterCost;     // Speed Counters to remove
    /* 0x2 */ s16 sourceCid;      // corresponding Spell Card, or 0
} SpeedSpellRecord; // size 0x4

enum CardFlipEffectKind {
    CARD_FLIP_EFFECT_NONE,
    CARD_FLIP_EFFECT_STANDARD, // FLIP
    CARD_FLIP_EFFECT_TRIGGER   // has an effect when flipped face-up
};

s32 Card_GetFrame(s32 cid);
BOOL CardList_Contains(s32 cid, const s16 *list, s32 count);
void *CardTable_Find(s32 cid, const void *table, s32 count, s32 size);
s32 Card_GetNextSameName(s32 cid);
BOOL Card_IsInSameNameRing(s32 cid, s32 otherCid);
s32 Card_GetBaseCid(s32 cid);
s32 Card_GetArtwork(s32 cid);
s32 Card_GetArtworkCid(s32 cid, s32 artwork);
BOOL Card_IsSameName(s32 cid, s32 otherCid);
BOOL Card_IsSpell(s32 cid);
BOOL Card_IsTrap(s32 cid);
BOOL Card_IsNormalMonster(s32 cid);
BOOL Card_IsEffectMonster(s32 cid);
BOOL Card_IsFusion(s32 cid);
BOOL Card_IsSynchro(s32 cid);
BOOL Card_IsDarkSynchro(s32 cid);
BOOL Card_IsExtraDeckMonster(s32 cid);
BOOL Card_IsRitual(s32 cid);
BOOL Card_IsToken(s32 cid);
BOOL Card_IsToonMonster(s32 cid);
BOOL Card_IsSpiritMonster(s32 cid);
BOOL Card_IsUnionMonster(s32 cid);
BOOL Card_IsGeminiMonster(s32 cid);
BOOL Card_IsTuner(s32 cid);
BOOL Card_IsDarkTuner(s32 cid);
s32 Card_GetLevelUpCids(s32 cid, s32 *cids);
s32 Card_GetFlipEffectKind(s32 cid);
s32 Card_GetSpecialSummonKind(s32 cid);
s32 Card_GetExtraDeckSummonKind(s32 cid);
BOOL Card_IsSpecialSummonOnly(s32 cid);
BOOL Card_CanBeNormalSummoned(s32 cid);
BOOL Card_IsSynchroOrExtraDeckKind4(s32 cid);
BOOL Card_IsExtraDeckKind0To3(s32 cid);
BOOL Card_IsTrapMonster(s32 cid);
BOOL Card_RequiresThreeSameRaceTributes(s32 cid);
BOOL Card_CanBeSpecialSummoned(s32 cid);
BOOL func_02023410(s32 cid);
s32 Card_GetSpellSpeed(s32 cid);
s32 Card_GetTurnCount(s32 cid);
s32 Card_GetSpellCounterLimit(s32 cid);
BOOL Card_GainsSpellCountersOnSpellActivation(s32 cid);
BOOL Card_HoldsGenericCounters(s32 cid);
BOOL Card_HasSelfDiscardEffect(s32 cid);
BOOL Card_HasHandEffect(s32 cid);
BOOL Card_HasHandSummonTrigger(s32 cid);
BOOL func_02023584(s32 cid);
BOOL Card_IsFusionSubstitute(s32 cid);
BOOL Card_AllowsFusionSubstitute(s32 cid);
BOOL Card_CannotSwitchControl(s32 cid);
BOOL Card_CannotBeNegated(s32 cid);
BOOL func_020235e0(s32 cid);
BOOL Card_IsPlacedOnlyByEffect(s32 cid);
s32 Card_GetGuardianEquipCid(s32 cid);
s32 Card_GetAssaultModeCounterpart(s32 cid);
BOOL Card_CopiesEffect(s32 cid);
BOOL Card_IsEquipTrap(s32 cid);
BOOL Card_CopiesNormalTrapEffect(s32 cid);
BOOL Card_IsRitualDjinn(s32 cid);
const SpeedSpellRecord *Card_GetSpeedSpellRecord(s32 cid);
s32 Card_GetSpeedSpellMinimumCounters(s32 cid);
s32 Card_GetSpeedSpellCounterCost(s32 cid);
s32 Card_GetSpeedSpellSourceCid(s32 cid);
s32 Card_GetSpeedSpellCid(s32 cid);

#endif // CARD_LISTS_H
