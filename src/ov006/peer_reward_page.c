#pragma optimize_for_size off

#include "ov006/peer_reward.h"

#include "card_info.h"

BOOL func_ov006_0215267c(PeerRewardScene *scene, s32 index);

void PeerRewardScene_UpdatePage(PeerRewardScene *scene)
{
    if (!CardInfo_UpdateTimers() || !CardInfo_HasCard() || !CardInfo_HasPagePrompt()) {
        return;
    }
    if (scene->unk_E84 == 5 || scene->unk_E85 == 5) {
        scene->reward.pagePressed = 1;
        if (scene->unk_E84 == 5) {
            CardInfo_AdvancePage();
        }
        scene->unk_E84 = 0;
        scene->unk_E85 = 0;
    } else if (func_ov006_0215267c(scene, 0)) {
        scene->reward.pagePressed = 1;
        CardInfo_AdvancePage();
    }
}
