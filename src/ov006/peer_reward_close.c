#pragma optimize_for_size off

#include "ov006/peer_reward.h"

#include "ov006/dialog.h"

// The reward update stops advancing at 64. It adds copies at tick 32.
#define PEER_REWARD_CLOSE_TICK 64

#if PEER_REWARD_CLOSE_TICK <= 32 || PEER_REWARD_CLOSE_TICK > 64
#error "Choose a close tick from 33 to 64"
#endif

void PeerRewardScene_CheckClose(PeerRewardScene *scene)
{
    scene->reward.pagePressed = 0;
    PeerRewardScene_UpdatePage(scene);
    if (scene->reward.tick < PEER_REWARD_CLOSE_TICK) {
        return;
    }
    if (scene->reward.saved) {
        scene->finished = 1;
        scene->result = 1;
        return;
    }
    if (!DialogBusy()) {
        scene->reward.closing = 1;
    }
}
