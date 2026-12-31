// Field script pointer resolution. The adjacent data and code halfword readers remain delinked.
#pragma optimize_for_size off

#include "ov031/story_vm.h"

// Only pointer arguments use zero as a null sentinel.
void *StoryVm_ResolveData(s32 offset)
{
    if (offset == 0) {
        return NULL;
    }
    return gStoryVmBase.data + offset;
}
