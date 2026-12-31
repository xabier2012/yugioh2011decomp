// Field commands 0xA00 through 0xA07 handle random choices, waits and map options.
#pragma optimize_for_size off

#include "ov031/story_commands.h"
#include "ov031/story_field.h"
#include "msl_rand.h"
#include "portrait.h"
#include "save.h"

enum {
    WAIT_DEFAULT = -1,
    DEFAULT_WAIT_TICKS = 30,
    VM_SUSPENDED = 2
};

typedef struct {
    /* 0x000 */ u8 unk_000[0x378];
    /* 0x378 */ s32 waitRequested;
    /* 0x37C */ u8 unk_37C[0x3F4 - 0x37C];
} StoryActor;

extern StoryActor data_ov031_021bd348[];
extern s32 gStoryVmStatus;

void Story_SetTimeLimit(s32 minutes, s32 seconds);
void Story_SetMapReturnVisible(u16 enabled);
void Story_SetMapParameter(s32 value);

void StoryCmd_Random(const s32 *args)
{
    Story_SetCommandResult(rand() % args[0]);
}

// Only the frame-based path replaces the sentinel in the VM argument buffer.
void StoryCmd_Wait(s32 *args)
{
    if (!Story_GetWaitMode()) {
        if (args[0] == WAIT_DEFAULT) {
            args[0] = DEFAULT_WAIT_TICKS;
        }
        data_ov031_021bcb24.waitTicks = args[0];
        data_ov031_021bcb24.mode = FIELD_WAIT;
        gStoryVmStatus = VM_SUSPENDED;
    } else {
        u32 count = args[0];

        // The alternate mode spends the delay in this call without yielding.
        while (count-- != 0) {
        }
    }
}

void StoryCmd_WaitForActor(const s32 *args)
{
    StoryActor *actor = &data_ov031_021bd348[args[0]];

    if (!Story_GetWaitMode()) {
        actor->waitRequested = TRUE;
        data_ov031_021bcb24.mode = FIELD_WAIT_ACTOR;
        gStoryVmStatus = VM_SUSPENDED;
    }
}

void StoryCmd_SetProfileBit(const s32 *args)
{
    SAVE_PROFILE->scriptBits[args[0]] |= 1u << args[1];
}

void StoryCmd_SetPortraitMark(const s32 *args)
{
    SAVE_PROFILE->appearance |= PORTRAIT_MARK_FLAG;
}

void StoryCmd_SetTimeLimit(const s32 *args)
{
    Story_SetTimeLimit(args[0], args[1]);
}

void StoryCmd_SetMapReturnVisible(const s32 *args)
{
    Story_SetMapReturnVisible(args[0]);
}

void StoryCmd_SetMapParameter(const s32 *args)
{
    Story_SetMapParameter(args[0]);
}
