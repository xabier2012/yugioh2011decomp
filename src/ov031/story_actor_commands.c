// Script commands 0x308 through 0x30D and 0x340 place actors and control facing.
#pragma optimize_for_size off

#include <string.h>
#include "ov031/story_actor.h"
#include "ov031/story_commands.h"
#include "msl_rand.h"
#include "save.h"

#define FIELD_UNIT 0x1000

// Move the actor by the shop entrance eight units toward the player.
#define BIK01_MOVE_ACTOR_3 0

// Reach the same actor from the entrance without moving either character.
#define BIK01_EXTEND_ACTOR_3 0

// Turn actor 3 in bik01 from a quarter turn to a half turn.
#define BIK01_TURN_ACTOR_3 0

void StoryCmd_SetActorPosition(const s32 *args)
{
    fx32 x = args[1];

#if BIK01_MOVE_ACTOR_3 || BIK01_EXTEND_ACTOR_3
    if (args[0] == 3 && x == -20 * FIELD_UNIT && args[2] == 0 && args[3] == 40 * FIELD_UNIT &&
        strcmp(SAVE_STORY->path, "data/bik01.ws") == 0) {
#if BIK01_MOVE_ACTOR_3
        x = -12 * FIELD_UNIT;
#endif
#if BIK01_EXTEND_ACTOR_3
        StoryActor_SetInteractionRange(args[0], 21 * FIELD_UNIT);
#endif
    }
#endif
    StoryActor_SetPosition(args[0], x, args[2], args[3]);
    StoryActor_SetDestination(args[0], StoryActor_GetPosition(args[0], NULL));
}

// A fixed axis still consumes a draw. The linked ARM helper _s32_div_f
// leaves a zero remainder for a zero divisor. ISO C does not guarantee it.
static inline s32 RandomOffset(s32 span)
{
    s32 draw = rand();

#ifndef __MWERKS__
    if (span == 0) {
        return 0;
    }
#endif
    return draw % span;
}

// Command 0x340 truncates each span separately from its origin.
void StoryCmd_SetRandomActorPosition(const s32 *args)
{
    s32 dx = (args[4] - args[1]) / FIELD_UNIT;
    s32 dy = (args[5] - args[2]) / FIELD_UNIT;
    s32 dz = (args[6] - args[3]) / FIELD_UNIT;
    s32 x = args[1] / FIELD_UNIT;
    s32 y = args[2] / FIELD_UNIT;
    s32 z = args[3] / FIELD_UNIT;

    x += RandomOffset(dx);
    y += RandomOffset(dy);
    z += RandomOffset(dz);
    StoryActor_SetPosition(args[0], x * FIELD_UNIT, y * FIELD_UNIT, z * FIELD_UNIT);
    StoryActor_SetDestination(args[0], StoryActor_GetPosition(args[0], NULL));
}

void StoryCmd_GetActorX(const s32 *args)
{
    Story_SetCommandResult(StoryActor_GetPosition(args[0], NULL)->x);
}

void StoryCmd_GetActorY(const s32 *args)
{
    Story_SetCommandResult(StoryActor_GetPosition(args[0], NULL)->y);
}

void StoryCmd_GetActorZ(const s32 *args)
{
    Story_SetCommandResult(StoryActor_GetPosition(args[0], NULL)->z);
}

void StoryCmd_SetActorAngle(const s32 *args)
{
    u16 angle = (u16)args[2];

#if BIK01_TURN_ACTOR_3
    if (args[0] == 3 && angle == 0x4000 && strcmp(SAVE_STORY->path, "data/bik01.ws") == 0) {
        angle = 0x8000;
    }
#endif
    StoryActor_SetAngle(args[0], angle);
}

void StoryCmd_GetActorDegrees(const s32 *args)
{
    Story_SetCommandResult((u16)(StoryActor_GetAngle(args[0]) * 360 / 0x10000));
}
