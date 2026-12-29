// The duel keeps one active summon and a saved request to resume afterwards.
#pragma thumb on

#include "ov003/duel_target_list.h"

typedef struct {
    /* 0x00 */ u16 controller;
    /* 0x02 */ u16 side;
    /* 0x04 */ u16 unk_04;
    /* 0x06 */ u16 faceUp;
    /* 0x08 */ u16 position;
    /* 0x0A */ u16 zone;
    /* 0x0C */ u16 instance;
    /* 0x0E */ u16 cid;
    /* 0x10 */ u16 flags;
    /* 0x12 */ u16 effectCid;
    /* 0x14 */ u8 unk_14[0xA];
    /* 0x1E */ u16 active;
    /* 0x20 */ u16 remote;
    /* 0x22 */ u16 kind;
    /* 0x24 */ u16 step;
    /* 0x26 */ u16 unk_26;
    /* 0x28 */ u16 unk_28;
    /* 0x2A */ u16 unk_2A;
    /* 0x2C */ u16 count;
    /* 0x2E */ u16 unk_2E;
    /* 0x30 */ u16 unk_30[10];
    /* 0x44 */ u16 unk_44[10];
} DuelSummonRequest; // size 0x58

extern DuelSummonRequest data_ov003_02298a28;
extern DuelSummonRequest data_ov003_02298a80;
extern u32 data_ov003_02298e58[];

extern BOOL Duel_UpdateEffectSummon(void);
extern void func_ov003_0214c1e8(void *dest, const void *src, u32 size);
extern void Duel_PackSummonRequest(void *packet, const DuelSummonRequest *request);
extern void func_ov003_0219ea84(s32 type, s32 peer, const void *packet, u32 size);

BOOL Duel_PollEffectSummon(void)
{
    if (data_ov003_02298a28.active && data_ov003_02298a28.kind == 4) {
        if (!Duel_UpdateEffectSummon()) {
            return TRUE;
        }
        data_ov003_02298a28.active = FALSE;
        if (data_ov003_02298a80.active) {
            func_ov003_0214c1e8(&data_ov003_02298a28, &data_ov003_02298a80, sizeof(DuelSummonRequest));
        }
    }
    return FALSE;
}

void Duel_StartSummon(void)
{
    data_ov003_02298a28.step = 0;
    data_ov003_02298a28.unk_26 = 0;
    data_ov003_02298a28.unk_28 = 0;
    data_ov003_02298a28.unk_2A = 0;
    data_ov003_02298a28.active = TRUE;
    data_ov003_02298a28.remote = FALSE;
    // Controller 2 sends a fixed header and two halfword arrays of equal length.
    if (gDuelControlModes[data_ov003_02298a28.controller] == 2) {
        u32 packet[15];
        u32 size = 18 + data_ov003_02298a28.count * 4;

        data_ov003_02298a28.remote = TRUE;
        Duel_PackSummonRequest(packet, &data_ov003_02298a28);
        func_ov003_0219ea84(19, -1, packet, size);
        data_ov003_02298e58[1] = 0;
    }
}

void Duel_StartReceivedSummon(void)
{
    data_ov003_02298a28.step = 0;
    data_ov003_02298a28.unk_26 = 0;
    data_ov003_02298a28.unk_28 = 0;
    data_ov003_02298a28.unk_2A = 0;
    data_ov003_02298a28.active = TRUE;
    data_ov003_02298a28.remote = TRUE;
}
