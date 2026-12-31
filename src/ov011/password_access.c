#include "ov011/password_access.h"

#include "card.h"
#include "save.h"

#define PASSWORD_REQUIRE_ACQUIRED FALSE

// Save_TestEventFlag uses zero-based list IDs. Pack numbers start at one.
#define CARD_LIST_WORD(id) (*(u32 *)(gSaveProfile + ((id) / 32) * 4 + 0x23A8))
#define HAS_CARD_LIST(id) (CARD_LIST_WORD(id) & (1u << ((id) % 32)))

#pragma optimize_for_size off
BOOL Password_IsAvailable(PasswordState *state, s32 cid)
{
#if PASSWORD_REQUIRE_ACQUIRED
    return Card_WasAcquired(cid);
#else
    s32 pack = Card_GetPack(cid);
    s32 alternate = Card_GetSlotPack(cid, 1);

    if (Card_WasAcquired(cid)) {
        return TRUE;
    }
    if (pack > 0 && HAS_CARD_LIST(pack - 1)) {
        return TRUE;
    }
    if (alternate > 0 && HAS_CARD_LIST(alternate - 1)) {
        return TRUE;
    }
    return FALSE;
#endif
}

u16 Password_GetPrice(PasswordState *state, s32 cid)
{
    return Card_GetPasswordCost(cid);
}
#pragma optimize_for_size reset
