#ifndef OV006_PEER_REWARD_H
#define OV006_PEER_REWARD_H

#include "types.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0x2C];
    /* 0x02C */ u8 exchangeMode;
    /* 0x02D */ u8 unk_02D[0x114 - 0x2D];
    /* 0x114 */ u8 pagePressed;
    /* 0x115 */ u8 unk_115[3];
    /* 0x118 */ s32 tick;
    /* 0x11C */ u8 closing;
    /* 0x11D */ u8 saved;
    /* 0x11E */ u8 unk_11E[0xE58 - 0x11E];
    /* 0xE58 */ s32 linkFrame;
    /* 0xE5C */ u8 unk_E5C[4];
} PeerReward;

typedef struct {
    /* 0x000 */ u8 unk_000[0x1D];
    /* 0x01D */ u8 exchangeMode;
    /* 0x01E */ u8 unk_01E[2];
    /* 0x020 */ PeerReward reward;
    /* 0xE80 */ s32 state;
    /* 0xE84 */ u8 unk_E84;
    /* 0xE85 */ u8 unk_E85;
    /* 0xE86 */ u8 unk_E86[0xE90 - 0xE86];
    /* 0xE90 */ u8 finished;
    /* 0xE91 */ u8 unk_E91[3];
    /* 0xE94 */ s32 result;
} PeerRewardScene;

BOOL PeerRewardScene_Update(PeerRewardScene *scene);
void PeerRewardScene_CheckClose(PeerRewardScene *scene);
void PeerRewardScene_UpdatePage(PeerRewardScene *scene);
void PeerReward_UpdateView(PeerReward *view);
void PeerReward_UpdateDialog(PeerReward *view);

#endif // OV006_PEER_REWARD_H
