#ifndef GAME_STARTUP_H
#define GAME_STARTUP_H

#include "types.h"

void Game_EnableInterrupts(void);
void Game_DisableInterrupts(void);
void *Game_AllocCallback(s32 size);
void Game_FreeCallback(void *ptr);
BOOL DuelRecords_HasRequiredResults(void);
s32 DuelRecords_GetCurrentResult(void);
void Game_RequestPostDuelTransition(void);
void Game_Init(void);
void Game_HandleVBlank(void);
void Game_UpdateLid(void);
void Game_ProcessFrameQueues(void);
BOOL Game_RunFrame(void);
void Game_MainLoop(void);

#endif // GAME_STARTUP_H
