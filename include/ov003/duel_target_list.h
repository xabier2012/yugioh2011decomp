#ifndef OV003_DUEL_TARGET_LIST_H
#define OV003_DUEL_TARGET_LIST_H

#include "types.h"

typedef struct DuelTargetRule DuelTargetRule;
typedef void DuelTargetCallback(const DuelTargetRule *rule, s32 side, s32 argument);

struct DuelTargetRule {
    /* 0x0 */ u16 cid;
    /* 0x2 */ s16 param;
    /* 0x4 */ DuelTargetCallback *callback;
    /* 0x8 */ u32 mask;
}; // size 0xC

extern const DuelTargetRule gDuelTargetRules[1389];

void Duel_DispatchTargetList(s32 side, s32 cid, s32 argument, s32 index);
s32 Duel_BuildTargetList(s32 side, s32 cid, s32 argument);
s32 Duel_CountListTargets(s32 side, s32 cid, s32 argument);

#endif // OV003_DUEL_TARGET_LIST_H
