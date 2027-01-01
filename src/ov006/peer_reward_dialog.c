#pragma optimize_for_size off

#include "ov006/dialog.h"
#include "ov006/peer_reward.h"

#define PEER_REWARD_FLASH_TICKS 32

#if PEER_REWARD_FLASH_TICKS < 1 || PEER_REWARD_FLASH_TICKS > 32
#error "Choose a reward flash duration from 1 to 32"
#endif

void PeerReward_UpdateDialog(PeerReward *view)
{
    DownloadDialog *dialog = &data_ov006_02258f6c;

    func_ov006_02192024(dialog);
#if PEER_REWARD_FLASH_TICKS < 32
    // Keep the eight slide ticks. Only shorten the reward acknowledgment.
    if ((dialog->mode & 15) == 3 && dialog->state == 2 && dialog->timer > 8 + PEER_REWARD_FLASH_TICKS) {
        dialog->timer = 8 + PEER_REWARD_FLASH_TICKS;
    }
#endif
    LinkDialog_DrawButtons(dialog);
}
