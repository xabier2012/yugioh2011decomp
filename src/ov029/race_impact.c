// Life loss, crash events and fixed-point speed changes in races.
#pragma optimize_for_size off

#include "ov029/race_impact.h"

// Only obstacle hits start this many driver updates of protection.
#define RACE_OBJECT_COOLDOWN 150

#if RACE_OBJECT_COOLDOWN < 1 || RACE_OBJECT_COOLDOWN > 0x7FFFFFFF
#error RACE_OBJECT_COOLDOWN must fit in a positive signed word
#endif

enum {
    IMPACT_COOLDOWN = 150,
    EVENT_BLOCKED = 4,
    EVENT_LOW_SPEED = 0x10,
    EVENT_DAMAGE = 0x20,
    EVENT_CRASH = 0x40,
    EVENT_DRIVER_HIT = 0x80,
};

static inline void LoseLife(RaceDriver *driver, s32 damage)
{
    if (!driver->flags.bits.finished && !driver->flags.bits.crash) {
        driver->life -= damage;
    }
}

static inline void Crash(RaceDriver *driver)
{
    if (!driver->crashReported) {
        driver->crashReported = TRUE;
        driver->events |= EVENT_CRASH;
    }
    driver->life = 0;
    driver->speed = 0;
    driver->steering = 0;
    driver->flags.bits.crash = 1;
}

// The effect halves life loss, but its duration uses the original request.
s32 Race_ResolveImpact(RaceDriver *driver, s32 requested, BOOL driverHit)
{
    s32 damage = requested;

    if (driver->impactCooldown) {
        return 0;
    }
    driver->impactCooldown = driverHit ? IMPACT_COOLDOWN : RACE_OBJECT_COOLDOWN;
    if (driver->effectTimer && (driver->effectType == 1 || driver->effectType == 3)) {
        damage /= 2;
    }
    LoseLife(driver, damage);
    if (driver->life <= 0) {
        Crash(driver);
    } else {
        driver->effectTimer -= requested / 3 + (requested % 3 != 0 ? 1 : 0);
        if (driver->effectTimer <= 0) {
            driver->effectTimer = 0;
            driver->unk_554 = 0;
            driver->unk_550 = 0;
            driver->flags.bits.active = FALSE;
        }
        if (!driverHit) {
            if (driver->speed <= 0xF000) {
                driver->events |= EVENT_LOW_SPEED;
            } else {
                driver->events |= EVENT_DAMAGE;
            }
        } else {
            driver->events |= EVENT_DRIVER_HIT;
        }
    }
    return damage;
}

// The common object dispatcher requests five points after a successful contact.
#define RACE_COMMON_OBJECT_DAMAGE 5

s32 Race_ApplyObjectImpact(RaceDriver *driver, s32 damage)
{
#if RACE_COMMON_OBJECT_DAMAGE != 5
    if (damage == 5) {
        damage = RACE_COMMON_OBJECT_DAMAGE;
    }
#endif
    return Race_ResolveImpact(driver, damage, FALSE);
}

s32 Race_ApplyDriverImpact(RaceDriver *driver, s32 damage)
{
    return Race_ResolveImpact(driver, damage, TRUE);
}

// Returns the requested damage even when the driver's state prevents life loss.
s32 Race_ApplyDamage(RaceDriver *driver, s32 damage)
{
    if (driver->effectTimer && (driver->effectType == 2 || driver->effectType == 3)) {
        driver->events |= EVENT_BLOCKED;
        return 0;
    }
    driver->impactCooldown = IMPACT_COOLDOWN;
    LoseLife(driver, damage);
    if (driver->life <= 0) {
        Crash(driver);
    } else {
        driver->events |= EVENT_DAMAGE;
    }
    return damage;
}

// Slow roads and type 4 patches share contact bit 0. For driver 0 alone, 4096 keeps full speed.
#define RACE_PATCH_FACTOR 3686

void Race_ScaleSpeed(RaceDriver *driver, s32 factor, BOOL checkCooldown)
{
    if (driver->speed <= 0x1000) {
        return;
    }
    if (checkCooldown && driver->impactCooldown) {
        return;
    }
#if RACE_PATCH_FACTOR != 3686
    if (!checkCooldown && factor == 3686 && driver->contacts.raw == 1
        && gRaceState.context && gRaceState.context->drivers[0] == driver) {
        factor = RACE_PATCH_FACTOR;
    }
#endif
    driver->speed = FX_Mul(driver->speed, factor);
}

void Race_ApplyImpact(RaceDriver *driver)
{
    s32 damage = 5;

    if (driver->impactCooldown) {
        return;
    }
    driver->impactCooldown = IMPACT_COOLDOWN;
    if (driver->effectTimer && (driver->effectType == 1 || driver->effectType == 3)) {
        damage /= 2;
    }
    LoseLife(driver, damage);
    if (driver->life <= 0) {
        Crash(driver);
        return;
    }
    driver->effectTimer -= 2;
    if (driver->effectTimer <= 0) {
        driver->effectTimer = 0;
        driver->unk_554 = 0;
        driver->unk_550 = 0;
        driver->flags.bits.active = FALSE;
    }
    if (driver->speed <= 0xF000) {
        driver->events |= EVENT_LOW_SPEED;
    } else {
        driver->events |= EVENT_DAMAGE;
    }
}

s32 Race_HitOtherDriver(RaceDriver *driver, RaceDriver *other)
{
    // This hit uses the object event but starts the normal driver cooldown.
    BOOL wasCoolingDown = other->impactCooldown != 0;
    s32 damage = Race_ApplyObjectImpact(other, 3);

    if (RACE_OBJECT_COOLDOWN != IMPACT_COOLDOWN && !wasCoolingDown) {
        other->impactCooldown = IMPACT_COOLDOWN;
    }
    return damage;
}
