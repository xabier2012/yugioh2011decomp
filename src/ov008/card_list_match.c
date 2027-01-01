// Test one card against the active criteria for the selected list.
#include "ov008/card_list_view.h"

#include "card.h"
#include "card_archetype.h"
#include "card_lists.h"

// Keep the dedicated Speed Spell and combined Spell/Trap choices intact.
#define CARD_LIST_SEPARATE_SPEED_SPELLS FALSE

#define FILTER_SPEED_SPELL 20
#define FILTER_NORMAL_OR_EFFECT 0xF0
#define FILTER_SPELL_OR_TRAP 0xF1
#define FILTER_MONSTER 0xF2

#define FILTER_FRAME 1
#define FILTER_LEVEL 2
#define FILTER_ATTRIBUTE 3
#define FILTER_RACE 4
#define FILTER_ICON 5
#define FILTER_GENRE 6

extern const s32 gCardListSpellIcons[7];
extern const s32 gCardListTrapIcons[7];
extern BOOL CardList_HasGenre(s32 cid, s32 genre);

#pragma optimize_for_size off
BOOL CardList_MatchesFilters(s32 list, s32 cid)
{
    s32 frame;
    s32 level;
    s32 icon;
    s32 attribute;
    s32 race;

    if (gCardListMasks.filter & (1 << FILTER_FRAME)) {
        frame = Card_GetFrame(cid);
        switch (gCardListFilters[list][FILTER_FRAME]) {
        case FILTER_NORMAL_OR_EFFECT:
            if (frame != CARD_FRAME_NORMAL && frame != CARD_FRAME_EFFECT) {
                return FALSE;
            }
            break;
        case FILTER_SPELL_OR_TRAP:
            if (frame != CARD_FRAME_SPELL && frame != CARD_FRAME_TRAP) {
                return FALSE;
            }
            break;
        case FILTER_MONSTER:
            if (frame != CARD_FRAME_NORMAL && frame != CARD_FRAME_EFFECT && frame != CARD_FRAME_RITUAL &&
                frame != CARD_FRAME_FUSION && frame != CARD_FRAME_SYNCHRO && frame != CARD_FRAME_4 &&
                frame != CARD_FRAME_5 && frame != CARD_FRAME_6) {
                return FALSE;
            }
            break;
        default:
            if (frame == CARD_FRAME_SPELL && gCardListFilters[list][FILTER_FRAME] == FILTER_SPEED_SPELL) {
                if (!Archetype_IsSpeedSpell(cid)) {
                    return FALSE;
                }
            } else if (frame != gCardListFilters[list][FILTER_FRAME]) {
                return FALSE;
            }
#if CARD_LIST_SEPARATE_SPEED_SPELLS
            if (gCardListFilters[list][FILTER_FRAME] == CARD_FRAME_SPELL && Archetype_IsSpeedSpell(cid)) {
                return FALSE;
            }
#endif
            break;
        }
    }

    if (gCardListMasks.filter & (1 << FILTER_LEVEL)) {
        level = Card_GetLevel(cid);
        // Three level ranges followed by the twelve exact levels.
        switch (gCardListFilters[list][FILTER_LEVEL]) {
        case 0:
            if (level < 1 || level > 4) {
                return FALSE;
            }
            break;
        case 1:
            if (level < 5 || level > 6) {
                return FALSE;
            }
            break;
        case 2:
            if (level < 7) {
                return FALSE;
            }
            break;
        case 3:
            if (level != 1) {
                return FALSE;
            }
            break;
        case 4:
            if (level != 2) {
                return FALSE;
            }
            break;
        case 5:
            if (level != 3) {
                return FALSE;
            }
            break;
        case 6:
            if (level != 4) {
                return FALSE;
            }
            break;
        case 7:
            if (level != 5) {
                return FALSE;
            }
            break;
        case 8:
            if (level != 6) {
                return FALSE;
            }
            break;
        case 9:
            if (level != 7) {
                return FALSE;
            }
            break;
        case 10:
            if (level != 8) {
                return FALSE;
            }
            break;
        case 11:
            if (level != 9) {
                return FALSE;
            }
            break;
        case 12:
            if (level != 10) {
                return FALSE;
            }
            break;
        case 13:
            if (level != 11) {
                return FALSE;
            }
            break;
        case 14:
            if (level != 12) {
                return FALSE;
            }
            break;
        }
    }

    if (gCardListMasks.filter & (1 << FILTER_ATTRIBUTE)) {
        attribute = Card_GetAttribute(cid);
        if (attribute != gCardListFilters[list][FILTER_ATTRIBUTE]) {
            return FALSE;
        }
    }
    if (gCardListMasks.filter & (1 << FILTER_RACE)) {
        race = Card_GetRace(cid);
        if (race != gCardListFilters[list][FILTER_RACE]) {
            return FALSE;
        }
    }
    if (gCardListMasks.filter & (1 << FILTER_ICON)) {
        frame = Card_GetFrame(cid);
        icon = Card_GetIcon(cid);
        if (frame == CARD_FRAME_SPELL) {
            if (gCardListSpellIcons[icon] != gCardListFilters[list][FILTER_ICON]) {
                return FALSE;
            }
        } else if (frame == CARD_FRAME_TRAP) {
            if (gCardListTrapIcons[icon] != gCardListFilters[list][FILTER_ICON]) {
                return FALSE;
            }
        } else {
            return FALSE;
        }
    }
    if (gCardListMasks.filter & (1 << FILTER_GENRE)) {
        if (!CardList_HasGenre(cid, gCardListFilters[list][FILTER_GENRE])) {
            return FALSE;
        }
    }
    return TRUE;
}
#pragma optimize_for_size reset

// Sort and deduplicate raw links by CID before applying display criteria.
s32 CardList_CompareLinkCid(const void *left, const void *right)
{
    return *(const u16 *)left - *(const u16 *)right;
}
