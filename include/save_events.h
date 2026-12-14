#ifndef SAVE_EVENTS_H
#define SAVE_EVENTS_H

#include "types.h"

// Five personal bests recorded in the profile.
enum {
    EVENT_BEST_47 = 0x226,
    EVENT_BEST_46,
    EVENT_BEST_48,
    EVENT_BEST_49,
    EVENT_BEST_50,
};

typedef struct {
    /* 0x00 */ u32 month : 4;
    /* 0x00 */ u32 day : 5;
    /* 0x00 */ u32 hour : 5;
    /* 0x00 */ u32 minute : 6;
    /* 0x00 */ u32 second : 6;
    /* 0x04 */ u32 year : 32;
} SaveTimestamp;

typedef struct {
    /* 0x00 */ u8 low;
    /* 0x01 */ u8 middle;
    /* 0x02 */ u8 high;
} EventStamp; // size 0x3

s32 Save_GetGroupPosition(void);
BOOL Save_IsMaxTimestamp(SaveTimestamp *stamp);
EventStamp SaveEvent_Today(u32 order);
EventStamp SaveEvent_AtPlayHour(u32 order, u32 hours);
EventStamp SaveEvent_OnDay(u32 order, s32 day);
s32 SaveEvent_GetOrder(EventStamp stamp);
s32 SaveEvent_GetDay(EventStamp stamp);
s32 SaveEvent_GetCategory(s32 index);
void SaveEvent_Append(s32 index);
void SaveEvent_AppendOnce(s32 index);
void SaveEvent_TryAppend(s32 index);
void SaveEvent_Update(s32 index);
void SaveEvent_PushHistoryA(u8 id, u32 result);
void SaveEvent_PushHistoryB(u8 id, u32 result);
void SaveEvent_PushHistoryC(u8 id);
void SaveEvent_SetFlagA(s32 id);
void SaveEvent_SetFlagB(s32 id);

#endif // SAVE_EVENTS_H
