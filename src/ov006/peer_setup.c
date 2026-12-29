// Prepare the local duelist and deck before the peer exchange.
#pragma optimize_for_size off

#include "ov006/peer_import.h"

#include "duel_slot.h"

extern s32 func_020101f8(void);
extern BOOL func_02011b08(void);
extern void func_ov006_02156f4c(PeerExchange *exchange, s32 slot);
extern BOOL func_ov006_0215cdf4(PeerExchange *exchange);

extern const PeerStep data_ov006_021d0da8;
extern u32 data_ov006_022558c8[4];
extern Duelist data_ov006_02255978[4];
extern NamedDeck data_ov006_02255b08[4];

BOOL Duelist_PrepareLocalPeer(PeerExchange *exchange)
{
    if (func_020101f8() > 0) {
        func_ov006_02156f4c(exchange, !func_02011b08());
        Duelist_BuildPlayer(&data_ov006_02255978[exchange->slot]);
        data_ov006_022558c8[0] = 0;
        DuelSetup_SetPlayer(exchange->slot);
        DuelSetup_GetDeck(exchange->slot, &data_ov006_02255b08[exchange->slot]);
        func_ov006_0215cdf4(exchange);
        exchange->step = data_ov006_021d0da8;
    }
    return TRUE;
}
