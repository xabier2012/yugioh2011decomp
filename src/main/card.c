// The card database (include/card.h), part 3 of 5: sets up the record cache, and turns card ids
// into internal ids and back. See card_load.c for why the file is split; parts 4 and 5 are
// card_info.c and card_text.c.
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "mi.h"
#include "variables.h"

// Loads CARD_IntID.bin, sets up an empty record cache and fills it with the cards of the four
// decks; with a language (>= 0), also loads the dialog texts.
void Card_LoadWithCache(s32 language) {
    s32 i;
    u32 j;
    Deck *deck;

    Card_FreeAll();
    sCardDb.files->intIds = File_Load(data_020ab700, 4, 0);
    sCardDb.cache = Heap_Alloc(CARD_CACHE_SIZE * sizeof(CardProp), 4, 0);
    sCardDb.nodes = Heap_Alloc(CARD_CACHE_SIZE * sizeof(CardCacheNode), 4, 0);
    MI_CpuFill8(sCardDb.cache, 0xFF, CARD_CACHE_SIZE * sizeof(CardProp));
    MI_CpuFill8(sCardDb.nodes, 0xFF, CARD_CACHE_SIZE * sizeof(CardCacheNode));
    sCardDb.cacheHead = 0;
    sCardDb.cacheTail = 0;
    sCardDb.root = 0;
    for (i = 0; i < 4; i++) {
        deck = &gDuelSetup.decks[i];
        for (j = 0; j < deck->mainCount; j++) {
            CardCache_Get(Card_GetPropIndex(deck->main[j]));
        }
        for (j = 0; j < deck->sideCount; j++) {
            CardCache_Get(Card_GetPropIndex(deck->side[j]));
        }
        for (j = 0; j < deck->extraCount; j++) {
            CardCache_Get(Card_GetPropIndex(deck->extra[j]));
        }
    }
    if (language >= 0) {
        sCardDb.files->language = language;
        Card_LoadDialogTexts();
    }
}

// Loads CARD_IntID.bin and the card names.
void Card_LoadNames(void) {
    sCardDb.files->intIds = File_Load(data_020ab700, 4, 0);
    sCardDb.files->names = File_Load(data_020ab748, 4, 0);
    sCardDb.files->index = File_Load(data_020ab730, 4, 0);
}

// The internal id of a card (CARD_IntID.bin); 0 for a cid out of range.
u16 Card_GetInternalId(s32 cid) {
    if (cid < CID_FIRST) {
        return 0;
    }
    if (cid >= CID_END) {
        return 0;
    }
    return sCardDb.files->intIds[cid - CID_FIRST];
}

// The index of a card's record in CARD_Prop.bin.
s32 Card_GetPropIndex(s32 cid) {
    return Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_INDEX_MASK;
}

BOOL Card_GetInternalIdBit15(s32 cid) {
    if (Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_FLAG_15) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_GetInternalIdBit14(s32 cid) {
    if (Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_FLAG_14) {
        return TRUE;
    }
    return FALSE;
}

// The cid of the card with internal id `id`.
s32 Card_GetCid(s32 id) {
    u32 cid;

    if (sCardDb.files->props != NULL) {
        cid = sCardDb.files->props[id].cid;
    } else {
        cid = CardCache_Get(id)->cid;
    }
    return cid;
}
