// Shared by the simulator's button and touch handlers.
#include "ov032/race_menu.h"

void RaceMenu_RequestStart(void)
{
    gRaceMenuRequests.startRace = TRUE;
}

void RaceMenu_RequestEquipment(void)
{
    gRaceMenuRequests.openEquipment = TRUE;
}

void RaceMenu_RequestRecords(void)
{
    gRaceMenuRequests.openRecords = TRUE;
}
