# Lightsaber Builder: source code and build steps

This folder holds the full Python source of **LightsaberBuilder.exe** (Lightsaber Builder v1.0.4 for Crimson Desert 2.07).
The exe is a PyInstaller bundle of exactly these files plus a data folder. Nothing else is compiled into it.

## What is in here

| Path | What it is |
|---|---|
| `app/lightsaber_builder.py` | The app: Tkinter window, part picker, live preview, item-number list, and the command-line build (`--recipe`). |
| `engine/build_saber.py` | Builds one saber mod zip (DMM format) from a recipe: hilt and blade mesh, textures, animation clips, item records. |
| `engine/hilt.py`, `blade.py` | Put the hilt together from the chosen parts, and make the blade mesh. |
| `engine/pac.py`, `dds.py`, `clips.py`, `field.py`, `prefab.py`, `cdhash.py` | Writers for the game's model (.pac), texture (.dds), animation clip (.paa), item record and prefab formats, plus the game's file-name hash. |
| `engine/render.py`, `preview.py`, `livepreview.py` | Software renderer for the inventory icon, the check sheet and the live preview. |
| `LightsaberBuilder.spec` | The PyInstaller spec used for the release exe. |
| `version_info.txt` | Version resource for the exe's file properties (Windows). |
| `requirements.txt` | Python packages, with the versions used for the release. |
| `tools/unpack_base_library.py` | Release step after PyInstaller (see below). |
| `tools/npz_to_mesh.py` | One-time converter used for v1.0.1: turns the part meshes from numpy `.npz` (zip) files into plain `.mesh` files. |

What the app reads and writes:
- It reads only its own data folder.
- It writes the mod zip you ask for (by default in `Documents\Lightsaber Builder`).
- It keeps its saber list in `%APPDATA%\Lightsaber Builder\registry.json`.
- It does not touch the game folder and does not use the network.
- The only program it runs is `texconv.exe` (Microsoft DirectXTex), to compress textures.

## Data folder (not in this source folder)

The `data` folder holds the hilt part meshes and textures, the part thumbnails, the base sword templates, the animation templates and the saber sound banks (data/sounds, CC0, see its CREDITS.txt).
- Part meshes are `.mesh` files: four numpy `.npy` arrays (P, N, F, UV) written one after another, with no compression and no archive.
- This is game-derived data (converted parts and templates), not code, so it is not in the source. Get it from the release:

1. Download the release zip from the mod page (https://www.nexusmods.com/crimsondesert/mods/4827) and open `Lightsaber Builder\_internal\`.
2. Copy `_internal\data` to `data` in this folder.
3. Download `texconv.exe` from Microsoft's DirectXTex releases (https://github.com/microsoft/DirectXTex/releases) and put it at `engine\bin\texconv.exe`. The same file is also in the release at `_internal\bin\texconv.exe`.

## Build the exe

1. Install Python 3.14 (64-bit) from https://www.python.org.
2. Open a command prompt in this folder.
3. `py -3 -m pip install -r requirements.txt`
4. `py -3 -m PyInstaller --noconfirm LightsaberBuilder.spec`
5. `py -3 tools\unpack_base_library.py`
   This is a release step. It unpacks PyInstaller's `base_library.zip` (Python's own startup modules) into `_internal`, so the release has no archive inside it. The app runs the same either way.
6. The app is now in `dist\LightsaberBuilder\` (`LightsaberBuilder.exe` plus `_internal`).

## Run without building

Run `py -3 app\lightsaber_builder.py`. This needs build steps 1 to 3 and the data folder. When run from source, the saber list is kept in `app\registry.json` instead of `%APPDATA%`.

To build a saber from the command line (no window): `py -3 app\lightsaber_builder.py --recipe my_saber.json --out some_folder`
