#ifndef OV029_RACE_IMPACT_H
#define OV029_RACE_IMPACT_H

#include "ov029/race.h"

s32 Race_ApplyDamage(RaceDriver *driver, s32 damage);
void Race_ScaleSpeed(RaceDriver *driver, s32 factor, BOOL checkCooldown);
void Race_ApplyImpact(RaceDriver *driver);

#endif // OV029_RACE_IMPACT_H
