#pragma optimize_for_size off

#include "ov006/peer_reward.h"

void func_ov006_0218e01c(PeerRewardScene *scene);
void func_ov006_02153058(PeerReward *view);

BOOL PeerRewardScene_Update(PeerRewardScene *scene)
{
    if (scene->exchangeMode) {
        func_ov006_0218e01c(scene);
    } else {
        PeerRewardScene_CheckClose(scene);
    }
    if (!scene->finished) {
        return TRUE;
    }
    func_ov006_02153058(&scene->reward);
    return FALSE;
}
