// Selection within the visible list, before mapping back to a download.
#pragma optimize_for_size off

#include "ov007/duelist_list.h"

u16 DuelistList_GetSelectedIndex(const DuelistList *list)
{
    if (list->mode == 1) {
        return list->firstRow + list->row;
    }
    return list->row + list->page * 5;
}
