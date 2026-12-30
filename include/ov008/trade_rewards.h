#ifndef OV008_TRADE_REWARDS_H
#define OV008_TRADE_REWARDS_H

#include "types.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0x6F0];
    /* 0x6F0 */ u32 seed;
} TradeMenu;

extern const s32 gTradeExcludedCids[];

u32 Trade_NextRandom(TradeMenu *menu);

#endif // OV008_TRADE_REWARDS_H
