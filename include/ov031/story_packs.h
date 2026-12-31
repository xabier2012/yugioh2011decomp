#ifndef OV031_STORY_PACKS_H
#define OV031_STORY_PACKS_H

#include "types.h"

extern u32 gStoryPack35Pairs[1];
extern u32 gStoryPack31Pairs[1];
extern u32 gStoryPack36Pairs[1];
extern u32 gStoryPack37Pairs[2];
extern s32 gStoryPack25Singles[2];
extern u32 gStoryPack42Pairs[2];
extern u32 gStoryPack30Pairs[2];
extern s32 gStoryPack20Singles[3];
extern s32 gStoryPack31Singles[3];
extern s32 gStoryPack36Singles[3];
extern s32 gStoryPack35Singles[3];
extern s32 gStoryPack42Singles[5];
extern s32 gStoryPack38Singles[5];
extern s32 gStoryPack18Singles[5];
extern s32 gStoryPack28Singles[5];
extern s32 gStoryPack37Singles[5];
extern s32 gStoryPack30Singles[6];
extern s32 gStoryPack46Singles[6];
extern s32 gStoryPack12Singles[6];
extern s32 gStoryPack8Singles[7];
extern s32 gStoryPack16Singles[9];
extern s32 gStoryPack40Singles[9];

BOOL StoryPack_CheckSingles(const s32 *indices, s32 count, s32 minimum);
BOOL StoryPack_CheckPairs(const u32 *pairs, s32 count, s32 minimum);
BOOL StoryPack_HasSingleResult(s32 index);
BOOL StoryPack_HasPairResult(s32 index);
void StoryPack_AddAvailable(u32 *mask, s32 mode);

#endif // OV031_STORY_PACKS_H
