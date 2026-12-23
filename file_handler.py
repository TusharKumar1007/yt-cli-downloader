from pathlib import Path

from colorama import Fore, init

from core.links import clear_links, read_links, write_links
from core.paths import links_file_cli

init()

_LINKS = links_file_cli()


def clear_file():
    choice = input("Are you sure? type yes to confirm: ").lower()
    if choice == "yes":
        clear_links(_LINKS)
        return True
    return False


def save_links_to_text_file():
    print(f"\n\t\t{Fore.YELLOW}*****You can type (Q) to quit adding*****")
    getLink = ""
    while getLink not in ["Q", "q"]:
        getLink = input("Enter the Youtube video link: ").strip()
        if getLink not in ["q", "Q"]:
            existing = read_links(_LINKS)
            existing.append(getLink)
            write_links(_LINKS, existing)


def fetch_links_from_text_file():
    return read_links(_LINKS)
