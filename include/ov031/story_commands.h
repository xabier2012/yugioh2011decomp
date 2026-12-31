#ifndef OV031_STORY_COMMANDS_H
#define OV031_STORY_COMMANDS_H

#include "types.h"

void Story_SetSubBg1Visible(BOOL enabled);
void Story_SetCommandResult(s32 result);

void StoryCmd_SetActorPosition(const s32 *args);
void StoryCmd_SetRandomActorPosition(const s32 *args);
void StoryCmd_GetActorX(const s32 *args);
void StoryCmd_GetActorY(const s32 *args);
void StoryCmd_GetActorZ(const s32 *args);
void StoryCmd_SetActorAngle(const s32 *args);
void StoryCmd_GetActorDegrees(const s32 *args);

void StoryCmd_SetInteractionRange(const s32 *args);
void StoryCmd_SetMarkerHeight(const s32 *args);
void StoryCmd_SetMarkerOffset(const s32 *args);

void StoryCmd_SetSubBg1Visible(const s32 *args);
void StoryCmd_GrantCard(const s32 *args);
void StoryCmd_GetCardCount(const s32 *args);
void Story_GrantCard(s32 cid, s32 count);
s32 Story_GetCardCount(s32 cid);
void StoryCmd_SetVariable(const s32 *args);
void StoryCmd_GetVariable(const s32 *args);
void StoryCmd_SetMilestone(const s32 *args);

void StoryCmd_PlayCue(const s32 *args);
void StoryCmd_StopCueGroup(const s32 *args);
void StoryCmd_StartCue(const s32 *args);
void StoryCmd_StopCue(const s32 *args);
void StoryCmd_SetCueLevel(const s32 *args);
void StoryCmd_PlayTrack(const s32 *args);
void StoryCmd_PlayTrackWithOptions(const s32 *args);
void StoryCmd_StopTrackGroup(const s32 *args);
void StoryCmd_FadeTrack(const s32 *args);
void StoryCmd_FadeTrackOver(const s32 *args);
void StoryCmd_SetTrackLevel(const s32 *args);
void StoryCmd_SetCueParameter(const s32 *args);

void StoryCmd_SetWaitMode(const s32 *args);
void StoryCmd_Random(const s32 *args);
void StoryCmd_Wait(s32 *args);
void StoryCmd_WaitForActor(const s32 *args);
void StoryCmd_SetProfileBit(const s32 *args);
void StoryCmd_SetPortraitMark(const s32 *args);
void StoryCmd_SetTimeLimit(const s32 *args);
void StoryCmd_SetMapReturnVisible(const s32 *args);
void StoryCmd_SetMapParameter(const s32 *args);

void StoryCmd_SetFieldMode13(s32 *args);
void StoryCmd_PrepareDuel(const s32 *args);
void StoryCmd_PrepareRace(const s32 *args);

void StoryCmd_RequestMode2(const s32 *args);
void StoryCmd_RequestMode3(const s32 *args);
void StoryCmd_RequestMode4(const s32 *args);
void StoryCmd_RequestMode5(const s32 *args);
void StoryCmd_RequestMode6(const s32 *args);
void StoryCmd_RequestMode7(const s32 *args);
void StoryCmd_OpenTrade(const s32 *args);
void StoryCmd_RequestMode10(const s32 *args);
void StoryCmd_RequestCredits(const s32 *args);
void StoryCmd_RequestMode12(const s32 *args);
void StoryCmd_RequestMode13(const s32 *args);

extern const s32 gStoryExcludedCids[];
void StoryCmd_DrawPackCard(const s32 *args);

#endif // OV031_STORY_COMMANDS_H
