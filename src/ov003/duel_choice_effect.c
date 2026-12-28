// Shared effect callback. Some choices store a value alongside the target.
#pragma thumb on

#include "ov003/duel_choice_effect.h"

#include "variables.h"

s32 Duel_ResolveChoiceEffect(DuelEffectSource *source, const void *context)
{
    s32 value = 0;

    switch (source->cid) {
    case 0x0E05: // Speed Spell - Tune Up 123
        value = (gDuelSelectionResult.coinBits + 1) / 2;
        break;
    case 0x0E02: // Speed Spell - Battle Tuned
    case 0x1E3E: // Battle Tuned
        value = source->choices[2];
        break;
    case 0x2204: // Genex Ally Chemistrer
    case 0x232D: // Beast Rising
    case 0x246D: // Symphonic Warrior Drumss
    case 0x246E: // Symphonic Warrior Piaano
        value = source->choices[1];
        break;
    case 0x2329: // Scrap Rage also queues a kind 2 effect.
        Duel_QueueChoiceEffects(source, 2, 0, FALSE);
        break;
    }
    Duel_QueueChoiceEffects(source, 3, value, FALSE);
    return 0;
}
