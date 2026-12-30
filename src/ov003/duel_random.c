// Duel shuffles, coin tosses and AI choices share this sequence.
#pragma thumb on

#include "ov003/duel_random.h"

#include "variables.h"

__declspec(noinline) u32 Duel_NextRandom(void)
{
    gDuelState.randomSeed = gDuelState.randomSeed * 0x343FD + 0x269EC3;
    return (gDuelState.randomSeed >> 16) & 0x7FFF;
}

u32 Duel_RandomBelow(u32 bound)
{
    return (Duel_NextRandom() * bound) >> 15;
}
