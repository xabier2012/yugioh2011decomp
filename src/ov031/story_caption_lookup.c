// Resolve field names, messages, system strings and localized card names.
#pragma optimize_for_size off

#include <mi.h>
#include <os.h>
#include <string.h>

#include "card.h"
#include "file.h"
#include "ov031/story_caption.h"
#include "save.h"

extern CardFiles gCaptionCards;

typedef union {
    char text[256];
    s32 offsets[2];
} CaptionEntry;

static CaptionEntry sCaptionEntry;

const char *StoryCaption_LookupInsertion(StoryCaption *box)
{
    char file[128];
    char path[128];
    s32 index;

    MI_CpuFill8(&sCaptionEntry, 0, sizeof(sCaptionEntry));
    if (box->insertKind != INSERT_CARD) {
        strcpy(path, "RPG_SCRIPT_MES_IDX/");
        OS_SPrintf(file, "%s_Idx_#.bin", box->insertKind == INSERT_LOCAL ? box->group : "system");
        strcat(path, file);
        switch (box->insertKind) {
        case INSERT_NAME:
            index = box->nameId & ~0x8000;
            break;
        case INSERT_SYSTEM:
            index = box->insertValue;
            break;
        case INSERT_LOCAL:
        case INSERT_SYSTEM_BODY:
            index = box->messageId;
            break;
        }
        File_ReadPart(path, &sCaptionEntry, index * 4, 8);
        strcpy(path, "RPG_SCRIPT_MES_TXT/");
        OS_SPrintf(file, "%s_Txt_#.bin", box->insertKind == INSERT_LOCAL ? box->group : "system");
        strcat(path, file);
        File_ReadPart(path, &sCaptionEntry, sCaptionEntry.offsets[0],
                      sCaptionEntry.offsets[1] - sCaptionEntry.offsets[0]);
    } else {
        memset(&sCaptionEntry, 0, sizeof(sCaptionEntry));
        Card_InitFiles(&gCaptionCards);
        Card_LoadAll(SAVE_PROFILE->language);
        GameText_Load(SAVE_PROFILE->language);
        strcpy(sCaptionEntry.text, Card_GetName(box->insertValue));
        GameText_Free();
        Card_FreeAll();
    }
    return sCaptionEntry.text;
}
