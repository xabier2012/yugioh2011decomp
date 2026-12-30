#ifndef SAVE_LISTS_H
#define SAVE_LISTS_H

#include "types.h"
#include "deck.h"

#define SAVE_RECORD3_COUNT 64

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ u32 generation;
    /* 0x10 */ u8 nameLanguage;
    /* 0x11 */ char name[21];
    /* 0x26 */ u8 unk_26[0x34 - 0x26];
    /* 0x34 */ u32 appearance;
    /* 0x38 */ u16 facePartColor;
    /* 0x3A */ u16 thirdPartColor;
    /* 0x3C */ u8 unk_3C[0x58 - 0x3C];
    /* 0x58 */ u8 options[4];
    /* 0x5C */ u8 active;
    /* 0x5D */ u8 unk_5D[0x62 - 0x5D];
    /* 0x62 */ u8 unk_62;
    /* 0x63 */ u8 unk_63[0x80 - 0x63];
} SaveRecord3; // size 0x80

BOOL Save_ReadDeck(s32 id, NamedDeck *record);
BOOL Save_WriteDeck(s32 id, const NamedDeck *record);
BOOL Save_DeleteDeck(s32 id);
BOOL Save_ReadDeckByMode(s32 mode, s32 id, NamedDeck *record);
BOOL Save_WriteDeckByMode(s32 mode, s32 id, const NamedDeck *record);
BOOL Save_DeleteDeckByMode(s32 mode, s32 id);
BOOL Save_SetListFlag(s32 bank, s32 index, BOOL set);
u32 Save_GetListFlag(s32 bank, s32 index);
void Save_CheckLimitLists(void);
BOOL Save_ReadLimitList(s32 index, u8 *tag, void *buffer);
s32 Save_WriteLimitListBytes(s32 index, s32 tag, const void *buffer, s32 size);
s32 Save_WriteLimitList(s32 index, s32 tag, const void *buffer);
BOOL Save_DeleteLimitList(s32 index);
BOOL Save_ReadRecords3(SaveRecord3 *records);
BOOL Save_WriteRecords3(SaveRecord3 *records);
BOOL Save_StoreDownload(s32 unused, void *record, s32 unused2, u32 mode);
u16 Save_GetDownloadPosition(s32 id, BOOL includeHidden);
BOOL Save_ReadHistoryA(u8 *data);
BOOL Save_WriteHistoryA(u8 *data);
BOOL Save_ReadHistoryB(u8 *data);
BOOL Save_WriteHistoryB(u8 *data);
BOOL Save_ReadList4(s32 index, void *buffer, u8 *tag);
BOOL Save_WriteList4(s32 index, const void *buffer, s32 size, s32 tag);
BOOL Save_DeleteList4(s32 index);
s32 Save_GetList4EntrySize(s32 index);
u8 Save_GetList4Count(void);
BOOL Save_ReadList5(s32 index, void *buffer, u8 *tag);
BOOL Save_WriteList5(s32 index, const void *buffer, s32 size, s32 tag);
BOOL Save_DeleteList5(s32 index);
s32 Save_GetList5EntrySize(s32 index);
s32 func_0202f6a4(void);

#endif // SAVE_LISTS_H
