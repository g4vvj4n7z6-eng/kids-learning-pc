"""Tests for keeping saved Wi-Fi passwords out of Timeshift snapshots."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

from timeshift_exclude_wifi import WIFI_PATHS, main, with_wifi_excluded  # noqa: E402


def test_adds_every_wifi_path_and_keeps_existing_excludes():
    # Arrange
    config = {"exclude": ["/home/user/**", "/root/**"], "schedule_weekly": "true"}

    # Act
    updated = with_wifi_excluded(config)

    # Assert
    assert updated["exclude"] == ["/home/user/**", "/root/**", *WIFI_PATHS]
    assert updated["schedule_weekly"] == "true"


def test_does_not_change_the_config_it_was_given():
    config = {"exclude": ["/root/**"]}

    with_wifi_excluded(config)

    assert config == {"exclude": ["/root/**"]}


def test_running_twice_adds_nothing_the_second_time():
    once = with_wifi_excluded({"exclude": []})

    twice = with_wifi_excluded(once)

    assert twice == once


def test_config_without_an_exclude_list_gets_one():
    assert with_wifi_excluded({})["exclude"] == list(WIFI_PATHS)


def test_main_rewrites_the_file_with_unix_line_endings(tmp_path):
    path = tmp_path / "timeshift.json"
    path.write_text(json.dumps({"exclude": ["/root/**"], "backup_device_uuid": "abc"}), encoding="utf-8")

    status = main(path)

    assert status == 0
    assert b"\r" not in path.read_bytes()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["backup_device_uuid"] == "abc"
    assert set(WIFI_PATHS) <= set(saved["exclude"])


def test_main_reports_a_missing_file_without_creating_it(tmp_path):
    path = tmp_path / "missing.json"

    status = main(path)

    assert status == 1
    assert not path.exists()


def test_main_refuses_a_file_that_is_not_json(tmp_path):
    path = tmp_path / "timeshift.json"
    path.write_text("not json", encoding="utf-8")

    status = main(path)

    assert status == 1
    assert path.read_text(encoding="utf-8") == "not json"
