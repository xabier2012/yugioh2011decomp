// Signed story variables and packed story and profile flags.
#pragma thumb on

#include "save.h"

#define STORY_FLAG_BASE 10000
#define PROFILE_FLAG_BASE 20000
#define IS_STORY_FLAG(id) ((id) >= STORY_FLAG_BASE && (id) < STORY_FLAG_BASE + SAVE_STORY_FLAG_COUNT)
#define IS_PROFILE_FLAG(id) ((id) >= PROFILE_FLAG_BASE && (id) < PROFILE_FLAG_BASE + SAVE_PROFILE_FLAG_COUNT)

// Called during profile initialization. The European build returns immediately.
void Save_InitVariables(void) {
}

void Save_SetVariable(s32 id, s32 value) {
    s8 *flags;
    s32 count, base, bit;

    if (IS_STORY_FLAG(id)) {
        flags = SAVE_STORY->flags;
        count = SAVE_STORY_FLAG_COUNT;
        base = STORY_FLAG_BASE;
    } else if (IS_PROFILE_FLAG(id)) {
        flags = SAVE_PROFILE->variableFlags;
        count = SAVE_PROFILE_FLAG_COUNT;
        base = PROFILE_FLAG_BASE;
    }

    if (IS_STORY_FLAG(id) || IS_PROFILE_FLAG(id)) {
        bit = id - base;
        if (bit < 0 || bit >= count || (u32)value > 1) {
            return;
        }
        if (value) {
            flags[bit >> 3] |= (s8)(1 << (bit & 7));
        } else {
            flags[bit >> 3] &= (s8)~(1 << (bit & 7));
        }
    } else if (id >= 0 && id < SAVE_VARIABLE_COUNT && value >= -32767 && value <= 32767) {
        SAVE_STORY->variables[id] = value;
    }
}

s16 Save_GetVariable(s32 id) {
    s8 *flags;
    s32 count, base, bit;

    if (IS_STORY_FLAG(id)) {
        flags = SAVE_STORY->flags;
        count = SAVE_STORY_FLAG_COUNT;
        base = STORY_FLAG_BASE;
    } else if (IS_PROFILE_FLAG(id)) {
        flags = SAVE_PROFILE->variableFlags;
        count = SAVE_PROFILE_FLAG_COUNT;
        base = PROFILE_FLAG_BASE;
    }

    if (IS_STORY_FLAG(id) || IS_PROFILE_FLAG(id)) {
        bit = id - base;
        if (bit >= 0 && bit < count) {
            return (flags[bit >> 3] >> (bit & 7)) & 1;
        }
    } else if (id >= 0 && id < SAVE_VARIABLE_COUNT) {
        return SAVE_STORY->variables[id];
    }
    return 0;
}
