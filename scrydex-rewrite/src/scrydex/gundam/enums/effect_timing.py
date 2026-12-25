from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "EffectTiming",
)


class EffectTiming(ScrydexEnum):
    """When a Gundam Card Game effect applies."""

    ACTIVATE_MAIN                      = "Activate･Main"
    ONCE_PER_TURN                      = "Once per Turn"
    DURING_PAIR                        = "During Pair"
    DEPLOY                             = "Deploy"
    ATTACK                             = "Attack"
    DURING_LINK                        = "During Link"
    DESTROYED                          = "Destroyed"
    WHEN_LINKED                        = "When Linked"
    DURING_PAIR_ORB_PILOT              = "During Pair･(Orb) Pilot"
    ACTIVATE_ACTION                    = "Activate･Action"
    WHEN_PAIRED                        = "When Paired"
    ACTION                             = "Action"
    WHEN_PAIRED_LV_4_OR_HIGHER_PILOT   = "When Paired･Lv.4 or Higher Pilot"
    MAIN                               = "Main"
    BURST                              = "Burst"
    PILOT                              = "Pilot"
    DURING_PAIR_LV_5_OR_HIGHER_PILOT   = "During Pair･Lv.5 or Higher Pilot"
    WHEN_PAIRED_PHANTOM_PAIN_PILOT     = "When Paired･(Phantom Pain) Pilot"
    DEPLOY_DEVELOPMENT_1               = "Deploy・Development 1"
    DEPLOY_DEVELOPMENT_3               = "Deploy・Development 3"
    WHEN_PAIRED_G_GENERATION_PILOT     = "When Paired･(G Generation) Pilot"
    DURING_PAIR_G_GENERATION_PILOT     = "During Pair･(G Generation) Pilot"
    DEPLOY_DEVELOPMENT_2               = "Deploy・Development 2"
    WHEN_PAIRED_DEVELOPMENT_1          = "When Paired・Development 1"
    WHEN_PAIRED_DEVELOPMENT_3          = "When Paired・Development 3"
    WHEN_LINKED_DEVELOPMENT_2          = "When Linked・Development 2"
    WHEN_PAIRED_NEWTYPE_PILOT          = "When Paired･(Newtype) Pilot"
    DURING_PAIR_VULTURE_PILOT          = "During Pair･(Vulture) Pilot"
    WHEN_PAIRED_CYCLOPS_TEAM_PILOT     = "When Paired･(Cyclops Team) Pilot"
    DURING_PAIR_ZAFT_PILOT             = "During Pair･(ZAFT) Pilot"
    WHEN_PAIRED_X_ROUNDER_PILOT        = "When Paired･(X-Rounder) Pilot"
    WHEN_PAIRED_PURPLE_PILOT           = "When Paired･Purple Pilot"
    DURING_PAIR_CYBER_NEWTYPE_PILOT    = "During Pair･(Cyber-Newtype) Pilot"
    DURING_PAIR_LV_3_OR_LOWER_PILOT    = "During Pair･Lv.3 or Lower Pilot"
    DURING_PAIR_RED_PILOT              = "During Pair･Red Pilot"
    DURING_PAIR_NEO_ZEON_PILOT         = "During Pair･(Neo Zeon) Pilot"
    WHEN_PAIRED_OPERATION_METEOR_PILOT = "When Paired･(Operation Meteor) Pilot"
    WHEN_PAIRED_ZEON_PILOT             = "When Paired･(Zeon) Pilot"
    WHEN_PAIRED_CYBER_NEWTYPE_NEWTYPE_PILOT = (
        "When Paired･(Cyber-Newtype)/(Newtype) Pilot"
    )
    DURING_PAIR_COORDINATOR_PILOT     = "During Pair･(Coordinator) Pilot"
    WHEN_PAIRED_WHITE_BASE_TEAM_PILOT = "When Paired･(White Base Team) Pilot"