#pragma optimize_for_size off

#include "ov029/race.h"
#include "touch.h"
#include "variables.h"

#define RACE_AUTO_ACCELERATE 0

// Total cost on updates that read driver zero's controls, including the native tick.
#define RACE_PLAYER_START_BOOST_COST 1

#if RACE_PLAYER_START_BOOST_COST < 1 || RACE_PLAYER_START_BOOST_COST > 0x7FFFFFFF
#error RACE_PLAYER_START_BOOST_COST must be a positive signed 32-bit value
#endif

extern s32 data_ov029_0217ded4;
u16 func_ov029_02172abc(RaceContext *context, s32 index);

void Race_UpdateOpponentKeys(RaceContext *context, s32 index)
{
    RaceDriver *driver = context->drivers[index];

    if (!driver->flags.bits.unk_9) {
        driver->keys = func_ov029_02172abc(context, index);
    }
}

void Race_ReadOpponentKeys(RaceContext *context, s32 index)
{
    RaceDriver *driver = context->drivers[index];

    driver->keys = 0;
    if (driver->unk_570 == 0 && data_ov029_0217ded4 != 5) {
        Race_UpdateOpponentKeys(context, index);
    }
}

void Race_ReadPlayerKeys(RaceContext *context, s32 index)
{
    u16 keys = data_ov028_0215b928.held;

#if RACE_AUTO_ACCELERATE
    if (!(keys & KEY_B)) {
        keys |= KEY_A;
    }
#endif
    context->drivers[index]->keys = keys;

#if RACE_PLAYER_START_BOOST_COST > 1
    // Leave the last tick to the race update so it also clears the speed lines.
    if (index == 0) {
        RaceDriver *driver = context->drivers[index];

        if (driver->startBoost > RACE_PLAYER_START_BOOST_COST) {
            driver->startBoost -= RACE_PLAYER_START_BOOST_COST - 1;
        } else if (driver->startBoost > 1) {
            driver->startBoost = 1;
        }
    }
#endif
}
