#ifndef DUEL_SETUP_H
#define DUEL_SETUP_H

#include "types.h"

void DuelSetup_Reset(void);
void DuelSetup_InitMode0(s32 arg0, s32 arg1);
void func_02018e90(s32 arg, s32 param);
void func_02018e94(s32 arg, s32 param);
void DuelSetup_InitMode7(s32 id);
void DuelSetup_InitMode8(void);
void DuelSetup_InitMode10(void);
void DuelSetup_InitMode11(void);
void DuelSetup_InitMode12(void);
void DuelSetup_InitStoryMode8(s32 arg, s32 param);
void DuelSetup_ResetStory(void);
void DuelSetup_InitStoryMode9(s32 arg, s32 mode);

void DuelSetup_InitMode0Slots(BOOL option);
void DuelSetup_InitLinkPair(s32 slot, s32 mode, s32 selector, s32 param);
void DuelSetup_InitLinkFour(s32 slot, s32 mode, s32 selector, s32 param);
void DuelSetup_RequestLinkReturn(void);
BOOL DuelSetup_ShouldLeaveLinkDuel(void);
s32 DuelSetup_Update(void);

#endif // DUEL_SETUP_H
