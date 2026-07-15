"""
Downloader YouTube / YouTube Music per Windows 11.
Scarica video (MP4) o audio MP3 HD senza installare FFmpeg nel sistema.
"""

import os
import re
import shutil
import sys
import threading
import tkinter as tk
from tkinter import filedialog, font as tkfont

import static_ffmpeg
import yt_dlp


def _app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = _app_dir()
DEFAULT_DOWNLOAD_DIR = os.path.join(APP_DIR, "downloads")

_YOUTUBE_URL_RE = re.compile(
    r"^(https?://)?(www\.|music\.)?(youtube\.com|youtu\.be)/",
    re.IGNORECASE,
)

PLACEHOLDER = "https://music.youtube.com/watch?v=..."


def is_youtube_url(url: str) -> bool:
    return bool(_YOUTUBE_URL_RE.match(url.strip()))


def _ffmpeg_location() -> str:
    static_ffmpeg.add_paths()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg non disponibile. Reinstalla static-ffmpeg.")
    return os.path.dirname(ffmpeg)


def download_media(url: str, mode: str, download_dir: str) -> tuple[str, str]:
    """Scarica video MP4 o MP3 HD. Restituisce (percorso, titolo)."""
    url = url.strip()
    if not is_youtube_url(url):
        raise ValueError("Incolla un link valido di YouTube o YouTube Music.")

    os.makedirs(download_dir, exist_ok=True)
    ffmpeg = _ffmpeg_location()
    outtmpl = os.path.join(download_dir, "%(title)s.%(ext)s")

    if mode == "mp3":
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "320",
                }
            ],
            "ffmpeg_location": ffmpeg,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
        }
    else:
        ydl_opts = {
            "format": "bv*+ba/b",
            "merge_output_format": "mp4",
            "outtmpl": outtmpl,
            "ffmpeg_location": ffmpeg,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
        }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title") or "download"
        base = os.path.splitext(ydl.prepare_filename(info))[0]

    if mode == "mp3":
        path = base + ".mp3"
    else:
        path = base + ".mp4"
        if not os.path.isfile(path):
            # Alcuni download restano con estensione originale
            for ext in (".mkv", ".webm", ".mp4"):
                candidate = base + ext
                if os.path.isfile(candidate):
                    path = candidate
                    break

    if not os.path.isfile(path):
        raise FileNotFoundError("Download completato ma file non trovato.")

    return path, title


class YoutubeDownloaderApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("YouTube Downloader")
        self.root.geometry("560x420")
        self.root.minsize(480, 380)
        self.root.configure(bg="#1e1e2e")

        self._busy = False
        self._mode = tk.StringVar(value="mp3")
        self._download_dir = DEFAULT_DOWNLOAD_DIR

        title_font = tkfont.Font(family="Segoe UI", size=16, weight="bold")
        label_font = tkfont.Font(family="Segoe UI", size=11)
        status_font = tkfont.Font(family="Segoe UI", size=10, slant="italic")

        tk.Label(
            root,
            text="YouTube / YouTube Music Downloader",
            font=title_font,
            bg="#1e1e2e",
            fg="#cdd6f4",
        ).pack(pady=(24, 12))

        url_frame = tk.Frame(root, bg="#1e1e2e")
        url_frame.pack(pady=4, padx=24, fill=tk.X)

        self.entry_url = tk.Entry(
            url_frame,
            font=label_font,
            bg="#313244",
            fg="#6c7086",
            insertbackground="#cdd6f4",
            relief=tk.FLAT,
        )
        self.entry_url.pack(fill=tk.X, ipady=8)
        self.entry_url.insert(0, PLACEHOLDER)
        self.entry_url.bind("<FocusIn>", self._clear_url_placeholder)
        self.entry_url.bind("<FocusOut>", self._restore_url_placeholder)
        self.entry_url.bind("<Return>", lambda _e: self._start_download())

        tk.Label(
            root,
            text="Incolla un link YouTube o YouTube Music",
            font=status_font,
            bg="#1e1e2e",
            fg="#585b70",
        ).pack(pady=(4, 10))

        folder_frame = tk.Frame(root, bg="#1e1e2e")
        folder_frame.pack(pady=4, padx=24, fill=tk.X)

        self.lbl_folder = tk.Label(
            folder_frame,
            text=self._download_dir,
            font=status_font,
            bg="#313244",
            fg="#a6adc8",
            anchor="w",
            padx=8,
            pady=6,
            wraplength=380,
            justify=tk.LEFT,
        )
        self.lbl_folder.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self.btn_choose_folder = tk.Button(
            folder_frame,
            text="Scegli cartella",
            font=label_font,
            bg="#cba6f7",
            fg="#1e1e2e",
            activebackground="#b4befe",
            activeforeground="#1e1e2e",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._choose_folder,
        )
        self.btn_choose_folder.pack(side=tk.RIGHT)

        mode_frame = tk.Frame(root, bg="#1e1e2e")
        mode_frame.pack(pady=(12, 4))

        tk.Radiobutton(
            mode_frame,
            text="MP3 HD (320 kbps)",
            variable=self._mode,
            value="mp3",
            font=label_font,
            bg="#1e1e2e",
            fg="#cdd6f4",
            selectcolor="#313244",
            activebackground="#1e1e2e",
            activeforeground="#cdd6f4",
            highlightthickness=0,
        ).pack(side=tk.LEFT, padx=12)

        tk.Radiobutton(
            mode_frame,
            text="Video (MP4 HD)",
            variable=self._mode,
            value="video",
            font=label_font,
            bg="#1e1e2e",
            fg="#cdd6f4",
            selectcolor="#313244",
            activebackground="#1e1e2e",
            activeforeground="#cdd6f4",
            highlightthickness=0,
        ).pack(side=tk.LEFT, padx=12)

        btn_frame = tk.Frame(root, bg="#1e1e2e")
        btn_frame.pack(pady=18)

        self.btn_download = tk.Button(
            btn_frame,
            text="Scarica",
            font=label_font,
            bg="#89b4fa",
            fg="#1e1e2e",
            activebackground="#74c7ec",
            activeforeground="#1e1e2e",
            relief=tk.FLAT,
            padx=28,
            pady=10,
            cursor="hand2",
            command=self._start_download,
        )
        self.btn_download.pack(side=tk.LEFT, padx=6)

        self.btn_folder = tk.Button(
            btn_frame,
            text="Apri cartella",
            font=label_font,
            bg="#313244",
            fg="#cdd6f4",
            activebackground="#45475a",
            activeforeground="#cdd6f4",
            relief=tk.FLAT,
            padx=16,
            pady=10,
            cursor="hand2",
            command=self._open_folder,
        )
        self.btn_folder.pack(side=tk.LEFT, padx=6)

        self.lbl_file = tk.Label(
            root,
            text="",
            font=label_font,
            bg="#1e1e2e",
            fg="#a6adc8",
            wraplength=500,
        )
        self.lbl_file.pack(pady=(8, 4))

        self.lbl_status = tk.Label(
            root,
            text="",
            font=status_font,
            bg="#1e1e2e",
            fg="#f9e2af",
            wraplength=500,
        )
        self.lbl_status.pack(pady=(4, 0))

    def _url_is_placeholder(self) -> bool:
        return self.entry_url.get().strip() == PLACEHOLDER

    def _clear_url_placeholder(self, _event: tk.Event) -> None:
        if self._url_is_placeholder():
            self.entry_url.delete(0, tk.END)
            self.entry_url.config(fg="#cdd6f4")

    def _restore_url_placeholder(self, _event: tk.Event) -> None:
        if not self.entry_url.get().strip():
            self.entry_url.insert(0, PLACEHOLDER)
            self.entry_url.config(fg="#6c7086")

    def _get_url(self) -> str:
        url = self.entry_url.get().strip()
        if self._url_is_placeholder() or not url:
            return ""
        return url

    def _set_busy(self, status: str) -> None:
        self._busy = True
        self.btn_download.config(state=tk.DISABLED)
        self.btn_choose_folder.config(state=tk.DISABLED)
        self.entry_url.config(state=tk.DISABLED)
        self.lbl_status.config(text=status, fg="#f9e2af")
        self.lbl_file.config(text="")

    def _set_idle(self) -> None:
        self._busy = False
        self.btn_download.config(state=tk.NORMAL)
        self.btn_choose_folder.config(state=tk.NORMAL)
        self.entry_url.config(state=tk.NORMAL)

    def _choose_folder(self) -> None:
        if self._busy:
            return
        chosen = filedialog.askdirectory(
            title="Scegli cartella di download",
            initialdir=self._download_dir,
        )
        if chosen:
            self._download_dir = chosen
            self.lbl_folder.config(text=chosen)

    def _open_folder(self) -> None:
        os.makedirs(self._download_dir, exist_ok=True)
        os.startfile(self._download_dir)

    def _start_download(self) -> None:
        if self._busy:
            return

        url = self._get_url()
        if not url:
            self.lbl_status.config(
                text="Incolla un link YouTube Music o YouTube.",
                fg="#f38ba8",
            )
            return
        if not is_youtube_url(url):
            self.lbl_status.config(
                text="Link non valido. Usa un URL YouTube Music o YouTube.",
                fg="#f38ba8",
            )
            return

        mode = self._mode.get()
        label = "MP3 HD" if mode == "mp3" else "video"
        download_dir = self._download_dir
        self._set_busy(f"Download {label} in corso...")

        thread = threading.Thread(
            target=self._download_worker,
            args=(url, mode, download_dir),
            daemon=True,
        )
        thread.start()

    def _download_worker(self, url: str, mode: str, download_dir: str) -> None:
        try:
            path, title = download_media(url, mode, download_dir)
            self.root.after(0, lambda p=path, t=title: self._on_success(p, t))
        except Exception as exc:
            message = str(exc)
            self.root.after(0, lambda msg=message: self._on_error(msg))

    def _on_success(self, path: str, title: str) -> None:
        self._set_idle()
        self.lbl_file.config(text=os.path.basename(path))
        self.lbl_status.config(
            text=f"Download completato: {title}",
            fg="#a6e3a1",
        )

    def _on_error(self, message: str) -> None:
        self._set_idle()
        self.lbl_file.config(text="")
        self.lbl_status.config(text=message, fg="#f38ba8")


def main() -> None:
    root = tk.Tk()
    YoutubeDownloaderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
