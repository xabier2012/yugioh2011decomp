#pragma optimize_for_size off

#include "ov006/peer_list.h"

#include "card.h"
#include "sound.h"
#include "variables.h"

#define PEER_SINGLE_CARD_TARGET 3
#define PEER_LIST_CARD_TARGET 3

// Keep the first eligible card's quantity for the first reward instead of overwriting it.
#define PEER_KEEP_FIRST_QUANTITY 0

void func_ov006_02152750(PeerList *list, s32 value);
void func_ov006_02159b48(PeerListSource *source, s32 index, u32 value);
void func_ov006_02161f0c(PeerList *list, s32 value);

// These symbols alias the count and main cards of gGameState.duelSetup.decks[1].
extern u32 data_020b8cd8;
extern u16 data_020b8ce4[];

void PeerList_Confirm(PeerList *list, s32 position)
{
    PeerListNode *node;
    s32 count;
    s32 offset;
    BOOL accepted;
    s32 cid;
    u32 *missing;

    node = PeerList_At(list, position);

    if (node->profile.state == 0) {
        return;
    }
    list->unk_20BD = 1;
    list->unk_20BC = 0;
    if (node->profile.state == 4) {
        count = 0;
        offset = 1;
        accepted = FALSE;
        cid = (u8)node->profile.name.text[2] + ((u8)node->profile.name.text[1] << 8);

        if (node->profile.name.text[0]) {
            s32 single = node->profile.unk_04;

            if (Card_GetOwnedCount(single) < PEER_SINGLE_CARD_TARGET) {
                gGameState.duelSetup.decks[1].main[count] = single;
                gGameState.duelSetup.decks[1].mainCount = PEER_SINGLE_CARD_TARGET - Card_GetOwnedCount(single);
                accepted = TRUE;
                count++;
            }
        } else {
            // State 4 reuses the name bytes for ten big-endian IDs. The last lookahead
            // reads two option bytes, which the offset check excludes from the list.
            missing = &data_020b8cd8;

            while (cid != 0 && offset < 20) {
                if (Card_GetOwnedCount(cid) < PEER_LIST_CARD_TARGET) {
                    gGameState.duelSetup.decks[1].main[count] = cid;
                    // Later rewards recalculate their own quantity when the player advances.
                    if (!PEER_KEEP_FIRST_QUANTITY || count == 0) {
                        *missing = PEER_LIST_CARD_TARGET - Card_GetOwnedCount(cid);
                    }
                    accepted = TRUE;
                    count++;
                }
                offset += 2;
                cid = ((const u8 *)&node->profile)[0x17 + offset] +
                      (((const u8 *)&node->profile)[0x16 + offset] << 8);
            }
        }
        if (accepted == TRUE) {
            data_020b8ce4[count] = 0;
            func_ov006_02152750(list, 17);
            list->state = 13;
        } else {
            func_02034b80(76, -1, 0, 1);
        }
    } else if (node->profile.state == 6) {
        list->unk_1858 = node->profile.unk_10;
        func_ov006_02159b48(&list->source, node->index, node->profile.unk_10);
        gGameState.duelSetup.unk_7A8[0] = node->profile.unk_15;
        func_02034b80(74, -1, 0, 1);
        list->unk_20B9 = 0;
        func_ov006_02161f0c(list, 2);
    } else if (node->profile.state == 5) {
        list->unk_1858 = 1;
        func_ov006_02159b48(&list->source, node->index, node->profile.unk_10);
        gGameState.duelSetup.unk_7A8[0] = 0;
        func_02034b80(74, -1, 0, 1);
        list->unk_20B9 = 1;
        func_ov006_02161f0c(list, 2);
    } else {
        func_02034b80(76, -1, 0, 1);
    }
}
