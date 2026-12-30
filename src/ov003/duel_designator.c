// D.D. Designator reveals the opposing hand before resolving the declared name.
#pragma thumb on

#include "ov003/duel_effect_dispatch.h"

#include "card_lists.h"
#include "ov003/duel_target_list.h"
#include "variables.h"

#define DD_DESIGNATOR_KEEP_ON_MISS 0

enum {
    HIDE_HAND = 100,
    BANISH_OWN = 118,
    SELECT_OWN = 119,
    PROMPT_PENALTY = 120,
    BANISH_OTHER = 126,
    SELECT_OTHER = 127,
    REVEAL_HAND = 128,
};

extern BOOL Duel_CheckEffectRowCondition(DuelEffectSource *source, const void *context);
extern void Duel_QueueHandVisibility(s32 side, BOOL visible);
extern void Duel_QueueWait(s32 frames);
extern s32 Duel_CountHandName(s32 side, u16 cid);
extern void DuelSelection_StartOtherHand(s32 side, s32 sourceCid, s32 filter);
extern void DuelSelection_StartHandPenalty(s32 side, s32 argument);
extern void Duel_QueueBanishHandEntry(s32 side, const DuelHandEntry *card, BOOL revealed);

s32 Duel_ResolveDDDesignator(DuelEffectSource *source, const void *context)
{
    s32 cid = source->choices[0];
    s32 count;
    u32 i;

    switch (gDuelEffectDispatch.stage) {
    case REVEAL_HAND:
        if (!Duel_CheckEffectRowCondition(source, context)) {
            return 0;
        }
        Duel_QueueHandVisibility(1 - source->side, TRUE);
        Duel_QueueWait(30);
        count = Duel_CountHandName(1 - source->side, (u16)cid);
        if (count == 0) {
            return DD_DESIGNATOR_KEEP_ON_MISS ? HIDE_HAND : PROMPT_PENALTY;
        }
        if (count == 1) {
            for (i = 0; i < gDuelState.players[(1 - source->side) & 1].handCount; i++) {
                if (Card_IsInSameNameRing(gDuelState.players[(1 - source->side) & 1].hand[i].cid,
                                          cid)) {
                    gDuelSelectionResult.handIndex = i;
                }
            }
            return BANISH_OTHER;
        }
        return SELECT_OTHER;
    case SELECT_OTHER:
        DuelSelection_StartOtherHand(source->side, source->cid, cid << 1);
        return BANISH_OTHER;
    case BANISH_OTHER:
        Duel_QueueBanishHandEntry(1 - source->side,
                                  &gDuelState.players[(1 - source->side) & 1]
                                       .hand[gDuelSelectionResult.handIndex],
                                  TRUE);
        return HIDE_HAND;
    case PROMPT_PENALTY:
        Duel_ShowSelectionPrompt(source->side, 17);
        return SELECT_OWN;
    case SELECT_OWN:
        DuelSelection_StartHandPenalty(source->side, 0);
        return BANISH_OWN;
    case BANISH_OWN:
        Duel_QueueBanishHandEntry(source->side,
                                  &gDuelState.players[source->side & 1]
                                       .hand[gDuelSelectionResult.handIndex],
                                  FALSE);
        return HIDE_HAND;
    case HIDE_HAND:
        Duel_QueueHandVisibility(1 - source->side, FALSE);
        return 0;
    default:
        return 0;
    }
}
