"""Build an SD-card archive from the application, its artwork and one sample book."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "YZ_K230_Ocean_SD.zip"

# A working directory can contain device screenshots, network profiles and books.
# Select release assets by name so that none of those files end up in the ZIP.
ASSETS = ["deepseek.der", "dify.der", "pet.rle", "PET-CREDITS.txt", "dawn_pier.jpg", "night_pier.jpg"]
ASSETS += [f"pet{i:03}.jpg" for i in range(80)]


def package_files():
    board = ROOT / "board"
    files = {"main.py": ROOT / "main.py", "books/山湖来信.txt": ROOT / "books" / "山湖来信.txt"}
    for path in sorted(board.glob("*.py")):
        files["kdesk/" + path.name] = path
    for path in sorted((board / "apps").glob("app_*.py")):
        files["kdesk/apps/" + path.name] = path
    for name in ASSETS:
        files["kdesk/" + name] = board / name
    return files


def pack():
    files = package_files()
    required = {
        "kdesk/desktop.py", "kdesk/desk_ui.py", "kdesk/pet_frames.py",
        "kdesk/deepseek.py", "kdesk/voice_input.py", "kdesk/translate.py",
        "kdesk/weather.py", "kdesk/weather_app.py", "kdesk/weather_cities.py", "kdesk/dify.der",
        "kdesk/pet_commands.py", "kdesk/pier.py", "kdesk/whale.py", "kdesk/ocean_chat.py", "kdesk/sea.py",
        "kdesk/ai_view.py", "kdesk/ai_objects.py", "kdesk/ai_hands.py",
        "kdesk/ai_faces.py", "kdesk/connectivity.py", "kdesk/kpu_test.py",
        "kdesk/ocean_test.py", "kdesk/apps/app_counter.py",
        "kdesk/apps/app_gomoku.py", "kdesk/apps/app_snake.py",
    }
    missing = required.difference(files)
    for name, source in files.items():
        if not source.is_file() or source.is_symlink():
            missing.add(name)
    if missing:
        raise FileNotFoundError(", ".join(sorted(missing)))

    temporary = PACKAGE.with_suffix(".zip.installing")
    try:
        with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
            for name, source in files.items():
                archive.write(source, name)
        with ZipFile(temporary) as archive:
            if archive.testzip() or set(archive.namelist()) != set(files):
                raise RuntimeError("Archive verification failed")
        temporary.replace(PACKAGE)
    finally:
        temporary.unlink(missing_ok=True)
    print(PACKAGE, len(files), "files")


if __name__ == "__main__":
    pack()
