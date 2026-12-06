"""Tests for player role inference heuristic."""

from build_issues import NO_TANK_SIGN, TANK_ARMOR, TANK_TOOLS
from esolog_tail import PlayerInfo, infer_player_role


def test_tank_health_primary():
    p = PlayerInfo("1", "Tank", "@tank")
    p.max_health = 50000
    p.max_magicka = 20000
    p.max_stamina = 22000
    assert infer_player_role(p) == 'T'


def test_dps_stamina_primary():
    p = PlayerInfo("2", "StamDPS", "@stamdps")
    p.max_health = 20000
    p.max_magicka = 16000
    p.max_stamina = 48000
    assert infer_player_role(p) == 'D'


def test_dps_magicka_more_damage():
    p = PlayerInfo("3", "MagDPS", "@magdps")
    p.max_health = 22000
    p.max_magicka = 42000
    p.max_stamina = 18000
    assert infer_player_role(p, player_damage=100000, player_healing=5000) == 'D'


def test_healer_magicka_more_healing():
    p = PlayerInfo("4", "Healer", "@healer")
    p.max_health = 21000
    p.max_magicka = 42000
    p.max_stamina = 18000
    assert infer_player_role(p, player_damage=8000, player_healing=50000) == 'H'


def _magicka_primary():
    p = PlayerInfo("9", "Mag", "@mag")
    p.max_health = 21000
    p.max_magicka = 42000
    p.max_stamina = 18000
    return p


def test_healer_magicka_with_restoration_staff():
    # The staff decides it, even in a fight where they mostly dealt damage
    p = _magicka_primary()
    assert infer_player_role(p, player_damage=100000, player_healing=5000,
                             restoration_staff=True) == 'H'
    assert infer_player_role(p, restoration_staff=True) == 'H'


def test_magicka_without_staff_still_goes_by_healing():
    p = _magicka_primary()
    assert infer_player_role(p, player_damage=8000, player_healing=50000,
                             restoration_staff=False) == 'H'
    assert infer_player_role(p, player_damage=100000, player_healing=5000,
                             restoration_staff=False) == 'D'


def test_restoration_staff_does_not_make_a_healer_without_primary_magicka():
    tank = PlayerInfo("10", "Tank", "@tank")
    tank.max_health, tank.max_magicka, tank.max_stamina = 50000, 20000, 22000
    assert infer_player_role(tank, restoration_staff=True) == 'T'
    stam = PlayerInfo("11", "Stam", "@stam")
    stam.max_health, stam.max_magicka, stam.max_stamina = 20000, 16000, 48000
    assert infer_player_role(stam, player_healing=90000, restoration_staff=True) == 'D'


def test_tied_resources_ignore_the_staff():
    p = PlayerInfo("12", "Hybrid", "@hybrid")
    p.max_health, p.max_magicka, p.max_stamina = 30000, 31000, 29000
    assert infer_player_role(p, restoration_staff=True) == 'D'
    assert infer_player_role(p, skill_line_role='tank', restoration_staff=True) == 'T'


def test_tied_resources_fallback_tank():
    p = PlayerInfo("5", "Hybrid", "@hybrid")
    p.max_health = 30000
    p.max_magicka = 31000
    p.max_stamina = 29000
    assert infer_player_role(p, skill_line_role='tank') == 'T'


def test_tied_resources_no_fallback():
    p = PlayerInfo("6", "Hybrid", "@hybrid")
    p.max_health = 30000
    p.max_magicka = 31000
    p.max_stamina = 29000
    assert infer_player_role(p) == 'D'  # Default


def test_zero_resources():
    p = PlayerInfo("7", "New", "@new")
    assert infer_player_role(p) == 'D'


def test_zero_resources_with_skill_role():
    p = PlayerInfo("8", "New", "@new")
    assert infer_player_role(p, skill_line_role='healer') == 'H'


# Health the largest pool is a tank's with something of a tank's in the
# build (build_issues.tank_sign, issue #315)

def _health_led(health=34000, magicka=15000, stamina=32000):
    p = PlayerInfo("20", "Narrow", "@narrow")
    p.max_health, p.max_magicka, p.max_stamina = health, magicka, stamina
    return p


def test_health_led_with_a_tanks_tool_is_a_tank():
    assert infer_player_role(_health_led(), tank_sign=TANK_TOOLS) == 'T'
    # A tool outranks a restoration staff on the other bar
    assert infer_player_role(_health_led(), restoration_staff=True, tank_sign=TANK_TOOLS) == 'T'


def test_health_led_with_no_sign_is_a_damage_dealer():
    assert infer_player_role(_health_led(), tank_sign=NO_TANK_SIGN) == 'D'
    # However far health leads, and whichever pool comes next
    assert infer_player_role(_health_led(50000, 20000, 22000), tank_sign=NO_TANK_SIGN) == 'D'
    assert infer_player_role(_health_led(34000, 32000, 15000), tank_sign=NO_TANK_SIGN) == 'D'
    # A pool level with health reads as health did
    assert infer_player_role(_health_led(34000, 15000, 34000), tank_sign=NO_TANK_SIGN) == 'D'
    assert infer_player_role(_health_led(34000, 15000, 34000), tank_sign=TANK_TOOLS) == 'T'


def test_health_led_with_no_sign_and_a_restoration_staff_is_a_healer():
    # Whichever of magicka and stamina is the larger
    for pools in ((34000, 32000, 15000), (34000, 15000, 32000)):
        assert infer_player_role(_health_led(*pools), restoration_staff=True,
                                 tank_sign=NO_TANK_SIGN) == 'H'


def test_more_healing_than_damage_alone_is_no_healer_under_health():
    p = _health_led(34000, 32000, 15000)
    assert infer_player_role(p, player_damage=0, player_healing=9000,
                             tank_sign=NO_TANK_SIGN) == 'D'


def test_health_led_in_a_tanks_armor_alone_is_a_tank_unless_a_healer():
    assert infer_player_role(_health_led(), tank_sign=TANK_ARMOR) == 'T'
    assert infer_player_role(_health_led(), restoration_staff=True, tank_sign=TANK_ARMOR) == 'H'


def test_a_build_that_cannot_say_reads_by_the_pool_alone():
    # No sign passed, or a build the log does not hold (None): as before
    assert infer_player_role(_health_led()) == 'T'
    assert infer_player_role(_health_led(), tank_sign=None) == 'T'
    assert infer_player_role(_health_led(), restoration_staff=True, tank_sign=None) == 'T'


def test_the_sign_is_asked_of_the_health_pool_only():
    stam = PlayerInfo("21", "Stam", "@stam")
    stam.max_health, stam.max_magicka, stam.max_stamina = 20000, 16000, 48000
    mag = _magicka_primary()
    for sign in (TANK_TOOLS, TANK_ARMOR, NO_TANK_SIGN, None):
        assert infer_player_role(stam, tank_sign=sign) == 'D'
        assert infer_player_role(mag, restoration_staff=True, tank_sign=sign) == 'H'
        assert infer_player_role(mag, player_damage=9, player_healing=1, tank_sign=sign) == 'D'


def test_level_pools_and_no_pools_go_by_the_skills_whatever_the_sign():
    level = PlayerInfo("22", "Hybrid", "@hybrid")
    level.max_health, level.max_magicka, level.max_stamina = 31000, 30000, 29000
    unread = PlayerInfo("23", "New", "@new")
    for sign in (TANK_TOOLS, TANK_ARMOR, NO_TANK_SIGN, None):
        assert infer_player_role(level, skill_line_role='tank', tank_sign=sign) == 'T'
        assert infer_player_role(level, skill_line_role='dps', tank_sign=sign) == 'D'
        assert infer_player_role(level, tank_sign=sign) == 'D'
        assert infer_player_role(unread, skill_line_role='tank', tank_sign=sign) == 'T'
        assert infer_player_role(unread, tank_sign=sign) == 'D'
