#ifndef OV003_DUEL_RANDOM_H
#define OV003_DUEL_RANDOM_H

#include "types.h"

u32 Duel_NextRandom(void);
// Even a bound of zero or one advances the seed.
u32 Duel_RandomBelow(u32 bound);

#endif // OV003_DUEL_RANDOM_H
