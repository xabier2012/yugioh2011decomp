// Apply the queued value before refreshing the field and notifying the display.
#pragma thumb on

#include "ov003/duel_field_value.h"

#include "variables.h"

typedef struct {
    u16 command;
    u16 argument;
    u16 low;
    u16 high;
} DuelValueCommand;

typedef struct {
    u8 unk_00[0xC];
    s32 active;
} DuelCommandControl;

extern DuelValueCommand data_ov003_02299b60;
extern DuelCommandControl data_ov003_0229a360;

void func_ov003_021a04dc(void);
void func_ov003_0219c99c(s32 event, s32 arg1, s32 arg2, s32 arg3);

void Duel_ApplyFieldValue(void)
{
    s32 side = (data_ov003_02299b60.command & DUEL_COMMAND_SIDE) ? 1 : 0;
    s32 zone = data_ov003_02299b60.argument & 0xFF;
    s32 add = (data_ov003_02299b60.argument >> 8) & 0xFF;
    u32 value = data_ov003_02299b60.low | ((u32)data_ov003_02299b60.high << 16);

    if (add) {
        gDuelState.players[side & 1].field[zone].effectValue += value;
    } else {
        gDuelState.players[side & 1].field[zone].effectValue = value;
    }
    func_ov003_021a04dc();
    func_ov003_0219c99c(38, 0, 0, 0);
    data_ov003_0229a360.active = 0;
}
