// Refresh the AI's monster record and resolve its cached battle status filter.
#pragma thumb on

#include "ov005/duel_ai_field_score.h"

void func_ov005_022cc3cc(s32 side, s32 zone, DuelAIAttacker *entry, DuelAIAttacker *dest, s32 option);
void func_ov005_022cc508(s32 side, s32 zone, DuelAIAttacker *entry, DuelAIAttacker *dest, s32 option);
s32 func_ov005_022dfba8(s32 side, s32 zone, DuelAIAttacker *entry, s32 mode, s32 arg4, s32 arg5);

__declspec(noinline) void DuelAI_RefreshBattleRecord(s32 side, s32 zone, DuelAIAttacker *entry)
{
    if (*(s16 *)data_ov003_0229deac == side) {
        func_ov005_022cc3cc(side, zone, entry, entry, 0);
    } else {
        func_ov005_022cc508(side, zone, entry, entry, 0);
    }
    entry->needsRefresh = FALSE;
}

__declspec(noinline) s32 DuelAI_GetRecordZone(const DuelAIAttacker *entry)
{
    return entry->zonePlusOne - 1;
}

#define FILTER_UNSET 7
#define FILTER_MAX 6
#define FILTER_VALUE() func_ov005_022dfba8(side, zone, entry, 0, 0, 0)

s32 DuelAI_GetBattleStatusFilter(DuelAIAttacker *entry)
{
    s32 side = entry->side;
    s32 zone = DuelAI_GetRecordZone(entry);

    if (zone < 0 || !gDuelState.players[side & 1].field[zone].cid) {
        return 0;
    }
    if (entry->needsRefresh) {
        DuelAI_RefreshBattleRecord(side, zone, entry);
    }
    if (entry->statusFilter == FILTER_UNSET) {
        // Clear the sentinel before the call. The original evaluates an uncapped value twice.
        entry->statusFilter = 0;
        entry->statusFilter = FILTER_VALUE() > FILTER_MAX ? FILTER_MAX : FILTER_VALUE();
    }
    return entry->statusFilter;
}
