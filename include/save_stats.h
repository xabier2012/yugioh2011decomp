#ifndef SAVE_STATS_H
#define SAVE_STATS_H

#include "types.h"
#include "deck.h"

// Computed counters have their own fields. Higher ids index a halfword table.
enum SaveStat {
    STAT_PLAY_SECONDS,
    STAT_REMAINDER,
    STAT_RESULT_2,
    STAT_RESULT_3,
    STAT_RESULT_4,
    STAT_RATE_5,
    STAT_RATE_6,
    STAT_RESULT_7,
    STAT_RESULT_8,
    STAT_RESULT_9,
    STAT_RESULT_10,
    STAT_RESULT_11,
    STAT_TOTAL_13,
    STAT_RATE_13,
    STAT_TOTAL_15,
    STAT_RATE_15,
    STAT_MAX_OF_TWO,
    FIRST_STORED_COUNTER,
    STAT_BEST_46 = 46,
    STAT_BEST_47,
    STAT_BEST_48,
    STAT_BEST_49,
    STAT_BEST_50,
};

void Save_SetProfileByte(s32 index, u8 value);
u8 Save_GetProfileByte(s32 index);
void Save_InitProfileBytes(s32 mode);
s32 Save_GetStat(s32 index);
void Save_SetStat(s32 index, s32 value);
void Save_AddStat(s32 index, s32 offset);
void Save_SetBestStat(s32 index, s32 value);
void Save_MarkStat(s32 index);
void Save_SetProfileMode(u32 value);
u32 Save_GetProfileMode(void);
NamedDeck *Save_GetModeDeck(void);
NamedDeck *Save_GetMode0Deck(void);
NamedDeck *Save_GetMode1Deck(void);
BOOL Save_HasModeFlag(void);

#endif // SAVE_STATS_H
