#pragma optimize_for_size off

#include "ov006/peer_reward.h"

s32 Link_GetLevel(void);
void func_ov006_02152e7c(PeerReward *view, s32 x, s32 y, s32 a, s32 b, s32 frame, s32 flags,
                        s32 c, s32 d);
void func_ov006_0218f690(PeerReward *view);
void func_ov006_0218f8cc(PeerReward *view);

void PeerReward_UpdateView(PeerReward *view)
{
    s32 level = Link_GetLevel();

    if (level < 0) {
        level = 0;
    }
    func_ov006_02152e7c(view, 4, 240, 0, 0, level * 2 + (view->linkFrame / 64) / 2, 0x40000000, 1, 0);
    if (view->exchangeMode) {
        func_ov006_0218f690(view);
    } else {
        func_ov006_0218f8cc(view);
    }
}
