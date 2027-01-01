// Publish the local profile for the two peer discovery modes.
#pragma optimize_for_size off

#include "ov006/peer_import.h"

#include "link_adhoc.h"
#include "link_profile.h"
#include "mi.h"
#include "variables.h"

// This literal addresses gSaveProfile + 0x3000. Offset 0x318 is SaveProfile.unk_3318.
extern u8 data_0212706c[];
extern PeerProfile gPeerProfiles[32];

// The four packet bytes correspond to these saved option indices.
#define PEER_OPTION_0 (1 << 0)
#define PEER_OPTION_7 (1 << 1)
#define PEER_OPTION_8 (1 << 2)
#define PEER_OPTION_9 (1 << 3)

// Clear all outgoing options, or combine individual flags with |. The local list keeps all four.
#define PEER_CLEAR_SENT_OPTIONS 0
#define PEER_CLEAR_SENT_MASK 0

#if PEER_CLEAR_SENT_MASK & ~(PEER_OPTION_0 | PEER_OPTION_7 | PEER_OPTION_8 | PEER_OPTION_9)
#error "Select only the four transmitted player options"
#endif

void Peer_PublishProfile(PeerExchange *exchange, u32 state, u32 value)
{
    PeerProfile profile;

    profile.state = state;
    profile.nameLanguage = SAVE_PROFILE->textLanguage;
    profile.unk_15 = gGameState.duelSetup.unk_7A8[0];
    profile.unk_10 = exchange->unk_18;
    profile.unk_04 = value;
    profile.appearance = SAVE_PROFILE->appearance;
    profile.facePartColor = SAVE_PROFILE->facePartColor;
    profile.thirdPartColor = SAVE_PROFILE->thirdPartColor;
    MI_CpuCopy8(SAVE_PROFILE->playerName, profile.name.text, sizeof(profile.name));
    profile.options[0] = SAVE_PROFILE->options[0];
    profile.options[1] = SAVE_PROFILE->options[7];
    profile.options[2] = SAVE_PROFILE->options[8];
    profile.options[3] = SAVE_PROFILE->options[9];
    profile.unk_2F = data_0212706c[0x318];

    gPeerProfiles[0].state = profile.state;
    gPeerProfiles[0].unk_04 = profile.unk_04;
    gPeerProfiles[0].appearance = profile.appearance;
    gPeerProfiles[0].facePartColor = profile.facePartColor;
    gPeerProfiles[0].thirdPartColor = profile.thirdPartColor;
    gPeerProfiles[0].unk_10 = profile.unk_10;
    gPeerProfiles[0].nameLanguage = profile.nameLanguage;
    gPeerProfiles[0].unk_15 = profile.unk_15;
    gPeerProfiles[0].name = profile.name;
    gPeerProfiles[0].options[0] = profile.options[0];
    gPeerProfiles[0].options[1] = profile.options[1];
    gPeerProfiles[0].options[2] = profile.options[2];
    gPeerProfiles[0].options[3] = profile.options[3];
    gPeerProfiles[0].unk_2F = profile.unk_2F;

    if (PEER_CLEAR_SENT_OPTIONS) {
        MI_CpuFill8(profile.options, 0, sizeof(profile.options));
    } else {
        if (PEER_CLEAR_SENT_MASK & PEER_OPTION_0) {
            profile.options[0] = 0;
        }
        if (PEER_CLEAR_SENT_MASK & PEER_OPTION_7) {
            profile.options[1] = 0;
        }
        if (PEER_CLEAR_SENT_MASK & PEER_OPTION_8) {
            profile.options[2] = 0;
        }
        if (PEER_CLEAR_SENT_MASK & PEER_OPTION_9) {
            profile.options[3] = 0;
        }
    }
    switch (exchange->mode) {
    case 1:
        Link_AdvertiseAdHocParentData(&profile, sizeof(profile), 1);
        break;
    case 2:
        Link_SendProfile(&profile);
        break;
    }
}
