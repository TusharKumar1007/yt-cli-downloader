import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["CUDA_VISIBLE_DEVICES"] = ""

from colorama import Fore, init

from cli.audio import download_audio
from cli.batch import download_batch
from core.errors import DragonError
from core.playlist import fetch_playlist_urls
from core.progress import JobContext

init()


def download_playlist():
    option_list = ["Audio", "Video"]
    for i, option in enumerate(option_list, start=1):
        print(f"\t\t{i} --> {option} ")

    user_input = input("Enter your choice (1 for Audio, 2 for Video): ").strip()
    if user_input not in ["1", "2"]:
        print(f"\t\t{Fore.RED}**** Invalid choice ****\n")
        return

    user_link = input("Enter the playlist URL: ").strip()
    ctx = JobContext(log=lambda m: print(m))
    try:
        link_list = fetch_playlist_urls(user_link, ctx)
        if user_input == "1":
            for url in link_list:
                download_audio(url, "y")
        elif user_input == "2":
            download_batch(link_list)
        print(f"{Fore.GREEN}Download complete!{Fore.RESET}")
    except DragonError as e:
        print(f"{Fore.RED}{e}{Fore.RESET}")
    except Exception as e:
        print(f"{Fore.RED}An error occurred while processing the playlist: {e}{Fore.RESET}")
