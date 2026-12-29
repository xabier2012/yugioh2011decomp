#ifndef OV007_DUELIST_LIST_H
#define OV007_DUELIST_LIST_H

#include "save_download.h"

// Known fields of the overlay 7 list, including its filtered download view.
typedef struct {
    /* 0x0000 */ u8 unk_0000[0x54];
    /* 0x0054 */ u16 count;
    /* 0x0056 */ u8 unk_0056[6];
    /* 0x005C */ u8 ids[SAVE_DOWNLOAD_LIMIT];
    /* 0x011A */ u8 unk_011A[2];
    /* 0x011C */ DuelistWithDeck entries[SAVE_DOWNLOAD_LIMIT];
    /* 0xEE9C */ u8 unk_EE9C[2];
    /* 0xEE9E */ u16 mode;
    /* 0xEEA0 */ u8 unk_EEA0[0x10];
    /* 0xEEB0 */ u16 participants[60];
    /* 0xEF28 */ u16 indices[60];
    /* 0xEFA0 */ u16 firstPage;
    /* 0xEFA2 */ u16 page;
    /* 0xEFA4 */ u8 unk_EFA4[0xEFB8 - 0xEFA4];
    /* 0xEFB8 */ u16 row;
    /* 0xEFBA */ u8 unk_EFBA[6];
    /* 0xEFC0 */ u32 firstRow;
} DuelistList;

BOOL DuelistList_ScrollToPage(DuelistList *list);
void DuelistList_ApplySelection(DuelistList *list, s32 slot);
u16 DuelistList_GetSelectedIndex(const DuelistList *list);

#endif // OV007_DUELIST_LIST_H
