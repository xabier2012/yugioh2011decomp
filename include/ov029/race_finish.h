#ifndef OV029_RACE_FINISH_H
#define OV029_RACE_FINISH_H

#include "types.h"

enum {
    RACE_CLEAR = -1,
    RACE_CRASH = 60,
    RACE_TIMEOUT,
    RACE_RESULT_62,
    RACE_RESULT_63,
};

BOOL Race_CheckFinish(void);

#endif // OV029_RACE_FINISH_H
