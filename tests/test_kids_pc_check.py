"""Tests for the parts of the safety self-check that judge SSH."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import kids_pc_check as check  # noqa: E402


def fake_systemctl(active_units):
    def run(args):
        if args[:2] == ["systemctl", "is-active"]:
            return "active" if args[2] in active_units else "inactive"
        return ""
    return run


def test_ssh_started_on_demand_counts_as_up_while_its_socket_listens(monkeypatch):
    monkeypatch.setattr(check, "run", fake_systemctl({"ssh.socket"}))

    assert check.is_up("ssh") is True


def test_ssh_is_down_when_neither_service_nor_socket_is_active(monkeypatch):
    monkeypatch.setattr(check, "run", fake_systemctl(set()))

    assert check.is_up("ssh") is False


def test_an_ordinary_service_needs_its_own_unit_active(monkeypatch):
    monkeypatch.setattr(check, "run", fake_systemctl({"ssh.socket"}))

    assert check.is_up("earlyoom") is False


def test_unreadable_ssh_settings_are_not_reported_as_accepting_passwords(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "run", lambda args: "")
    monkeypatch.setattr(check, "SSHD_RUNTIME_DIR", tmp_path / "sshd")

    ok, message = check.check_ssh()

    assert ok is False
    assert "could not read" in message
    assert (tmp_path / "sshd").is_dir(), "sshd -T needs this folder, which is missing until the first login"


def test_keys_only_settings_pass(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "run", lambda args: "port 22\npasswordauthentication no\n")
    monkeypatch.setattr(check, "SSHD_RUNTIME_DIR", tmp_path / "sshd")

    assert check.check_ssh() == (True, "SSH keys only")


def test_password_logins_are_a_problem(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "run", lambda args: "port 22\npasswordauthentication yes\n")
    monkeypatch.setattr(check, "SSHD_RUNTIME_DIR", tmp_path / "sshd")

    assert check.check_ssh() == (False, "SSH accepts passwords")


def test_library_still_building_its_catalogue_counts_as_up(monkeypatch):
    monkeypatch.setattr(check, "run", lambda args: "activating" if args[2] == "kiwix-library" else "inactive")

    assert check.is_up("kiwix-library") is True
    assert check.is_up("earlyoom") is False


def display_files(tmp_path, grub_line, firmware=True):
    grub = tmp_path / "60-kids-display.cfg"
    if grub_line is not None:
        grub.write_text(grub_line, encoding="utf-8")
    profile = tmp_path / "kids-display.bin"
    if firmware:
        profile.write_bytes(bytes(256))
    return grub, profile


def test_no_display_lock_is_a_problem(monkeypatch, tmp_path):
    grub, profile = display_files(tmp_path, None, firmware=False)
    monkeypatch.setattr(check, "DISPLAY_GRUB_FILE", grub)
    monkeypatch.setattr(check, "DISPLAY_PROFILE", profile)

    ok, message = check.check_display("quiet splash")

    assert ok is False
    assert "install_display_lock.sh" in message


def test_display_lock_installed_and_active_passes(monkeypatch, tmp_path):
    grub, profile = display_files(tmp_path, "x")
    monkeypatch.setattr(check, "DISPLAY_GRUB_FILE", grub)
    monkeypatch.setattr(check, "DISPLAY_PROFILE", profile)

    ok, message = check.check_display(
        "ro quiet drm.edid_firmware=HDMI-A-2:edid/kids-display.bin video=HDMI-A-2:1920x1080@60D")

    assert ok is True
    assert "1920x1080" in message


def test_display_lock_installed_but_not_in_this_start_is_a_problem(monkeypatch, tmp_path):
    grub, profile = display_files(tmp_path, "x")
    monkeypatch.setattr(check, "DISPLAY_GRUB_FILE", grub)
    monkeypatch.setattr(check, "DISPLAY_PROFILE", profile)

    ok, message = check.check_display("ro quiet splash")

    assert ok is False
    assert "restart" in message


def test_display_lock_without_its_profile_file_is_a_problem(monkeypatch, tmp_path):
    grub, profile = display_files(tmp_path, "x", firmware=False)
    monkeypatch.setattr(check, "DISPLAY_GRUB_FILE", grub)
    monkeypatch.setattr(check, "DISPLAY_PROFILE", profile)

    ok, _ = check.check_display("drm.edid_firmware=HDMI-A-2:edid/kids-display.bin video=HDMI-A-2:1920x1080@60D")

    assert ok is False
