#ifndef TWL_PM_H
#define TWL_PM_H

// Sleep entry and trigger mask observed in the lid handlers.
#include "types.h"

#define LID_SLEEP_TRIGGERS 12

void PM_GoSleepMode(u32 triggers, u32 keyLogic, u32 keyMask);

#endif // TWL_PM_H
