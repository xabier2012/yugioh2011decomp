// The selection frame and the trade confirmation advance the same state.
#include "ov008/trade_rewards.h"

#include "card.h"

// Optional CARD_Prop record index. Zero keeps the original draw.
#define TRADE_EXTRA_EXCLUDED_INDEX 0
#if TRADE_EXTRA_EXCLUDED_INDEX < 0 || TRADE_EXTRA_EXCLUDED_INDEX >= CARD_RECORD_COUNT
#error TRADE_EXTRA_EXCLUDED_INDEX must be a card record index
#endif

// The original confirmation loop compares exactly 74 CIDs, with no terminator.
const s32 gTradeExcludedCids[] = {
    3400, 3500,
    3900, 3901, 3902, 3903, 3904, 3905, 3906, 3907, 3908, 3909,
    3910, 3911, 3912, 3913, 3914, 3915, 3916, 3917, 3918, 3919,
    3920, 3921, 3922, 3923, 3924, 3925, 3926, 3927, 3929,
    3931, 3933, 3934, 3935, 3936, 3937, 3938, 3939,
    3940, 3941, 3942, 3943, 3944, 3945, 3946, 3947, 3948, 3949,
    3950, 3951, 3952, 3953, 3954, 3955, 3956, 3957, 3958, 3959,
    3960, 3961, 3962, 3963, 3964, 3965, 3966, 3967, 3969,
    3970, 3971, 3972, 3973, 3974, 3975,
};

typedef char TradeExclusionCountCheck[ARRAY_COUNT(gTradeExcludedCids) == 74 ? 1 : -1];

u32 Trade_NextRandom(TradeMenu *menu)
{
    u32 value;

    menu->seed = menu->seed * 0x343FD + 0x269EC3;
    value = (menu->seed >> 16) & 0x7FFF;
    // The frame update ignores the result. Confirmation retries record zero.
    if (TRADE_EXTRA_EXCLUDED_INDEX && value % CARD_RECORD_COUNT == TRADE_EXTRA_EXCLUDED_INDEX) {
        return 0;
    }
    return value;
}
