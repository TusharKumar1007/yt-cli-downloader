from colorama import Fore, init

from core.errors import DragonError
from core.ffmpeg_ops import combine_video_audio, convert_mp4_to_mp3 as _convert
from core.ffmpeg_ops import delete_files_with_name as _delete
from core.ffmpeg_ops import open_mp4_file as _open
from core.ffmpeg_ops import uptune_mp3 as _uptune
from core.paths import default_output_dir
from cli.file_picker import file_gui_selection

init()


def combine(video, audio):
    dest = combine_video_audio(video, audio, str(default_output_dir()))
    print(f"\n\t\t{Fore.MAGENTA}**** Sucessfully Combined Audio And Video ****")
    return dest


def mp4_to_mp3(file_path, file_name="audio.mp3"):
    if not file_path or not str(file_path).strip():
        return print("\n\t\t**** No file Selected ****\n")

    user_option = [
        "Convert with high speed,same quality as in video",
        "Convert to best quality 320Kpbs",
    ]
    print("\n")
    for index, choice in enumerate(user_option):
        print(f"\t\t{Fore.CYAN}{index+1} --> {Fore.GREEN}{choice}")
    print("\n")

    user_choice = ""
    while user_choice not in ["1", "2"]:
        user_choice = input("Enter Your choice, press q to exit: ").strip()
        if user_choice.lower() == "q":
            return

    output_filename = input(
        "Enter name for audio file, press enter to auto detect file name: "
    ).strip()
    try:
        dest = _convert(
            file_path,
            output_filename or file_name,
            high_quality=user_choice == "2",
            output_dir=determine_output_path(),
        )
        print(f"{Fore.CYAN}Conversion completed successfully!")
        return dest
    except KeyboardInterrupt:
        print(f"\n\t\t{Fore.RED}**** Aborting ****")
    except DragonError as exc:
        print(f"{Fore.RED}{exc}")
    except Exception as e:
        print(f"{Fore.RED}An error occurred: {e}")


def open_mp4_file(file_path):
    _open(file_path)


def delete_files_with_name(downloads_folder, file_prefix):
    _delete(downloads_folder, file_prefix)


def determine_output_path():
    return str(default_output_dir())


def uptune_audio():
    print("\n\tPlease select the file from gui")
    (full_path, file_name) = file_gui_selection("*.mp3")
    try:
        dest = _uptune(full_path, determine_output_path())
        print(f"{Fore.GREEN}✅ File re-encoded to 192k and saved at: {dest}")
        return dest
    except FileNotFoundError as e:
        print(e)
    except DragonError as e:
        print(f"\t{Fore.RED}❌ {e}")
    except Exception as e:
        print(f"{Fore.RED}❌ FFmpeg error:", e)
