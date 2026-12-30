// Contact checks, rider placement and animation windows for race objects.
#pragma optimize_for_size off

#include "ov029/race_impact.h"

extern BOOL func_ov029_02175d34(RaceDriver *driver, RaceObject *object, VecFx32 *position);
extern s32 func_ov028_02151448(void *model, s32 index);

// Zero delegates damage and slowdown to the common dispatcher.
#define RACE_TYPE0_DAMAGE 0

static inline void UpdateFromSecondPoint(RaceDriver *driver)
{
    Race_SetPoint(&driver->position,
                  driver->secondPoint.x - FX_Mul(driver->direction.x, driver->secondOffset),
                  driver->secondPoint.y - FX_Mul(driver->direction.y, driver->secondOffset),
                  driver->secondPoint.z - FX_Mul(driver->direction.z, driver->secondOffset));
    Race_SetPoint(&driver->contact,
                  driver->position.x + FX_Mul(driver->direction.x, driver->contactOffset),
                  driver->position.y + FX_Mul(driver->direction.y, driver->contactOffset),
                  driver->position.z + FX_Mul(driver->direction.z, driver->contactOffset));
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
        Race_UpdateContactPoints(driver);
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
        Race_UpdateContactPoints(driver);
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

#define RACE_TYPE3_INNER_DAMAGE 10
#define RACE_TYPE3_OUTER_DAMAGE 8
#define RACE_TYPE3_OUTER_FRAME  30

#if RACE_TYPE3_INNER_DAMAGE < 1 || RACE_TYPE3_INNER_DAMAGE > 0x7FFFFFFF
#error RACE_TYPE3_INNER_DAMAGE must fit in a positive signed word
#endif
#if RACE_TYPE3_OUTER_DAMAGE < 1 || RACE_TYPE3_OUTER_DAMAGE > 0x7FFFFFFF
#error RACE_TYPE3_OUTER_DAMAGE must fit in a positive signed word
#endif
#if RACE_TYPE3_OUTER_FRAME < 0 || RACE_TYPE3_OUTER_FRAME > 0x7FFFF
#error RACE_TYPE3_OUTER_FRAME must fit in a nonnegative fixed-point frame
#endif

void Race_CheckType3Contact(RaceContext *context, RaceObject *object, s32 index)
{
    RaceDriver *driver = context->drivers[index];
    s32 frame = func_ov028_02151448(object->model, 0);
    BOOL inner = FALSE;
    VecFx32 original = driver->contact;
    VecFx32 position;

    func_ov029_02175644(driver, object, &driver->contact);
    if (!func_ov029_02175bf0(driver, object, NULL)) {
        return;
    }
    object->shape.radius = 30 * 4096;
    inner = func_ov029_02175bf0(driver, object, &position);
    object->shape.radius = 48 * 4096;
    if (inner) {
        driver->contact.x = position.x;
        driver->contact.y = position.y;
        driver->contact.z = position.z;
        ShowContact(context, object, index, driver);
        Race_UpdateContactPoints(driver);
        Race_ApplyObjectImpact(driver, RACE_TYPE3_INNER_DAMAGE);
        Race_ScaleSpeed(driver, 0xB33, FALSE);
    }
    if (frame >= RACE_TYPE3_OUTER_FRAME * 4096) {
        if (!inner) {
            Race_ApplyObjectImpact(driver, RACE_TYPE3_OUTER_DAMAGE);
            Race_ScaleSpeed(driver, 0xD9A, FALSE);
        }
        driver->events |= 0x200;
    } else if (!inner) {
        driver->contact.x = original.x;
        driver->contact.y = original.y;
        driver->contact.z = original.z;
    }
}
