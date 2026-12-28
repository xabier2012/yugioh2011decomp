// The field interface uses the same sequence for cursor and dialogue cues.
#pragma optimize_for_size off

#include "ov031/story_caption.h"

// ARM library calls. Keep the arguments whose meanings are still unknown explicit.
s32 func_02034b80(s32 cue, s32 channel, s32 arg2, s32 arg3);
void func_02035fc0(s32 cue, s32 arg1, s32 arg2);
void func_020360f0(s32 cue, s32 arg1, s32 arg2, s32 arg3);
void func_020362e4(s32 cue, s32 arg1);
void func_02035d38_unk(s32 cue, s32 arg1, s32 arg2);

void Story_PlayCue(s32 cue)
{
    func_02034b80(cue, -1, 0, 1);
    func_02035fc0(cue, 64, 0);
    func_020360f0(cue, 0, 60, 0xFFFF);
    func_020362e4(cue, 0);
    func_02035d38_unk(cue, 127, 0);
}
