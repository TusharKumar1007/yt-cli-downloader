from colorama import Fore, init

from core.errors import DragonError
from core.paths import temp_links_file_cli
from core.progress import JobContext
from core.youtube import download_video_fast, download_video_more_res
from cli.utility import determine_output_path

init()


def _cli_ctx():
    return JobContext(log=lambda m: print(m))


def download_video_with_user_choice_single_fast(video_url, resolution):
    try:
        return download_video_fast(
            video_url,
            resolution,
            output_dir=determine_output_path(),
            temp_links_path=temp_links_file_cli(),
            ctx=_cli_ctx(),
        )
    except KeyboardInterrupt:
        print(f"\n\t\t{Fore.RED}**** Aborting ****")
        return None
    except DragonError as exc:
        print(f"\n{Fore.RED}{exc}")
        return "No title", 404
    except Exception:
        return None


def download_video_with_user_choice_single(video_url, resolution):
    try:
        return download_video_more_res(
            video_url,
            resolution,
            output_dir=determine_output_path(),
            temp_links_path=temp_links_file_cli(),
            ctx=_cli_ctx(),
        )
    except KeyboardInterrupt:
        print(f"\n\t\t{Fore.RED}**** Aborting ****")
        return None
    except DragonError as exc:
        print(f"\n\t\t{Fore.RED}**** {exc} ****")
        return None
    except Exception as e:
        print("Error:", e)
        return None
