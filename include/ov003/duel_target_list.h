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

#define DUEL_TARGET_CAPACITY 300

typedef struct {
    u16 side : 1;
    u16 zone : 5;
    u16 rank : 9;
    u16 blocked : 1;
} DuelTargetMark;

extern DuelTargetMark gDuelTargetMarks[DUEL_TARGET_CAPACITY];

typedef BOOL DuelTargetPredicate(s32 side, s32 zone, s32 index, s32 sourceCid,
                                 const DuelTargetRow *row, const void *context);
DuelTargetPredicate Duel_MatchesTargetArchetype;
s32 Duel_CollectGraveyardTargets(s32 side, s32 cid, DuelTargetPredicate *predicate, const void *context,
                                 u32 mask, u32 flags);
DuelTargetCallback Duel_ListGraveyardTargets;
DuelTargetCallback Duel_ListGraveyardArchetype;
DuelTargetCallback Duel_ListBanishableTargets;
DuelTargetCallback Duel_ListBanishableArchetype;

enum {
    DUEL_CONTROL_AI = 1,
    DUEL_CONTROL_REPLAY = 4
};

extern s32 gDuelControlModes[];
extern DuelTargetListHeader gDuelTargetList;
extern const DuelTargetRule gDuelTargetRules[1389];

void Duel_ShowSelectionPrompt(s32 side, s32 message);
void Duel_RequestTargetSelection(s32 side, s32 kind, s32 cid, s32 argument);
const DuelTargetRow *Duel_GetSelectedTarget(void);
s32 Duel_GetSelectedTargetZone(void);
const DuelTargetRow *Duel_GetTargetRow(s32 index);
const DuelTargetRow *Duel_GetTargetByRank(s32 rank);
BOOL Duel_PollEffectSummon(void);
void Duel_StartSummon(void);
void Duel_StartReceivedSummon(void);
void Duel_RequestTargetSummonPosition(s32 side, const DuelTargetRow *row, s32 faceUp, s32 position, u32 flags);
void Duel_RequestTargetSummon(s32 side, const DuelTargetRow *row, s32 faceUp, u32 flags);
s32 Duel_GetTargetZone(s32 index);
s32 Duel_GetTargetSide(s32 index);
s32 Duel_GetTargetCount(void);
s32 Duel_GetTargetSelectionLimit(void);
void Duel_SetTargetIndex(s32 index);
BOOL Duel_IsTargetBlocked(s32 index);
void Duel_SetTargetBlocked(s32 index, BOOL blocked);
void Duel_SetTargetRank(s32 index, s32 rank);
s32 Duel_GetTargetRank(s32 index);
void Duel_DispatchTargetList(s32 side, s32 cid, s32 argument, s32 index);
s32 Duel_BuildTargetList(s32 side, s32 cid, s32 argument);
s32 Duel_CountListTargets(s32 side, s32 cid, s32 argument);

#endif // OV003_DUEL_TARGET_LIST_H
