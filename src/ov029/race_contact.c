// Contact windows for type 2 race objects.
#pragma optimize_for_size off

#include "ov029/race_impact.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0x3D0];
    /* 0x3D0 */ void *model;
} RaceObject;

extern s32 func_ov028_02151448(void *model, s32 index);
extern BOOL func_ov029_02175644(RaceDriver *driver, RaceObject *object, s32 *position);

enum {
    TYPE2_CONTACT_EVENT = 0x400,
    TYPE2_SPEED_FACTOR = 0x99A,
};

#define RACE_TYPE2_DAMAGE 10

void Race_CheckType2Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    s32 frame = func_ov028_02151448(object->model, 0);
    s32 position[3];

    if (frame >= 0 && frame <= 39 * 4096) {
        return;
    }
    if (frame >= 90 * 4096 && frame <= 129 * 4096) {
        return;
    }
    if (func_ov029_02175644(driver, object, position)) {
        Race_ApplyObjectImpact(driver, RACE_TYPE2_DAMAGE);
        Race_ScaleSpeed(driver, TYPE2_SPEED_FACTOR, FALSE);
        driver->events |= TYPE2_CONTACT_EVENT;
    }
}
