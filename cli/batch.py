from colorama import Fore, init

from core.errors import DragonError
from core.links import read_links
from core.paths import links_file_cli
from core.progress import JobContext
from core.text import normalize_resolution
from core.youtube import download_batch_videos
from cli.utility import determine_output_path

init()


def fetch_links_from_text_file():
    return read_links(links_file_cli())


def download_video_with_user_choice_batch(video_url, output_path, default_res):
    from cli.downloader import download_video_with_user_choice_single_fast

    return download_video_with_user_choice_single_fast(video_url, default_res)


def download_batch(yt_link_list, default_res="720p"):
    if len(yt_link_list) == 0:
        raise Exception
    resolution = input(
        f"Enter resolution 360, 480, 720 or 1080 press enter to download in {default_res}:  "
    ).strip()
    if resolution in ["360", "480", "720", "1080"]:
        default_res = resolution + "p"
    else:
        default_res = normalize_resolution(default_res, "720p")
    print(
        f"\n\t\t{Fore.CYAN}**** Number of Videos at {default_res} to be Downloaded: {len(yt_link_list)} ****"
    )
    try:
        download_batch_videos(
            yt_link_list,
            default_res,
            output_dir=determine_output_path(),
            ctx=JobContext(log=lambda m: print(m)),
        )
    except DragonError as exc:
        print(f"{Fore.RED}{exc}")
