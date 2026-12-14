// The card database (include/card.h), part 3 of 3: sets up the record cache, and turns card ids
// into internal ids and back. See func_02029744.c for why the file is split; the original file
// goes on after 0x02029ec4.
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "mi.h"
#include "variables.h"

// Loads CARD_IntID.bin, sets up an empty record cache and fills it with the cards of the four
// decks; with a language (>= 0), also loads the dialog texts.
void func_02029ce0(s32 language) {
    s32 i;
    u32 j;
    Deck *deck;

    func_02029850();
    data_02121a5c.files->intIds = func_020168e8(data_020ab700, 4, 0);
    data_02121a5c.cache = func_02016468(CARD_CACHE_SIZE * sizeof(CardProp), 4, 0);
    data_02121a5c.nodes = func_02016468(CARD_CACHE_SIZE * sizeof(CardCacheNode), 4, 0);
    MI_CpuFill8(data_02121a5c.cache, 0xFF, CARD_CACHE_SIZE * sizeof(CardProp));
    MI_CpuFill8(data_02121a5c.nodes, 0xFF, CARD_CACHE_SIZE * sizeof(CardCacheNode));
    data_02121a5c.cacheHead = 0;
    data_02121a5c.cacheTail = 0;
    data_02121a5c.root = 0;
    for (i = 0; i < 4; i++) {
        deck = &data_020b878c.decks[i];
        for (j = 0; j < deck->mainCount; j++) {
            func_02029c0c(func_02029e4c(deck->main[j]));
        }
        for (j = 0; j < deck->sideCount; j++) {
            func_02029c0c(func_02029e4c(deck->side[j]));
        }
        for (j = 0; j < deck->extraCount; j++) {
            func_02029c0c(func_02029e4c(deck->extra[j]));
        }
    }
    if (language >= 0) {
        data_02121a5c.files->language = language;
        func_02029768();
    }
}

// Loads CARD_IntID.bin and the card names.
void func_02029ddc(void) {
    data_02121a5c.files->intIds = func_020168e8(data_020ab700, 4, 0);
    data_02121a5c.files->names = func_020168e8(data_020ab748, 4, 0);
    data_02121a5c.files->index = func_020168e8(data_020ab730, 4, 0);
}

// The internal id of a card (CARD_IntID.bin); 0 for a cid out of range.
u16 func_02029e1c(s32 cid) {
    if (cid < CID_FIRST) {
        return 0;
    }
    if (cid >= CID_END) {
        return 0;
    }
    return data_02121a5c.files->intIds[cid - CID_FIRST];
}

// The index of a card's record in CARD_Prop.bin.
s32 func_02029e4c(s32 cid) {
    return func_02029e1c(cid & 0x3FFF) & 0x3FFF;
}

BOOL func_02029e60(s32 cid) {
    if (func_02029e1c(cid & 0x3FFF) & 0x8000) {
        return TRUE;
    }
    return FALSE;
}

BOOL func_02029e80(s32 cid) {
    if (func_02029e1c(cid & 0x3FFF) & 0x4000) {
        return TRUE;
    }
    return FALSE;
}

// The cid of the card with internal id `id`.
s32 func_02029e9c(s32 id) {
    u32 cid;

    if (data_02121a5c.files->props != NULL) {
        cid = data_02121a5c.files->props[id].cid;
    } else {
        cid = func_02029c0c(id)->cid;
    }
    return cid;
}
