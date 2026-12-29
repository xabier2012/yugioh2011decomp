// Contact checks, rider placement and animation windows for race objects.
#pragma optimize_for_size off

#include "ov029/race_impact.h"

extern BOOL func_ov029_02175bf0(RaceDriver *driver, RaceObject *object, VecFx32 *position);
extern BOOL func_ov029_02175d34(RaceDriver *driver, RaceObject *object, VecFx32 *position);
extern s32 func_ov028_02151448(void *model, s32 index);

// Zero delegates damage and slowdown to the common dispatcher.
#define RACE_TYPE0_DAMAGE 0

static inline void SetPoint(VecFx32 *point, fx32 x, fx32 y, fx32 z)
{
    point->x = x;
    point->y = y;
    point->z = z;
}

static inline void UpdatePoints(RaceDriver *driver)
{
    SetPoint(&driver->position,
             driver->contact.x - func_0203e15c(driver->direction.x, driver->contactOffset),
             driver->contact.y - func_0203e15c(driver->direction.y, driver->contactOffset),
             driver->contact.z - func_0203e15c(driver->direction.z, driver->contactOffset));
    SetPoint(&driver->secondPoint,
             driver->position.x + func_0203e15c(driver->direction.x, driver->secondOffset),
             driver->position.y + func_0203e15c(driver->direction.y, driver->secondOffset),
             driver->position.z + func_0203e15c(driver->direction.z, driver->secondOffset));
}

static inline void UpdateFromSecondPoint(RaceDriver *driver)
{
    SetPoint(&driver->position,
             driver->secondPoint.x - func_0203e15c(driver->direction.x, driver->secondOffset),
             driver->secondPoint.y - func_0203e15c(driver->direction.y, driver->secondOffset),
             driver->secondPoint.z - func_0203e15c(driver->direction.z, driver->secondOffset));
    SetPoint(&driver->contact,
             driver->position.x + func_0203e15c(driver->direction.x, driver->contactOffset),
             driver->position.y + func_0203e15c(driver->direction.y, driver->contactOffset),
             driver->position.z + func_0203e15c(driver->direction.z, driver->contactOffset));
}

static inline void ShowContact(RaceContext *context, RaceObject *object, s32 index, RaceDriver *driver)
{
    RaceContactTransform *transform;

    driver->contactTimer = 15;
    transform = context->display[index].contact;
    transform->position.x = driver->contact.x;
    transform->position.y = driver->contact.y;
    transform->position.z = driver->contact.z;
    context->display[index].contact->rotation = object->rotation;
}

// A true return asks the caller to handle the impact.
BOOL Race_CheckType0Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    BOOL hit;

    func_ov029_02175644(driver, object, &driver->contact);
    hit = func_ov029_02175bf0(driver, object, &driver->contact);
    if (hit) {
        ShowContact(context, object, index, driver);
        UpdatePoints(driver);
#if RACE_TYPE0_DAMAGE
        // Resolve once here, including the slowdown on hits during cooldown.
        Race_ResolveImpact(driver, RACE_TYPE0_DAMAGE, FALSE);
        Race_ScaleSpeed(driver, 0xB33, FALSE);
        return FALSE;
#endif
    }
    return hit;
}

BOOL Race_CheckType1Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    BOOL hit = FALSE;
    s32 frame = func_ov028_02151448(object->model, 0);

    if (frame >= 120 * 4096 && frame <= 239 * 4096) {
        return FALSE;
    }
    func_ov029_02175644(driver, object, &driver->contact);
    hit = func_ov029_02175bf0(driver, object, &driver->contact);
    if (hit) {
        ShowContact(context, object, index, driver);
        UpdatePoints(driver);
    } else {
        hit = func_ov029_02175d34(driver, object, &driver->secondPoint);
        if (hit) {
            ShowContact(context, object, index, driver);
            UpdateFromSecondPoint(driver);
        }
    }
    return hit;
}

enum {
    TYPE2_CONTACT_EVENT = 0x400,
    TYPE2_SPEED_FACTOR = 0x99A,
};

#define RACE_TYPE2_DAMAGE 10

void Race_CheckType2Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    s32 frame = func_ov028_02151448(object->model, 0);
    VecFx32 position;

    if (frame >= 0 && frame <= 39 * 4096) {
        return;
    }
    if (frame >= 90 * 4096 && frame <= 129 * 4096) {
        return;
    }
    if (func_ov029_02175644(driver, object, &position)) {
        Race_ApplyObjectImpact(driver, RACE_TYPE2_DAMAGE);
        Race_ScaleSpeed(driver, TYPE2_SPEED_FACTOR, FALSE);
        driver->events |= TYPE2_CONTACT_EVENT;
    }
}
