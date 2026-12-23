from colorama import Fore, init

from core.errors import DragonError
from core.progress import JobContext
from core.youtube import download_audio as _download_audio
from core.youtube import list_audio_streams
from cli.utility import determine_output_path

init()


def save_audio(stream_audio, output_path, yt_title):
    """Kept for compatibility; quality is selected by itag via download_audio."""
    from core.youtube import _save_audio

    return _save_audio(stream_audio, output_path, yt_title, JobContext())


def download_audio(url, default_type_choice):
    choice = (default_type_choice or "").lower()
    out = determine_output_path()
    ctx = JobContext(log=lambda m: print(m))
    if choice == "q":
        return
    try:
        if choice == "y":
            return _download_audio(url, use_default=True, output_dir=out, ctx=ctx)
        title, items = list_audio_streams(url, ctx)
        print(f"\n{Fore.GREEN}Available Audio Qualities for: {title}\n")
        for item in items:
            print(f"{Fore.YELLOW}[{item['index']}] {item['abr']} - {item['mime']} - {item['codec']}")
        selected = None
        while True:
            pick = input(f"\n{Fore.CYAN}Enter the number of the quality you want to download: ")
            if pick == "q":
                return
            try:
                selected = int(pick)
                break
            except ValueError:
                print(f"{Fore.RED}Invalid choice. Please try again.")
        return _download_audio(url, stream_index=selected, output_dir=out, ctx=ctx)
    except DragonError as exc:
        print(f"{Fore.RED}{exc}")
    except KeyboardInterrupt:
        print(f"\n\t\t{Fore.RED}**** Aborting ****")
