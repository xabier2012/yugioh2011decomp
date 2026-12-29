#pragma optimize_for_size off

#include "ov029/race_impact.h"

extern BOOL func_ov029_02175ae4(RaceDriver *driver, RaceObject *object);

// Additional updates for contact boosts. Turbo Jet I to III select entries 1 to 3.
s32 gRaceTurboJetBonus[5] = {0, 180, 360, 540, 720};

void Race_CheckType9Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];

    if (func_ov029_02175ae4(driver, object)) {
        if (index == 0 && !driver->contacts.bits.type9) {
            if (driver->flags.bits.active && driver->unk_554 != 0) {
                driver->events |= 0x20000000;
            }
            if (--driver->unk_554 < 0) {
                driver->unk_554 = 0;
            }
            driver->flags.bits.active = driver->unk_550 != 0;
        }
        driver->contactBoostTimer = 180;
        driver->contactBoostTimer += gRaceTurboJetBonus[driver->turboJet];
        driver->events |= 0x2000;
        driver->events |= 2;
    } else {
        driver->contacts.bits.type9 = 0;
    }
}

void Race_CheckType10Contact(RaceContext *context, RaceObject *object, s32 index)
{
}
