// Field mode 5 counts down once per update before returning to the script.
#pragma optimize_for_size off

#include "ov031/story_field.h"

void Story_UpdateWait(void)
{
    if (data_ov031_021bcb24.waitHold <= 0) {
        data_ov031_021bcb24.waitTicks--;
    }
    if (data_ov031_021bcb24.waitTicks <= 0) {
        data_ov031_021bcb24.mode = FIELD_RUNNING;
    }
}
