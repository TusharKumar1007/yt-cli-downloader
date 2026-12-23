from colorama import init, Fore

from core.errors import DragonError
from core.youtube import get_available_resolutions as _get_res
from core.youtube import get_available_resolutions_fast as _get_res_fast

init()


def get_available_resolutions_fast(video_url):
    return _get_res_fast(video_url)


def get_available_resolutions(video_url):
    try:
        return _get_res(video_url)
    except DragonError:
        print(f"\n\t\t{Fore.RED}**** Invalid Url ****")
    except KeyboardInterrupt:
        print(f"\n\t\t{Fore.RED}**** Aborting ****")
    except Exception:
        print(f"\n\t\t{Fore.RED}**** Invalid Url ****")
