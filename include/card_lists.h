#ifndef CARD_LISTS_H
#define CARD_LISTS_H

#include "types.h"

// card_lists.c: what the game knows about a card beyond its CARD_Prop.bin record. Most of it is
// kept in tables of card ids (cids) sorted in ascending order.

// The Speed Spells are cids 0xD49-0xE0F, with Speed World in the middle. Their table starts with
// the ones above Speed World; the ones below it follow, as if their cids were 200 higher.
#define SPEED_SPELL_CID_FIRST 0xD49
#define SPEED_SPELL_CID_END 0xE10
#define SPEED_SPELL_TABLE_CID_FIRST 0xDAD
#define SPEED_SPELL_LOW_CID_SHIFT 200
#define SPEED_SPELL_COUNT 0x9E

typedef struct {
    /* 0x0 */ s8 unk_0;      // 0-5; Speed Counters it needs or removes? (not checked)
    /* 0x1 */ s8 unk_1;      // 0-8; same doubt
    /* 0x2 */ s16 sourceCid; // the Spell Card it is the Speed Spell version of, or 0
} SpeedSpellRecord; // size 0x4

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
s32 func_02023188(s32 cid);
s32 Card_GetSpecialSummonKind(s32 cid);
s32 Card_GetExtraDeckSummonKind(s32 cid);
BOOL Card_IsSpecialSummonOnly(s32 cid);
BOOL Card_CanBeNormalSummoned(s32 cid);
BOOL Card_IsSynchroOrExtraDeckKind4(s32 cid);
BOOL func_02023354(s32 cid);
BOOL Card_IsTrapMonster(s32 cid);
BOOL func_02023388(s32 cid);
BOOL Card_CanBeSpecialSummoned(s32 cid);
BOOL func_02023410(s32 cid);
s32 Card_GetSpellSpeed(s32 cid);
s32 Card_GetTurnCount(s32 cid);
s32 Card_GetSpellCounterLimit(s32 cid);
BOOL func_0202351c(s32 cid);
BOOL func_0202352c(s32 cid);
BOOL func_0202353c(s32 cid);
BOOL func_0202354c(s32 cid);
BOOL func_02023574(s32 cid);
BOOL func_02023584(s32 cid);
BOOL Card_IsFusionSubstitute(s32 cid);
BOOL func_020235a4(s32 cid);
BOOL func_020235c0(s32 cid);
BOOL func_020235d0(s32 cid);
BOOL func_020235e0(s32 cid);
BOOL func_020235f0(s32 cid);
s32 func_02023600(s32 cid);
s32 Card_GetAssaultModeCounterpart(s32 cid);
BOOL func_02023640(s32 cid);
BOOL func_02023650(s32 cid);
BOOL func_02023660(s32 cid);
BOOL Card_IsRitualDjinn(s32 cid);
const SpeedSpellRecord *Card_GetSpeedSpellRecord(s32 cid);
s32 Card_GetSpeedSpellUnk0(s32 cid);
s32 Card_GetSpeedSpellUnk1(s32 cid);
s32 Card_GetSpeedSpellSourceCid(s32 cid);
s32 Card_GetSpeedSpellCid(s32 cid);

#endif // CARD_LISTS_H
