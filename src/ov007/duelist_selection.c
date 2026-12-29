// Apply a downloaded duelist, a single opponent or both members of a team.
#pragma optimize_for_size off

#include "ov007/duelist_list.h"

#include "duel_records.h"
#include "duel_slot.h"
#include "variables.h"

#include <os.h>
#include <string.h>

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ u16 mode;
    /* 0x0E */ u16 index;
    /* 0x10 */ u16 count;
    /* 0x12 */ u8 unk_12[2];
    /* 0x14 */ BOOL keepDeck;
} DuelistSelection;

extern DuelistSelection data_ov007_02160a68;
// The original accesses teamNameLanguages and the profile through separate BSS symbols.
extern s8 data_020b8aa0[2];
extern struct {
    /* 0x000 */ u8 unk_000[0x400];
    /* 0x400 */ DeckProfileOptions options;
} data_0212606c;

extern void func_ov007_0215bb24(DuelistList *list);

BOOL DuelistList_ScrollToPage(DuelistList *list)
{
    s32 offset = list->page - list->firstPage;

    if (offset >= 0 && offset < 6) {
        return FALSE;
    }
    if (offset >= 0) {
        offset -= 5;
    }
    list->firstPage += (u16)offset;
    func_ov007_0215bb24(list);
    return TRUE;
}

// Example for a single downloaded opponent. Change only the copy used by the duel.
#define DUELIST_LIST_SWAP_CARD 0
#define SWAP_DOWNLOAD_ID 189
#define SWAP_FROM_CID 8396
#define SWAP_TO_CID 4096

void DuelistList_ApplySelection(DuelistList *list, s32 slot)
{
    u16 index = DuelistList_GetSelectedIndex(list);

    if (list->mode == 1) {
        DuelistWithDeck *entry;

        if (list->count == 0) {
            index = 0;
        }
        entry = &list->entries[index];
        if (data_ov007_02160a68.keepDeck) {
            DuelSetup_SetDuelist(slot, &entry->duelist, NULL);
            // The original copies 57 bytes, including data beyond the 21-byte name.
            memcpy(gDuelSetup.deckNames[1], (const u8 *)&entry->deck + 1, DUEL_NAME_LENGTH + 1);
            gGameState.duelSetup.deckNameLanguages[1] = entry->deck.nameLanguage;
        } else {
            Deck *deck = &gDuelSetup.decks[slot];

            DuelSetup_SetDuelist(slot, &entry->duelist, &entry->deck);
            if (DUELIST_LIST_SWAP_CARD && slot == 1 && gDuelSetup.unk_7B0 == 0x2001 && index < list->count &&
                list->ids[index] == SWAP_DOWNLOAD_ID && deck->mainCount >= DECK_MAIN_MIN &&
                deck->mainCount <= DECK_MAIN_MAX && deck->main[0] == SWAP_FROM_CID) {
                deck->main[0] = SWAP_TO_CID;
            }
        }
    } else if (gGameState.duelSetup.unk_7B0 == 0x2003 || gGameState.duelSetup.unk_7B0 == 0x2004 ||
               gGameState.duelSetup.unk_7B0 == 0xF001) {
        DuelistWithDeck opponent;
        u32 pair = DuelRecords_GetPackedPair(list->indices[index]);
        u16 deck = pair;

        if (DeckList_MapIndexToParticipant(deck) & 0x8000) {
            Duelist_BuildOpponentWithDeck(DeckList_MapIndexToParticipant(deck) & 0x7FFF, &opponent);
            DuelSetup_SetDuelist(slot, &opponent.duelist, &opponent.deck);
        } else {
            DuelSetup_SetOpponent(slot, DeckList_MapIndexToParticipant(deck));
        }
        deck = pair >> 16;
        if (DeckList_MapIndexToParticipant(deck) & 0x8000) {
            Duelist_BuildOpponentWithDeck(DeckList_MapIndexToParticipant(deck) & 0x7FFF, &opponent);
            DuelSetup_SetDuelist(slot + 2, &opponent.duelist, &opponent.deck);
        } else {
            DuelSetup_SetOpponent(slot + 2, DeckList_MapIndexToParticipant(deck));
        }
        data_020b8aa0[slot] = data_0212606c.options.language;
        OS_SPrintf(gDuelSetup.teamNames[slot], Duelist_GetTeamName(list->indices[index]));
    } else {
        DuelSetup_SetOpponent(slot, list->participants[index]);
    }
    data_ov007_02160a68.mode = list->mode;
    data_ov007_02160a68.index = index;
    data_ov007_02160a68.count = list->count;
}
