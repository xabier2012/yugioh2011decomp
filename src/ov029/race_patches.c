#pragma optimize_for_size off

#include "ov029/race_impact.h"

extern BOOL func_ov029_02175ae4(RaceDriver *driver, RaceObject *object);
extern BOOL func_ov029_02175bf0(RaceDriver *driver, RaceObject *object, VecFx32 *position);

// Disable only the type 4 speed penalty. A slow road can still set the same bit.
#define RACE_TYPE4_SLOWDOWN 1

void Race_CheckType4Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    VecFx32 position = driver->contact;
    BOOL hit;

    func_ov029_02175644(driver, object, &position);
    hit = func_ov029_02175bf0(driver, object, &position);
    if (hit) {
        driver->currentContacts |= 1;
    }
    if (driver->effectTimer) {
        switch (driver->effectType) {
        case 2:
        case 3:
            return;
        }
    }
    if (hit) {
#if RACE_TYPE4_SLOWDOWN
        driver->contacts.bits.slowSurface = 1;
#endif
        driver->events |= 0x100;
        driver->unk_768 |= 0x100;
    }
}

void Race_CheckType5Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];

    if (!func_ov029_02175ae4(driver, object)) {
        return;
    }
    driver->currentContacts |= 2;
    if (driver->effectTimer) {
        switch (driver->effectType) {
        case 2:
        case 3:
            return;
        }
    }
    driver->contacts.raw |= 2;
    driver->events |= 0x100;
    driver->unk_768 |= 0x100;
}

void Race_CheckType6Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];

    if (!func_ov029_02175ae4(driver, object)) {
        return;
    }
    driver->currentContacts |= 4;
    if (driver->effectTimer) {
        switch (driver->effectType) {
        case 2:
        case 3:
            return;
        }
    }
    if (!driver->type6Timer) {
        Race_ScaleSpeed(driver, 0xD9A, FALSE);
        driver->type6Timer = 300;
    }
}
