#ifndef OV029_RACE_IMPACT_H
#define OV029_RACE_IMPACT_H

#include "ov029/race.h"

BOOL func_ov029_02175644(RaceDriver *driver, RaceObject *object, VecFx32 *position);
BOOL Race_CheckType0Contact(RaceContext *context, RaceObject *object, s32 index);
BOOL Race_CheckType1Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType2Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType4Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType5Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType6Contact(RaceContext *context, RaceObject *object, s32 index);
extern s32 gRaceTurboJetBonus[5];

void Race_CheckType9Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType10Contact(RaceContext *context, RaceObject *object, s32 index);
s32 Race_ResolveImpact(RaceDriver *driver, s32 requested, BOOL driverHit);
s32 Race_ApplyObjectImpact(RaceDriver *driver, s32 damage);
s32 Race_ApplyDriverImpact(RaceDriver *driver, s32 damage);
s32 Race_HitOtherDriver(RaceDriver *driver, RaceDriver *other);
s32 Race_ApplyDamage(RaceDriver *driver, s32 damage);
void Race_ScaleSpeed(RaceDriver *driver, s32 factor, BOOL checkCooldown);
void Race_ApplyImpact(RaceDriver *driver);

#endif // OV029_RACE_IMPACT_H
