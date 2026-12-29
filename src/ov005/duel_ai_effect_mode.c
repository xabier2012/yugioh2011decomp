#pragma thumb on

#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_effect.h"
#include "ov003/duel_deck_search.h"
#include "ov003/duel_fusion.h"
#include "ov003/duel_hand_search.h"
#include "card_lists.h"
#include "variables.h"

// 0 keeps the original rule. 1 waits for Future Fusion in hand.
// 2 also requires a named recipe with all its materials still in the Main Deck.
// 3 also skips recipes with a named material already in our monster zones.
#define AI_WAIT_FOR_FUTURE_FUSION 0

#if AI_WAIT_FOR_FUTURE_FUSION < 0 || AI_WAIT_FOR_FUTURE_FUSION > 3
#error AI_WAIT_FOR_FUTURE_FUSION must be between 0 and 3
#endif

enum { ZONE_HAND = 11, REINFORCEMENT_OF_THE_ARMY = 5328, FUTURE_FUSION = 6782 };

#if AI_WAIT_FOR_FUTURE_FUSION >= 2
static BOOL HasFusionMaterials(s32 side);
#endif

s32 DuelAI_EvaluateEffectMode(const DuelAICandidate *card, s32 mode, const s32 *argument)
{
    s32 value = argument ? *argument : DuelAI_GetEffectArgument(card);
    return DuelAI_RunEffectCheck(card->side ^ card->sideXor, mode, card->cid, value, 0, NULL, NULL);
}

s32 DuelAI_CheckEffectMode(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    if (AI_WAIT_FOR_FUTURE_FUSION && param == 0 && card->cid == REINFORCEMENT_OF_THE_ARMY &&
        card->zone == ZONE_HAND && Duel_FindHandName(card->side, FUTURE_FUSION) >= 0) {
#if AI_WAIT_FOR_FUTURE_FUSION >= 2
        if (HasFusionMaterials(card->side)) {
            param = 39;
        }
#else
        param = 39;
#endif
    }
    // The rule parameter selects a mode. Values below six use the default.
    if (param < 6) {
        param = 6;
    }
    return DuelAI_EvaluateEffectMode(card, param, NULL);
}

#if AI_WAIT_FOR_FUTURE_FUSION == 3
// Use the stored card name even if the monster's effects are disabled.
static BOOL HasMaterialOnField(const DuelPlayerState *player, s32 cid)
{
    s32 zone;

    for (zone = 0; zone < 5; zone++) {
        s32 monster = player->field[zone].cid;

        if (monster && Card_IsInSameNameRing(cid, monster)) {
            return TRUE;
        }
    }
    return FALSE;
}
#endif

#if AI_WAIT_FOR_FUTURE_FUSION >= 2
// Running the fusion evaluator here would overwrite the current target selection.
static BOOL HasFusionMaterials(s32 side)
{
    const DuelPlayerState *player = &gDuelState.players[side & 1];
    u32 slot;

    for (slot = 0; slot < player->extraCount; slot++) {
        s32 fusion = player->extra[slot].cid;
        s32 count = Duel_GetFusionMaterialCount(fusion);
        s32 i;

        for (i = 0; i < count; i++) {
            s32 cid = Duel_GetFusionMaterial(fusion, i);
            s32 needed = 1;
            s32 j;

            // The original tables use small numbers through 50 for material groups.
            if (cid <= 50) {
                break;
            }
#if AI_WAIT_FOR_FUTURE_FUSION == 3
            if (HasMaterialOnField(player, cid)) {
                break;
            }
#endif
            for (j = 0; j < i; j++) {
                if (Card_IsInSameNameRing(cid, Duel_GetFusionMaterial(fusion, j))) {
                    needed++;
                }
            }
            if (Duel_CountDeckName(side, cid) < needed) {
                break;
            }
        }
        if (count > 0 && i == count) {
            return TRUE;
        }
    }
    return FALSE;
}
#endif
