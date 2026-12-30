// Read the command after a backslash in the field dialogue stream.
#pragma optimize_for_size off

#include <os.h>
#include <string.h>

#include "duel_records.h"
#include "ov031/story_caption.h"
#include "save.h"

extern void StoryCaption_CommandError(StoryCaption *box, const char *message);

extern const char gCaptionCommandError[];
extern char gCaptionLookupText[];
extern u8 data_ov031_021b8b8d[];

// Set to 15 to use the ordinary text color for color command 05.
#define CAPTION_COLOR_05 5

// Replace only the player name inside messages. Speaker labels still use the profile.
#define CAPTION_USE_ALIAS 0
#if CAPTION_USE_ALIAS
static u8 sCaptionPlayerAlias[] = "@E" "ACE" "@O";
#endif

// A nonzero CID lets dialogue cite this card with Nd01 without changing the reward.
#define CAPTION_CARD_01 0

void StoryCaption_ReadCommand(StoryCaption *box)
{
    u8 command = *box->cursor++;

    switch (command) {
    case 'c':
        switch (*box->cursor++) {
        case 'o':
            box->color = StoryCaption_ReadTwoDigits(box);
#if CAPTION_COLOR_05 != 5
            if (box->color == 5) {
                box->color = CAPTION_COLOR_05;
            }
#endif
            break;
        default:
            StoryCaption_CommandError(box, gCaptionCommandError);
            break;
        }
        break;
    case 's':
        switch (*box->cursor++) {
        case 'e':
            Story_PlayCue(StoryCaption_ReadTwoDigits(box));
            break;
        case 'p':
            box->interval = StoryCaption_ReadTwoDigits(box);
            break;
        default:
            StoryCaption_CommandError(box, gCaptionCommandError);
            break;
        }
        break;
    case 'N':
        switch (*box->cursor++) {
        case 'a': {
            s32 id = StoryCaption_ReadFourDigits(box);
            if (id == 1) {
#if CAPTION_USE_ALIAS
                box->insertCursor = sCaptionPlayerAlias;
#else
                StoryCaption_PreparePlayerName();
                box->insertCursor = (u8 *)gCaptionNameText;
#endif
                box->mode = CAPTION_INSERTION;
            } else {
                box->nameId = id;
                box->insertKind = INSERT_NAME;
                strcpy((char *)gCaptionScratch.name, StoryCaption_LookupInsertion(box));
                box->insertCursor = gCaptionScratch.name;
                box->mode = CAPTION_INSERTION;
            }
            break;
        }
        case 'd': {
            s32 slot = StoryCaption_ReadTwoDigits(box);
            if (box->insertValue == -1) {
                box->insertValue = 10;
            }
            box->insertKind = INSERT_CARD;
#if CAPTION_CARD_01
            s32 selected = box->insertValue;
            if (slot == 1) {
                box->insertValue = CAPTION_CARD_01;
            }
#endif
            strcpy(gCaptionLookupText, StoryCaption_LookupInsertion(box));
#if CAPTION_CARD_01
            box->insertValue = selected;
#endif
            box->insertCursor = (u8 *)gCaptionLookupText;
            box->mode = CAPTION_INSERTION;
            break;
        }
        case 'g':
            StoryCaption_ReadTwoDigits(box);
            box->insertCursor = data_ov031_021b8b8d;
            box->mode = CAPTION_INSERTION;
            break;
        case 'n':
            OS_Terminate();
            break;
        default:
            StoryCaption_CommandError(box, gCaptionCommandError);
            break;
        }
        break;
    case 'w':
        switch (*box->cursor++) {
        case 'a':
            box->wait = StoryCaption_ReadThreeDigits(box);
            break;
        default:
            StoryCaption_CommandError(box, gCaptionCommandError);
            break;
        }
        break;
    case 'I':
        switch (*box->cursor++) {
        case 't':
            StoryCaption_ReadTwoDigits(box);
            if (box->insertValue == -1) {
                box->insertValue = 10;
            }
            box->insertKind = INSERT_SYSTEM;
            strcpy(gCaptionLookupText, StoryCaption_LookupInsertion(box));
            box->insertCursor = (u8 *)gCaptionLookupText;
            box->mode = CAPTION_INSERTION;
            break;
        case 'g': {
            s32 divisors[4] = { 1000, 100, 10, 10 };
            char digits[5];
            s32 value, i;

            StoryCaption_ReadTwoDigits(box);
            value = box->insertValue;
            if (value == -1) {
                box->insertValue = value = 0;
            }
            for (i = 0; i < 3; i++) {
                digits[i] = '0' + value / divisors[i];
                value -= (digits[i] - '0') * divisors[i];
            }
            digits[3] = '0' + value % 10;
            digits[4] = 0;
            // The terminator also ends the search. Zero inserts an empty string.
            for (i = 0; i < 5; i++) {
                if (digits[i] != '0') {
                    strcpy(gCaptionLookupText, digits + i);
                    break;
                }
            }
            box->insertCursor = (u8 *)gCaptionLookupText;
            box->mode = CAPTION_INSERTION;
            break;
        }
        default:
            StoryCaption_CommandError(box, gCaptionCommandError);
            break;
        }
        break;
    case 'D':
    case 'T':
    case 'R':
    case 'X': {
        s32 count, index, pair;
        s32 tens, ones;

        // Only uppercase prefixes reach this second switch in the original reader.
        switch (command) {
        case 'd':
        case 'D':
            index = 0;
            break;
        case 't':
        case 'T':
            index = 1;
            pair = DuelRecords_FindPairByDeck(box->recordKeys[index]);
            if (pair == -1) {
                pair = 0;
            }
            break;
        case 'r':
        case 'R':
            index = 2;
            break;
        case 'x':
        case 'X':
            index = 3;
            pair = DuelRecords_FindPairByDeck(box->recordKeys[index]);
            if (pair == -1) {
                pair = 0;
            }
            break;
        }
        // The script must supply a valid result selector (w, l or d).
        switch (*box->cursor++) {
        case 'w':
            if (index == 1 || index == 3) {
                count = SAVE_PROFILE->pairRecords[pair].result;
            } else {
                count = SAVE_PROFILE->singleRecords[box->recordKeys[index]].result;
            }
            break;
        case 'l':
            if (index == 1 || index == 3) {
                count = SAVE_PROFILE->pairRecords[pair].losses;
            } else {
                count = SAVE_PROFILE->singleRecords[box->recordKeys[index]].losses;
            }
            break;
        case 'd':
            if (index == 1 || index == 3) {
                count = SAVE_PROFILE->pairRecords[pair].draws;
            } else {
                count = SAVE_PROFILE->singleRecords[box->recordKeys[index]].draws;
            }
            break;
        }
        if (count > 99) {
            count = 99;
        }
        // Each low byte is followed by zero bytes on the DS.
        tens = '0' + count / 10;
        ones = '0' + count % 10;
        strcpy(gCaptionLookupText, (char *)&tens);
        strcat(gCaptionLookupText, (char *)&ones);
        box->insertCursor = (u8 *)gCaptionLookupText;
        box->mode = CAPTION_INSERTION;
        break;
    }
    default:
        // The original stops here on an unknown command prefix.
        for (;;) {
        }
    }
}
