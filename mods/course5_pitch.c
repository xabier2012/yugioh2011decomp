// Mod-only replacement for the player's pitch multiplication on course 5.
#pragma optimize_for_size off

#include "fx.h"

// The caller adds the base pitch of 800 after this multiplication.
#define COURSE5_PITCH_RANGE 500

fx32 Race_ScaleCourse5Pitch(fx32 position, fx32 originalRange)
{
    return FX_Mul(position, COURSE5_PITCH_RANGE << 12);
}
