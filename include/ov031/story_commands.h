#ifndef OV031_STORY_COMMANDS_H
#define OV031_STORY_COMMANDS_H

#include "types.h"

void Story_SetSubBg1Visible(BOOL enabled);
void Story_SetCommandResult(s32 result);

void StoryCmd_SetSubBg1Visible(const s32 *args);
void StoryCmd_SetVariable(const s32 *args);
void StoryCmd_GetVariable(const s32 *args);
void StoryCmd_SetMilestone(const s32 *args);

#endif // OV031_STORY_COMMANDS_H
