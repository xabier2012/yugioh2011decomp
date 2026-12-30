#ifndef OV029_RACE_IMPACT_H
#define OV029_RACE_IMPACT_H

#include "ov029/race.h"

BOOL func_ov029_02175644(RaceDriver *driver, RaceObject *object, VecFx32 *position);
BOOL func_ov029_02175bf0(RaceDriver *driver, RaceObject *object, VecFx32 *position);
BOOL Race_CheckType0Contact(RaceContext *context, RaceObject *object, s32 index);
BOOL Race_CheckType1Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType2Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType3Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType4Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType5Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType6Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType7Contact(RaceContext *context, RaceObject *object, s32 index);
void Race_CheckType8Contact(RaceContext *context, RaceObject *object, s32 index);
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

static inline void Race_SetPoint(VecFx32 *point, fx32 x, fx32 y, fx32 z)
{
    point->x = x;
    point->y = y;
    point->z = z;
}

static inline void Race_UpdateContactPoints(RaceDriver *driver)
{
    Race_SetPoint(&driver->position,
                  driver->contact.x - FX_Mul(driver->direction.x, driver->contactOffset),
                  driver->contact.y - FX_Mul(driver->direction.y, driver->contactOffset),
                  driver->contact.z - FX_Mul(driver->direction.z, driver->contactOffset));
    Race_SetPoint(&driver->secondPoint,
                  driver->position.x + FX_Mul(driver->direction.x, driver->secondOffset),
                  driver->position.y + FX_Mul(driver->direction.y, driver->secondOffset),
                  driver->position.z + FX_Mul(driver->direction.z, driver->secondOffset));
}

#endif // OV029_RACE_IMPACT_H
