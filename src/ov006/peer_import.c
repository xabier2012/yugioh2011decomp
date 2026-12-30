// Save a remote duelist and deck, keeping the previous result counters.
#pragma optimize_for_size off

#include "ov006/peer_import.h"

#include "functions.h"
#include "mi.h"
#include "save_download.h"
#include "variables.h"

extern s32 Peer_CopyIdentitySource(void *context, u8 *dest);

// Only a new identity needs this much space. The writer still charges three
// blocks for a new record, even when a known identity sends a new code.
#define PEER_IMPORT_MIN_BLOCKS 3

#if PEER_IMPORT_MIN_BLOCKS < 3 || PEER_IMPORT_MIN_BLOCKS > SAVE_BLOCK_COUNT
#error PEER_IMPORT_MIN_BLOCKS must cover a download and fit on the cartridge
#endif

// Reject a different code on the first identity match before copying its counters.
#define PEER_IMPORT_REQUIRE_SAME_CODE 0

// Protect the first record the mode 3 writer would replace by nonzero code.
#define PEER_IMPORT_PROTECT_CODE_OWNER 0

// Only the active main cards are sent. Clear any leftover IDs in the saved copy.
#define PEER_IMPORT_CLEAR_UNUSED_MAIN 0

s32 Duelist_ImportPeer(s32 unused, const Duelist *duelist, const NamedDeck *deck, s32 unused3, s32 unused4)
{
    u32 identity[3];
    u8 wins = 0;
    u8 losses = 0;
    u8 draws = 0;

    func_0205ad48(SAVE_PROFILE->identitySource, identity);
    if (func_0205adb0(duelist->identity, identity)) {
        return -1;
    }

    DuelistWithDeck record = {0};
    BOOL isNew = TRUE;

    if (PEER_IMPORT_PROTECT_CODE_OWNER && duelist->downloadCode != 0 &&
        Save_FindDownloadByCode(&record, NULL, duelist->downloadCode) &&
        !func_0205adb0(record.duelist.identity, duelist->identity)) {
        return -1;
    }
    if (Save_FindDownloadByIdentity(&record, NULL, duelist->identity)) {
        if (PEER_IMPORT_REQUIRE_SAME_CODE && record.duelist.downloadCode != duelist->downloadCode) {
            return -1;
        }
        wins = record.duelist.resultCounts[0];
        losses = record.duelist.resultCounts[1];
        draws = record.duelist.resultCounts[2];
        isNew = FALSE;
    }
    MI_CpuCopy8(duelist, &record.duelist, sizeof(*duelist));
    MI_CpuCopy8(deck, &record.deck, sizeof(*deck));
    if (PEER_IMPORT_CLEAR_UNUSED_MAIN && record.deck.deck.mainCount < DECK_MAIN_MAX) {
        u32 count = record.deck.deck.mainCount;
        MI_CpuFill8(&record.deck.deck.main[count], 0, (DECK_MAIN_MAX - count) * sizeof(u16));
    }
    record.duelist.resultCounts[0] = wins;
    record.duelist.resultCounts[1] = losses;
    record.duelist.resultCounts[2] = draws;
    // The original checks free space twice for an identity it has not seen.
    if (isNew && (Save_CountAvailableBlocks() < PEER_IMPORT_MIN_BLOCKS || Save_CountAvailableBlocks() <= 0)) {
        return -1;
    }
    if (Save_WriteDownload(&record, 0, 3, FALSE)) {
        return 0;
    }
    return -1;
}

BOOL Duelist_CommitPeerProfile(void)
{
    if (func_0200cf4c() != NULL) {
        Peer_CopyIdentitySource(func_0200cf4c(), SAVE_PROFILE->identitySource);
    }
    Save_CommitProfile();
    gGameState.pendingSave = FALSE;
    if (Save_HasIoError()) {
        return FALSE;
    }
    return TRUE;
}
