#ifndef TWL_TP_H
#define TWL_TP_H

// Touch panel calls observed in the ARM9 binary.
#include "types.h"

typedef struct {
    /* 0x00 */ s16 offsetX;
    /* 0x02 */ s16 offsetY;
    /* 0x04 */ s16 scaleX;
    /* 0x06 */ s16 scaleY;
} TPCalibrateParam;

typedef struct {
    /* 0x00 */ u16 x;
    /* 0x02 */ u16 y;
    /* 0x04 */ u16 touch;
    /* 0x06 */ u16 validity;
} TPData;

enum {
    TP_VALID = 0,
    TP_INVALID_X = 1,
    TP_INVALID_Y = 2,
    TP_INVALID_BOTH = 3
};

void TP_Init(void);
BOOL TP_GetUserInfo(TPCalibrateParam *params);
void TP_SetCalibrateParam(const TPCalibrateParam *params);
void TP_RequestSamplingAsync(void);
u32 TP_WaitRawResult(TPData *raw);
void TP_GetCalibratedPoint(TPData *point, const TPData *raw);

#endif // TWL_TP_H
