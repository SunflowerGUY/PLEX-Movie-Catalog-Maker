# PLEX Movie Catalog Maker

Turn your Plex movie library into a **printable PDF catalog**: every poster, in alphabetical order, with a text listing at the end.

![PLEX Movie Catalog Maker (the program's heading reads PLEX Cat-a-Log)](docs/screenshot.jpg)

## What you get

![A PDF catalog of your Plex movie library, presented as movie posters and a text listing](docs/catalog-library.jpg)

![A PDF catalog of your Plex movie collections, presented as movie posters and a text listing](docs/catalog-collections.jpg)

- **Posters, A to Z.** Six across on A4 pages, each with its title and year underneath (you can switch the captions off).
- **A big letter tile** starts each alphabetical group. Titles that begin with "The" are filed under the next word, so *The Mating Season* is under **M**.
- **PDF bookmarks** for every letter and for the movie list, so you can jump straight to the **K**s.
- **A text listing** of every title and year follows the posters, in three columns.
- Page numbers ("Page 3 of 22"), the movie count and today's date on the first page.
- **A separate Collections PDF**, made every time: each of your Plex collections starts with its own poster, in a blue frame, followed by the posters of the movies in it, then a text list of every collection and its movies. Same design, same bookmarks.
- It finds your movie libraries for you, names the catalog after your Plex server, and opens the PDF when it's done.

It only reads from your own Plex server. Nothing is sent anywhere else.

## Install

### Windows
Download **PLEX-CATALOG.exe** from the [Releases](../../releases) page and run it. Or, to run the script:

```
py -m pip install customtkinter requests reportlab pillow
py "PLEX CATALOG_v1-1-W.py"
```

### Linux
Download **PLEX-CATALOG-linux** from [Releases](../../releases) (then `chmod +x PLEX-CATALOG-linux`), or run the script:

```
sudo apt install python3-tk python3-pip fonts-liberation xdg-utils
python3 -m pip install customtkinter requests reportlab pillow
./run-linux.sh
```

For the whimsical heading lettering, also `sudo apt install fonts-comic-neue`. Tested on Windows 11 and Ubuntu 24.04.

## Using it

1. Make sure **Plex Media Server is running** (the default address is `http://127.0.0.1:32400`; change it if your server is elsewhere).
2. Paste your **Plex token** (see below). It is checked automatically, and your movie libraries appear in the **Library** box.
3. Pick the library, check the **Title**, choose the **Save Folder**, then press **Create catalogs**.

You get two PDFs in that folder, named after your Plex server: the movie catalog (`__STUDIO-3-Movie-Catalog.pdf`) and the Collections PDF (`__STUDIO-3-Movie-Collections.pdf`). Both open when they are done (the Collections PDF first, then the catalog; most PDF viewers show them as tabs in one window, and the app reminds you of that once). Collections follow the order they have in Plex, and a movie that belongs to several collections appears in each. If the library has no collections, only the catalog is made. **File > Open the Collections PDF** opens it again later.

A paw-print trail fills in as the posters are collected. **Abort** stops it. Large libraries take a few minutes, because every poster is fetched from the server.

### Finding your Plex token

![Finding your Plex token](docs/find-plex-token.jpg)

The same steps are in the program under **Help > Finding your Plex token**. **Treat the token like a password**: anyone who has it can use your Plex account. If it is ever shared by mistake, sign out of all devices in your Plex account settings to make a new one.

### Remembering the token

If you tick **Remember token**, it is stored next to the program's settings. On **Windows** it is encrypted with Windows' own account-bound protection, so it only opens for your Windows account on your PC. On **Linux** it is kept in `~/.config/plex-catalog/plex-catalog-settings.json`, a file only your user can read. Leave the box unticked and nothing is saved.

## Fonts

The letter tiles use **Book Antiqua**, then **Palatino Linotype**, then **Times New Roman** (all bold) if they're installed. On Linux, **Liberation Serif**, **DejaVu Serif** or **FreeSerif** are used when those aren't there.

## Building it yourself

- **Windows:** run `build.bat`. It makes `dist\PLEX-CATALOG.exe` with PyInstaller.
- **Linux:** run `./build-linux.sh`. It makes `dist/PLEX-CATALOG-linux`, using its own private virtual environment.

The look of the program comes from `jj_storybook_ctk.py` (a bright, picture-book theme for CustomTkinter).

## About

Made by **JELLY-JAZZ SOFTWARE**. It's free. If it helps you keep your movie collection catalogued, you can [buy us a coffee](https://paypal.me/jellyjazzsoftware): any amount, any time, entirely optional.

Released under the [MIT licence](LICENSE).

Plex is a trademark of Plex, Inc. This project is not affiliated with or endorsed by Plex.
