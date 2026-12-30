// Type 7 marks the surface. Type 8 stores the transform of a damaging hit.
#pragma optimize_for_size off

#include "ov029/race_impact.h"

#define RACE_TYPE8_DAMAGE 30
// The same counter keeps the effect visible and prevents another type 8 hit.
#define RACE_TYPE8_DURATION 60

#if RACE_TYPE8_DAMAGE < 1 || RACE_TYPE8_DAMAGE > 0x7FFFFFFF
#error RACE_TYPE8_DAMAGE must fit in a positive signed word
#endif
#if RACE_TYPE8_DURATION < 1 || RACE_TYPE8_DURATION > 0x7FFFFFFF
#error RACE_TYPE8_DURATION must fit in a positive signed word
#endif

void Race_CheckType7Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    VecFx32 position = driver->contact;
    BOOL hit;

    func_ov029_02175644(driver, object, &position);
    hit = func_ov029_02175bf0(driver, object, &position);
    if (hit) {
        driver->currentContacts |= 8;
    }
    if (driver->effectTimer && (driver->effectType == 2 || driver->effectType == 3)) {
        return;
    }
    if (hit) {
        driver->contacts.raw |= 8;
        driver->events |= 0x1000;
    }
}

void Race_CheckType8Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    BOOL hit;

    func_ov029_02175644(driver, object, &driver->contact);
    hit = func_ov029_02175bf0(driver, object, &driver->contact);
    if (hit) {
        driver->currentContacts |= 16;
    }
    if (driver->effectTimer && (driver->effectType == 2 || driver->effectType == 3)) {
        return;
    }
    if (driver->type8Timer) {
        return;
    }
    if (hit) {
        Race_ScaleSpeed(driver, 0x333, FALSE);
        Race_ApplyDamage(driver, RACE_TYPE8_DAMAGE);
        Race_UpdateContactPoints(driver);
        driver->type8Position.x = driver->contact.x;
        driver->type8Position.y = driver->contact.y;
        driver->type8Position.z = driver->contact.z;
        driver->type8Rotation = driver->rotation;
        driver->type8Timer = RACE_TYPE8_DURATION;
        driver->contacts.raw |= 4;
        driver->events |= 0x80;
    }
}
