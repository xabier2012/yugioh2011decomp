// Check for a cost exemption before offering an effect or paying for it.
#pragma thumb on

#include "ov003/duel_sanctity.h"
#include "ov003/duel_card_registry.h"

#include "card_lists.h"

// Set to 1 to waive the banish cost of Card of Sanctity only.
#define SANCTITY_SKIP_COST 0
#if SANCTITY_SKIP_COST != 0 && SANCTITY_SKIP_COST != 1
#error "Choose 0 or 1 for SANCTITY_SKIP_COST"
#endif

#if SANCTITY_SKIP_COST
// Cache the registered ID so the extra comparison fits the original Thumb unit.
static inline BOOL CopiesTrap(u16 instance)
{
    s32 cid = data_ov003_0229c33c[instance].cid;
    return Card_CopiesNormalTrapEffect(cid) || Card_CopiesEffect(cid);
}
#endif

BOOL Duel_SkipsActivationCost(const DuelEffectSource *source)
{
    // The effect ID can differ from the card registered for this instance.
#if SANCTITY_SKIP_COST
    if (source->event == 0x25 || source->cid == 0x1567
        || (Card_IsTrap(source->cid) && CopiesTrap(source->instance)
            && !Card_CopiesNormalTrapEffect(source->cid))) {
        return TRUE;
    }
#else
    if (source->event == 0x25) {
        return TRUE;
    }
    if (Card_IsTrap(source->cid)
        && (Card_CopiesNormalTrapEffect(data_ov003_0229c33c[source->instance].cid)
            || Card_CopiesEffect(data_ov003_0229c33c[source->instance].cid))
        && !Card_CopiesNormalTrapEffect(source->cid)) {
        return TRUE;
    }
#endif
    return FALSE;
}
