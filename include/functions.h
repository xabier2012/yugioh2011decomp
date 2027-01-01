#ifndef FUNCTIONS_H
#define FUNCTIONS_H

// Game functions that no decompiled file defines yet and that more than one source file calls.
// They are declared once, here, so that every caller is compiled against the same signature:
// the build uses `-w off`, and two local prototypes that disagree would go unnoticed.
// A prototype moves to its own file's header when that file is decompiled. Library functions
// are not here: once identified, they are declared in the headers under libs/.
// Sorted by address.

#include "file.h"
#include "heap.h"
#include "ov003/duel_last_turn.h"
#include "types.h"

typedef struct KtNetAdHocContext KtNetAdHocContext;
KtNetAdHocContext *KtNetAdHoc_GetContext(void);
s32 KtNetAdHoc_WaitForIdle(KtNetAdHocContext *ctx);
s32 Link_GetMode(void);
BOOL Link_IsParent(void);
s32 Link_GetLocalPeer(void);
u16 Link_GetConnectedPeerMask(void);
void Link_SetPacketOption(u8 option);
void Link_PauseSend(BOOL paused);
BOOL func_02011b84(void);
void Buttons_Update(void);
void *func_0200cf4c(void);
void func_02051aac(void);
// The library writes a twelve-byte identity from the profile block at +0x84.
void func_0205ad48(const void *source, u32 *identity);
BOOL func_0205adb0(const void *left, const void *right);
// Loads an ARM9 overlay through the file reader at 0x02036C3C.
BOOL func_02036d28(s32 id);
void Duel_ClearMemory(void *dest, u32 size);
s32 Duel_CountBits(u32 value);
s32 Duel_CountActiveFieldCopies(s32 side, s32 cid, s32 excludedSlot);
s32 Duel_CountActiveCopiesOnBothFields(s32 cid);
s32 Duel_FindHandInstance(s32 side, u32 instance);
BOOL Duel_CanBanishFromGraveyard(s32 side, s32 owner);
BOOL Duel_IsTargetProtectedFromSource(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueCommand(u16 command, u16 argument, u16 low, u16 high);
s32 Duel_CheckFieldTargetMask(const DuelEffectSource *source, s32 side, s32 slot, u32 mask);
BOOL Duel_GetChoiceFieldTarget(DuelEffectSource *source, s32 index, s32 *target);
BOOL Duel_CheckEffectTarget(DuelEffectSource *source, s32 side, s32 slot);
u32 func_ov003_02269b00(s32 side, s32 index);

s32 func_ov005_022c5aa4(s32 side, s32 zone);
void *func_ov005_022cc958(s32 side, s32 zone);
s32 DuelAI_GetSummonPriority(s32 side, s32 cid, s32 mode);
BOOL DuelAI_BeginSimulation(s32 id);
void func_ov005_022dc58c(void);
void func_ov005_022dc680(void);

typedef struct {
    /* 0x00 */ u16 *map;
    /* 0x04 */ u8 *tiles;
} DownloadBackground;

DownloadBackground func_ov006_02154c30(s32 layer);

s32 Overlay31_RunThreeStages(void);

#endif // FUNCTIONS_H
