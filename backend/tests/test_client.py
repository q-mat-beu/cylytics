"""Tests for GarminConnectSource methods, exercised with a fake inner client.

We bypass __init__ (which needs real OAuth tokens) via object.__new__ and inject
a fake `_client`, so the zip-handling and profile-parsing logic is covered without
a live Garmin connection.
"""

import io
import zipfile

import pytest

from app.garmin.client import GarminConnectSource, is_cycling


def make_source(fake_client) -> GarminConnectSource:
    src = object.__new__(GarminConnectSource)
    src._client = fake_client
    return src


class FakeInnerClient:
    def __init__(self, zip_bytes=None, profile=None, raise_profile=False):
        self._zip = zip_bytes
        self._profile = profile or {}
        self._raise_profile = raise_profile

    def download_activity(self, activity_id, dl_fmt=None):
        return self._zip

    def get_userprofile_settings(self):
        if self._raise_profile:
            raise RuntimeError("api down")
        return self._profile


def zip_with(names_to_content: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in names_to_content.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_download_fit_extracts_fit_from_zip():
    src = make_source(FakeInnerClient(zip_bytes=zip_with({"12345.fit": b"FIT-DATA"})))
    assert src.download_fit(12345) == b"FIT-DATA"


def test_download_fit_picks_fit_among_other_files():
    src = make_source(
        FakeInnerClient(zip_bytes=zip_with({"readme.txt": b"x", "ride.FIT": b"REAL"}))
    )
    assert src.download_fit(1) == b"REAL"


def test_download_fit_raises_when_no_fit_in_zip():
    src = make_source(FakeInnerClient(zip_bytes=zip_with({"notes.txt": b"x"})))
    with pytest.raises(ValueError, match="no .fit file"):
        src.download_fit(7)


def test_get_athlete_profile_parses_settings():
    src = make_source(FakeInnerClient(profile={"userData": {"weight": 70000.0, "gender": "MALE"}}))
    assert src.get_athlete_profile() == {"weight_kg": 70.0, "sex": "male"}


def test_get_athlete_profile_swallows_errors():
    src = make_source(FakeInnerClient(raise_profile=True))
    assert src.get_athlete_profile() == {}


def test_is_cycling_classifies_type_keys():
    assert is_cycling({"activityType": {"typeKey": "gravel_cycling"}})
    assert not is_cycling({"activityType": {"typeKey": "running"}})
    assert not is_cycling({})
