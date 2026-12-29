// Dreadmaster resolves the field transfer before offering graveyard summons.
#pragma thumb on

#include "ov003/duel_effect_dispatch.h"
#include "ov003/duel_field_transfer.h"
#include "ov003/duel_target_list.h"

#include "variables.h"

#define DREADMASTER_MAX_SUMMONS 2
// 0 and 1 fix the position. The original value 2 lets the controller choose.
#define DREADMASTER_POSITION 2

#if DREADMASTER_POSITION < 0 || DREADMASTER_POSITION > 2
#error DREADMASTER_POSITION must be between 0 and 2
#endif

#if DREADMASTER_MAX_SUMMONS < 1 || DREADMASTER_MAX_SUMMONS > 5
#error DREADMASTER_MAX_SUMMONS must be between 1 and 5
#endif

enum {
    DONE = 0,
    SUMMON_NEXT = 0x7C,
    BEGIN_SUMMONS,
    SELECT_TARGETS,
    OFFER_SUMMONS,
    REMOVE_MONSTERS,
};

extern u32 func_ov003_0224aa54(DuelEffectSource *source, DuelTargetFilter filter);
extern BOOL func_ov003_021e0bc9_unk(DuelEffectSource *source, s32 side, s32 slot);
extern s32 Duel_CountAvailableMonsterZones(s32 side);
extern BOOL func_ov003_021b9ecc(s32 side);
extern BOOL func_ov003_021babb8(s32 side, s32 owner);
extern void func_ov003_0219a9b4(DuelEffectSource *source, s32 message);
extern void func_ov003_0219c430(s32 side, s32 kind, s32 cid, s32 argument);

s32 Duel_ResolveDreadmaster(DuelEffectSource *source, const void *context)
{
    s32 count;

    switch (gDuelEffectDispatch.stage) {
    case REMOVE_MONSTERS:
        Duel_QueueFieldMaskToGraveyard(source, func_ov003_0224aa54(source, func_ov003_021e0bc9_unk));
        return OFFER_SUMMONS;
    case OFFER_SUMMONS:
        if (!Duel_CountAvailableMonsterZones(source->side)) {
            return DONE;
        }
        if (!func_ov003_021b9ecc(source->side)) {
            return DONE;
        }
        if (!Duel_BuildTargetList(source->side, source->cid, 0)) {
            return DONE;
        }
        if (func_ov003_021babb8(source->side, source->side)) {
            func_ov003_0219a9b4(source, 47);
            return SELECT_TARGETS;
        }
        return DONE;
    case SELECT_TARGETS:
        if (!gDuelState.queryAnswer) {
            return DONE;
        }
        // Recheck the field after the prompt. Modes 40 to 71 allow up to 1 to 32 targets.
        count = Duel_CountAvailableMonsterZones(source->side);
        count = count < DREADMASTER_MAX_SUMMONS ? count : DREADMASTER_MAX_SUMMONS;
        func_ov003_0219c430(source->side, 39 + (count < 32 ? count : 32), source->cid, 0);
        return BEGIN_SUMMONS;
    case BEGIN_SUMMONS:
        // The effect reuses the first two choice slots as cursor and accepted count.
        source->choices[0] = 0;
        source->choices[1] = gDuelState.queryAnswer;
        Duel_BeginEffectBatch();
        return SUMMON_NEXT;
    case SUMMON_NEXT:
        if (source->choices[0] < source->choices[1]) {
            const DuelTargetRow *row = Duel_GetTargetByRank(source->choices[0] + 1);
            u32 flags = (u32)source->cid << 16;

            if (DREADMASTER_POSITION == 2) {
                Duel_RequestTargetSummon(source->side, row, 1, flags);
            } else {
                Duel_RequestTargetSummonPosition(source->side, row, 1, DREADMASTER_POSITION, flags);
            }
            source->choices[0]++;
            return SUMMON_NEXT;
        }
        Duel_EndEffectBatch();
        return DONE;
    }
    return DONE;
}
