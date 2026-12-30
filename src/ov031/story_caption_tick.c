#pragma optimize_for_size off

#include "ov031/story_caption.h"

void StoryCaption_PlayTick(StoryCaption *box, BOOL unused)
{
    Story_PlayCue(0x104);
}
