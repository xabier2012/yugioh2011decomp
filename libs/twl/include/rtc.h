#ifndef TWL_RTC_H
#define TWL_RTC_H

// RTC fields used by the game to convert between calendar dates and day/second counts.
#include "types.h"

typedef struct {
    /* 0x0 */ u32 year;
    /* 0x4 */ u32 month;
    /* 0x8 */ u32 day;
    /* 0xC */ u32 week;
} RTCDate;

typedef struct {
    /* 0x0 */ u32 hour;
    /* 0x4 */ u32 minute;
    /* 0x8 */ u32 second;
} RTCTime;

s32 RTC_GetDate(RTCDate *date);
s32 RTC_GetDateTime(RTCDate *date, RTCTime *time);
s32 RTC_ConvertDateToDay(const RTCDate *date);
s64 RTC_ConvertDateTimeToSecond(const RTCDate *date, const RTCTime *time);
void RTC_ConvertDayToDate(RTCDate *date, s32 day);
void RTC_ConvertSecondToDateTime(RTCDate *date, RTCTime *time, s64 seconds);

#endif // TWL_RTC_H
