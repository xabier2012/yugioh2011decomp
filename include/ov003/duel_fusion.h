#ifndef OV003_DUEL_FUSION_H
#define OV003_DUEL_FUSION_H

#include "types.h"

// Each row starts with the fusion CID. Zero in the last slot means one fewer material.
extern const s16 gDuelFusionLong[5][6];
extern const s16 gDuelFusionShort[161][4];

s32 Duel_GetFusionMaterialCount(s32 cid);
BOOL Duel_IsVariableMaterialFusion(void);
// Use a zero-based index below the material count.
s32 Duel_GetFusionMaterial(s32 cid, s32 index);
// The caller supplies space for all matching rows.
s32 Duel_ListFusionsForMaterial(s32 material, s32 *out);

#endif // OV003_DUEL_FUSION_H
