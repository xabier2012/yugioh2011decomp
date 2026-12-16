// Game-side sound initialization and frame countdown.
#pragma thumb on

#include "sound.h"

#include "overlay.h"

// ARM library entry points used by the game. The library stays delinked.
void func_020314b8(s32 arg0);
BOOL func_02031d74(const char *directory, void *work, u32 size, s32 arg3, s32 arg4);
void func_02031da4(void);
void func_02032894(void);
void func_02033b5c(s32 cue, s32 arg1);
void func_020356ec(s32 arg0);
s32 func_020358b8(void);
void func_0203641c(s32 cue, s32 arg1, s32 arg2, s32 arg3, s32 arg4);

SoundTimer gSoundTimer = {-1, -1};
u8 gSoundWork[0x55730];

void Sound_Init(void) {
    if (func_02031d74("/sound/", gSoundWork, sizeof(gSoundWork), 10, 24)) {
        Overlay_SetThirdVBlankCallback(func_02031da4);
    }
    func_020356ec(1);
}

void Sound_Shutdown(void) {
    func_020314b8(1);
    Overlay_SetThirdVBlankCallback(NULL);
}

void Sound_Update(void) {
    func_02032894();
    if (gSoundTimer.frames > 0) {
        gSoundTimer.frames--;
    }
}

void Sound_ResetTimer(void) {
    gSoundTimer.cue = gSoundTimer.frames = -1;
}

void Sound_StartTimer(s32 frames) {
    gSoundTimer.frames = frames;
    gSoundTimer.cue = func_020358b8();
    func_0203641c(0x08F00000, 1, frames, frames, frames);
}

s32 Sound_PollTimer(void) {
    if (gSoundTimer.frames == -1) {
        return 0;
    }
    if (gSoundTimer.frames > 0) {
        return 1;
    }

    // Expiration clears only the cue. Polling again still reports completion.
    func_02033b5c(gSoundTimer.cue, 0);
    gSoundTimer.cue = -1;
    return 2;
}
