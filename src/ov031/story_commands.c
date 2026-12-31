// Field script commands for the story flag bank and its dated milestones.
#pragma optimize_for_size off

#include "ov031/story_commands.h"
#include "save.h"

// Set to FALSE to unlock Nico without dating event 266 in either script.
#define STAMP_WEST TRUE

enum {
    WEST_FLAG = 0x27E9,
    MILESTONE_FLAGS = 31,
    MILESTONE_FIRST_EVENT = 266,
    GATE_FLAG = 0x27E0,
    GATE_REWARD = 1,
    GATE_EVENT = 318,
    COUNTER = 46,
    COUNTER_GOAL = 22,
    COUNTER_EVENT = 297,
    COUNTER_REWARD = 4,
    COUNTER_REWARD_EVENT = 336,
    VARIABLE_TAG = 0x8000
};

// 0x888 also restores the blend settings when it hides the layer.
void StoryCmd_SetSubBg1Visible(const s32 *args)
{
    Story_SetSubBg1Visible(args[0] != 0);
}

// 0x900 writes directly. Only 0x901 changes the command result.
void StoryCmd_SetVariable(const s32 *args)
{
    Save_SetVariable(args[0], args[1]);
}

void StoryCmd_GetVariable(const s32 *args)
{
    Story_SetCommandResult(Save_GetVariable(args[0]));
}

// 0x902 dates a flag on its first write. The last slot is a repeatable counter.
void StoryCmd_SetMilestone(const s32 *args)
{
    // The order assigns consecutive event IDs starting at 266.
    s32 keys[] = {
        WEST_FLAG, 0x27EC, 0x27F2, 0x27FA, 0x2817, 0x281C, 0x281F, 0x2837,
        0x2840, 0x2846, 0x2860, 0x2867, 0x2868, 0x286D, 0x2870, 0x2888,
        0x288D, 0x2896, 0x289A, 0x28B0, 0x28B5, 0x28C0, 0x28C8, 0x28CB,
        0x28EF, 0x2901, 0x291A, 0x292A, 0x293A, 0x2954, GATE_FLAG, COUNTER
    };
    s32 i;

    for (i = 0; i < (s32)ARRAY_COUNT(keys); i++) {
        if (args[0] == (keys[i] & ~VARIABLE_TAG)) {
            if (i < MILESTONE_FLAGS) {
                if (!Save_GetVariable(args[0])) {
                    if (STAMP_WEST || args[0] != WEST_FLAG) {
                        SaveEvent_Update(MILESTONE_FIRST_EVENT + i);
                    }
                    if (args[0] == GATE_FLAG) {
                        SAVE_PROFILE->rewards[0] |= GATE_REWARD;
                        SaveEvent_TryAppend(GATE_EVENT);
                    }
                    Save_SetVariable(args[0], args[1]);
                }
            } else {
                Save_SetVariable(args[0], args[1]);
            }
            break;
        }
    }

    // Even an unknown key or an already set flag can trigger this award.
    if (!(SAVE_PROFILE->unk_DF & COUNTER_REWARD) && Save_GetVariable(COUNTER) >= COUNTER_GOAL) {
        SaveEvent_Update(COUNTER_EVENT);
        SAVE_PROFILE->unk_DF |= COUNTER_REWARD;
        SaveEvent_TryAppend(COUNTER_REWARD_EVENT);
    }
}
