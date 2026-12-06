"""Read the real Cinnamon menu and list the learning folders; flag any entry whose page or program is missing."""
import os
import re
import shutil
import sys

import gi

import learning_menus

gi.require_version("CMenu", "3.0")
from gi.repository import CMenu  # noqa: E402

FOLDERS = set(sys.argv[1:]) or {f.name for f in learning_menus.FOLDERS}


def entry_ok(command: str) -> bool:
    page = re.search(r'file://([^"\s]+(?: [^"\s]+)*)"', command)
    if page:
        return os.path.exists(page.group(1))
    program = command.split()[0]
    return bool(shutil.which(program)) or os.path.exists(program)


def main() -> None:
    tree = CMenu.Tree.new("cinnamon-applications.menu", CMenu.TreeFlags.NONE)
    tree.load_sync()
    folders = tree.get_root_directory().iter()
    while (kind := folders.next()) != CMenu.TreeItemType.INVALID:
        if kind != CMenu.TreeItemType.DIRECTORY or folders.get_directory().get_name() not in FOLDERS:
            continue
        folder = folders.get_directory()
        entries, problems = folder.iter(), []
        count = 0
        while (sub := entries.next()) != CMenu.TreeItemType.INVALID:
            if sub == CMenu.TreeItemType.ENTRY:
                info = entries.get_entry().get_app_info()
                count += 1
                if not entry_ok(info.get_commandline()):
                    problems.append(info.get_name())
        print(f"{folder.get_name()}: {count} entries, {len(problems)} missing {problems or ''}")


if __name__ == "__main__":
    main()
