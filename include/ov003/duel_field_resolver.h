#ifndef OV003_DUEL_FIELD_RESOLVER_H
#define OV003_DUEL_FIELD_RESOLVER_H

#include "types.h"

// A field slot holds the first index. A next index of zero ends the list.
typedef struct {
    /* 0x00 */ u16 source; // CID or packed side and zone, depending on kind.
    /* 0x02 */ u16 kind : 4;
    /* 0x02 */ u16 flags : 4; // Extra turn ends for kinds 1 and 2.
    /* 0x02 */ u16 unk_02 : 8;
    /* 0x04 */ u16 value;
    /* 0x06 */ u16 order;
    /* 0x08 */ u16 next;
} DuelEffectNode; // size 0xA

typedef struct {
    /* 0x00 */ u8 unk_00[4];
    /* 0x04 */ s16 race;
    /* 0x06 */ s16 attribute;
    /* 0x08 */ u8 unk_08[0x1C];
} DuelMonsterInfo; // size 0x24

extern DuelEffectNode data_ov003_0229d33c[];

#define DUEL_EFFECT_KIND_LIMIT 6
#define DUEL_EFFECT_NODE_COUNT 256

s32 Duel_FindFreeEffectNode(void);
s32 Duel_RegisterSlotEffect(s32 side, s32 slot, s32 effect, s32 source, s32 value);
s32 Duel_RegisterInstanceEffect(s32 instance, s32 effect, s32 source, s32 value);
void Duel_RemoveEffectNode(s32 index, BOOL force);
void Duel_ForceRemoveEffectNode(s32 index);
void Duel_ClearLinksFromSlot(s32 side, s32 slot);
void Duel_RemoveEffectList(s32 index);
void Duel_RemoveSlotLinks(s32 index, s32 source, BOOL all);
void Duel_ClearLinksFromKey(s32 source);
void Duel_RemoveEffectsBySource(s32 index, s32 source, BOOL all);
void Duel_RemoveEffectsByKind(s32 index, s32 source, s32 kind, BOOL all);
void Duel_RemoveEffectsByValue(s32 index, s32 source, s32 value, BOOL all);
void Duel_RemoveMatchingEffects(s32 source, s32 value);
void Duel_ClearMatchingEffectValues(s32 source, s32 value);
void Duel_ExpireTurnEffects(void);

DuelEffectNode *Duel_FindEffectByKey(s32 index, s32 key);
DuelEffectNode *Duel_FindEffectByKind(s32 index, s32 key, s32 kind);
DuelEffectNode *Duel_FindEffectByValue(s32 index, s32 key, s32 value);
BOOL Duel_IsTargetReaction(const DuelEffectNode *node, const s32 *cid);
BOOL Duel_HasFieldLink(s32 sourceSide, s32 sourceZone, s32 side, s32 zone);
s32 Duel_CountFieldLinks(s32 sourceSide, s32 sourceZone);
s32 Duel_GetFieldLinkKind(s32 side, s32 zone, s32 sourceSide, s32 sourceZone);
BOOL Duel_HasSlotEffect(s32 side, s32 slot, s32 key);
s32 Duel_GetSlotEffectIndex(s32 side, s32 slot, s32 key, s32 value);
BOOL Duel_HasSlotEffectValue(s32 side, s32 slot, s32 key, s32 value);

BOOL Duel_CheckFieldEffectMonster(s32 side, s32 zone, BOOL includeGemini);
BOOL Duel_IsFieldEffectMonster(s32 side, s32 zone);
BOOL Duel_IsFieldEffectMonsterOrGemini(s32 side, s32 zone);
BOOL Duel_HasSlotEffectKind(s32 side, s32 zone, s32 cid, s32 kind);
s32 Duel_GetFieldLevel(s32 side, s32 zone);
BOOL func_ov003_021a30ec(s32 side, s32 zone);
s32 func_ov003_021a3320(s32 side, s32 zone);
s32 func_ov003_021afbdc(s32 side, s32 zone);
s32 func_ov003_021af7a4(s32 side, s32 zone);
s32 func_ov003_021afa20(s32 side, s32 zone);
s32 func_ov003_021a0df8(s32 side, s32 zone);
BOOL func_ov003_021a1c54(s32 side, s32 zone);
void func_ov003_021b3794(s32 cid, DuelMonsterInfo *info);

#endif // OV003_DUEL_FIELD_RESOLVER_H
