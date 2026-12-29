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

typedef struct {
    /* 0x0 */ u16 side;
    /* 0x2 */ s16 kind;
    /* 0x4 */ s16 selectedIndex;
    /* 0x6 */ s16 count;
    /* 0x8 */ void *output;
} DuelTargetListHeader;

typedef struct {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 owner : 1;
    /* 0x0 */ u32 unk_0_15 : 8;
    /* 0x0 */ u32 serial : 8;
    /* 0x0 */ u32 unk_0_31 : 1;
} DuelTargetRow; // size 4

extern DuelTargetListHeader gDuelTargetList;
extern const DuelTargetRule gDuelTargetRules[1389];

const DuelTargetRow *Duel_GetTargetRow(s32 index);
s32 Duel_GetTargetZone(s32 index);
s32 Duel_GetTargetSide(s32 index);
s32 Duel_GetTargetCount(void);
s32 Duel_GetTargetSelectionLimit(void);
void Duel_SetTargetIndex(s32 index);
void Duel_SetTargetRank(s32 index, s32 rank);
void Duel_DispatchTargetList(s32 side, s32 cid, s32 argument, s32 index);
s32 Duel_BuildTargetList(s32 side, s32 cid, s32 argument);
s32 Duel_CountListTargets(s32 side, s32 cid, s32 argument);

#endif // OV003_DUEL_TARGET_LIST_H
