from app.phase2.roles import fit_role, skill_score


def test_skill_score_accepts_profile_objects_and_raw_values() -> None:
    assert skill_score({"score": 72}) == 72
    assert skill_score(55) == 55
    assert skill_score({"score": None}) is None


def test_fit_role_rescales_for_available_profile_skills() -> None:
    fit, used = fit_role(
        {"Backend": {"score": 60}, "DBMS": {"score": 30}, "Cloud": {"score": None}},
        {"Backend": 0.6, "DBMS": 0.4},
        target=60,
    )
    assert (fit, used) == (80, 2)


def test_fit_role_returns_no_score_without_profile_data() -> None:
    assert fit_role({}, {"Backend": 1.0}) == (None, 0)
