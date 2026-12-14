// The card database (include/card.h), part 1 of 5: takes over the block of loaded files, and
// loads and frees the card tables of bin2.pac and the texts that go with them.
// The original file starts at 0x02029744 and goes on past 0x0202ac90. It is split because
// some functions do not match yet: CardCache_FindNode and CardCache_Get (CardCache_ReadRecord,
// between them, matches but inlines Card_GetPropIndex, defined further down, so it stays out
// too), the four text getters Card_GetName, Card_GetRubyName, Card_GetDesc and
// Card_GetRubyDesc (0x02029ec4-0x0202a084), and the dialog text reader at 0x0202a7c4. The rest
// is in card_cache.c, card.c, card_info.c and card_text.c.
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "mi.h"

extern const char data_020ab6ec[]; // "bin2/CARD_Prop.bin"
extern const char data_020ab714[]; // "card/CARD_5bg24x32_idx.bin"

// Takes over `files` (cleared) as the block that holds the loaded files.
void Card_InitFiles(CardFiles *files) {
    sCardDb.files = files;
    MIi_CpuClear32(0, files, sizeof(CardFiles));
}

void Card_SetFiles(CardFiles *files) {
    sCardDb.files = files;
}

// Loads entries 500-579 of the dialog index and the texts of the first 79 (the last entry only
// says where the one before ends).
void Card_LoadDialogTexts(void) {
    s32 start;
    s32 size;

    sCardDb.files->dlgIndex = Heap_Alloc(CARD_DLG_COUNT * sizeof(u32), 4, 0);
    File_ReadPart(data_020ab6c4, sCardDb.files->dlgIndex, CARD_DLG_FIRST * sizeof(u32),
                  CARD_DLG_COUNT * sizeof(u32));
    start = sCardDb.files->dlgIndex[0];
    size = sCardDb.files->dlgIndex[CARD_DLG_COUNT - 1] - start;
    sCardDb.files->dlgText = Heap_Alloc(size, 4, 0);
    File_ReadPart(data_020ab6d8, sCardDb.files->dlgText, start, size);
}

// Loads the card tables whole; with a language (>= 0), also the names and the dialog texts.
void Card_LoadAll(s32 language) {
    Card_FreeAll();
    sCardDb.files->props = File_Load(data_020ab6ec, 4, 0);
    sCardDb.files->intIds = File_Load(data_020ab700, 4, 0);
    sCardDb.files->unk_30 = File_Load(data_020ab714, 4, 0);
    if (language >= 0) {
        sCardDb.files->language = language;
        sCardDb.files->index = File_Load(data_020ab730, 4, 0);
        sCardDb.files->names = File_Load(data_020ab748, 4, 0);
        sCardDb.files->sort = File_Load(data_020ab760, 4, 0);
        Card_LoadDialogTexts();
    }
}

// Frees everything loaded.
void Card_FreeAll(void) {
    if (sCardDb.files->props != NULL) {
        Heap_Free(sCardDb.files->props);
        sCardDb.files->props = NULL;
    }
    if (sCardDb.files->intIds != NULL) {
        Heap_Free(sCardDb.files->intIds);
        sCardDb.files->intIds = NULL;
    }
    if (sCardDb.files->unk_30 != NULL) {
        Heap_Free(sCardDb.files->unk_30);
        sCardDb.files->unk_30 = NULL;
    }
    if (sCardDb.files->links != NULL) {
        Heap_Free(sCardDb.files->links);
        sCardDb.files->links = NULL;
    }
    if (sCardDb.files->index != NULL) {
        Heap_Free(sCardDb.files->index);
        sCardDb.files->index = NULL;
    }
    if (sCardDb.files->names != NULL) {
        Heap_Free(sCardDb.files->names);
        sCardDb.files->names = NULL;
    }
    if (sCardDb.files->sort != NULL) {
        Heap_Free(sCardDb.files->sort);
        sCardDb.files->sort = NULL;
    }
    if (sCardDb.files->packs != NULL) {
        Heap_Free(sCardDb.files->packs);
        sCardDb.files->packs = NULL;
    }
    if (sCardDb.files->dlgIndex != NULL) {
        Heap_Free(sCardDb.files->dlgIndex);
        sCardDb.files->dlgIndex = NULL;
    }
    if (sCardDb.files->dlgText != NULL) {
        Heap_Free(sCardDb.files->dlgText);
        sCardDb.files->dlgText = NULL;
    }
    if (sCardDb.cache != NULL) {
        Heap_Free(sCardDb.cache);
        sCardDb.cache = NULL;
    }
    if (sCardDb.nodes != NULL) {
        Heap_Free(sCardDb.nodes);
        sCardDb.nodes = NULL;
    }
    sCardDb.packRefs = 0;
}
