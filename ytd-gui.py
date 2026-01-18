import yt_dlp
import threading
import json
import re
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

# Try to import customtkinter for modern UI, fallback to standard tkinter
try:
    import customtkinter as ctk
    CTK_AVAILABLE = True
except ImportError:
    CTK_AVAILABLE = False
    print("Note: Install 'customtkinter' for a modern UI: pip install customtkinter")


# ============== Configuration ==============
CONFIG_PATH = Path.home() / ".ytd-gui-config.json"
HISTORY_PATH = Path.home() / ".ytd-gui-history.json"

DEFAULT_CONFIG = {
    "output_dir": str(Path.home() / "Downloads" / "YouTube"),
    "quality": "best",
    "audio_only": False,
    "audio_format": "mp3",
    "audio_quality": "192",
    "subtitles": False,
    "thumbnail": False,
    "theme": "dark",
}


def load_config() -> dict:
    """Load configuration from file."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return {**DEFAULT_CONFIG, **json.load(f)}
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> None:
    """Save configuration to file."""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except Exception as e:
        print(f"Failed to save config: {e}")


def load_history() -> list:
    """Load download history."""
    if HISTORY_PATH.exists():
        try:
            with open(HISTORY_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_to_history(url: str, title: str, output_path: str) -> None:
    """Save download to history."""
    history = load_history()
    history.append({
        "url": url,
        "title": title,
        "path": output_path,
        "date": datetime.now().isoformat(),
    })
    history = history[-100:]  # Keep last 100
    try:
        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)
    except Exception:
        pass


def is_valid_url(url: str) -> bool:
    """Check if URL is a valid YouTube URL."""
    pattern = r'(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+'
    return bool(re.match(pattern, url))


# ============== Downloader Class ==============
class YouTubeDownloader:
    """Handles all download operations."""
    
    def __init__(self, progress_callback: Callable = None, log_callback: Callable = None):
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        self.is_cancelled = False
        
    def log(self, message: str):
        """Log a message."""
        if self.log_callback:
            self.log_callback(message)
        print(message)
    
    def progress_hook(self, d: dict):
        """Handle download progress updates."""
        if self.is_cancelled:
            raise Exception("Download cancelled by user")
            
        if d["status"] == "downloading":
            percent_str = d.get("_percent_str", "0%").strip()
            speed = d.get("_speed_str", "N/A")
            eta = d.get("_eta_str", "N/A")
            
            # Extract numeric percentage
            try:
                percent = float(percent_str.replace("%", ""))
            except:
                percent = 0
            
            if self.progress_callback:
                self.progress_callback(percent, f"Downloading: {percent_str} | Speed: {speed} | ETA: {eta}")
                
        elif d["status"] == "finished":
            if self.progress_callback:
                self.progress_callback(100, "Processing file...")
    
    def get_video_info(self, url: str) -> Optional[dict]:
        """Get video information without downloading."""
        self.log(f"Fetching info for: {url}")
        
        ydl_opts = {"quiet": True, "no_warnings": True}
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return info
        except Exception as e:
            self.log(f"[ERROR] {e}")
            return None
    
    def download(self, url: str, output_dir: str, quality: str = "best",
                 audio_only: bool = False, audio_format: str = "mp3",
                 audio_quality: str = "192", subtitles: bool = False,
                 thumbnail: bool = False) -> bool:
        """Download a video or playlist."""
        
        self.is_cancelled = False
        output_path = Path(output_dir).resolve()
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Output template
        outtmpl = str(output_path / "%(playlist_title)s" / "%(title)s.%(ext)s")
        
        # Build format options
        if audio_only:
            format_opts = {
                "format": "bestaudio/best",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": audio_format,
                    "preferredquality": audio_quality,
                }],
            }
        else:
            quality_formats = {
                "best": "bestvideo+bestaudio/best",
                "2160p": "bestvideo[height<=2160]+bestaudio/best[height<=2160]",
                "1440p": "bestvideo[height<=1440]+bestaudio/best[height<=1440]",
                "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
                "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
                "360p": "bestvideo[height<=360]+bestaudio/best[height<=360]",
            }
            format_opts = {
                "format": quality_formats.get(quality, quality_formats["best"]),
                "merge_output_format": "mp4",
            }
        
        ydl_opts = {
            **format_opts,
            "outtmpl": outtmpl,
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [self.progress_hook],
            "ignoreerrors": True,
            "retries": 5,
            "fragment_retries": 5,
            "continuedl": True,
        }
        
        if subtitles:
            ydl_opts.update({
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": ["en", "ar", "es", "fr", "de"],
            })
        
        if thumbnail:
            ydl_opts["writethumbnail"] = True
        
        try:
            self.log(f"Starting download: {url}")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Get info first
                info = ydl.extract_info(url, download=False)
                
                if info:
                    title = info.get("title", "Unknown")
                    if "entries" in info:
                        entries = [e for e in info.get("entries", []) if e]
                        self.log(f"Playlist: {info.get('title', 'Unknown')}")
                        self.log(f"Total videos: {len(entries)}")
                    else:
                        self.log(f"Video: {title}")
                        duration = info.get("duration", 0)
                        if duration:
                            mins, secs = divmod(duration, 60)
                            self.log(f"Duration: {int(mins)}:{int(secs):02d}")
                
                # Download
                ydl.download([url])
                
                self.log(f"[OK] Download complete!")
                self.log(f"Saved to: {output_path}")
                
                # Save to history
                if info:
                    save_to_history(url, info.get("title", "Unknown"), str(output_path))
                
                return True
                
        except Exception as e:
            if "cancelled" in str(e).lower():
                self.log("[WARNING] Download cancelled")
            else:
                self.log(f"[ERROR] {e}")
            return False
    
    def cancel(self):
        """Cancel the current download."""
        self.is_cancelled = True


# ============== Modern GUI with CustomTkinter ==============
if CTK_AVAILABLE:
    
    class ModernYouTubeDownloaderGUI(ctk.CTk):
        """Modern GUI using CustomTkinter."""
        
        def __init__(self):
            super().__init__()
            
            # Load config
            self.config = load_config()
            
            # Set theme
            ctk.set_appearance_mode(self.config.get("theme", "dark"))
            ctk.set_default_color_theme("blue")
            
            # Window setup
            self.title("YouTube Downloader")
            self.geometry("800x700")
            self.minsize(700, 600)
            
            # Downloader
            self.downloader = YouTubeDownloader(
                progress_callback=self.update_progress,
                log_callback=self.log_message
            )
            self.download_thread = None
            
            # Create UI
            self.create_widgets()
            
            # Center window
            self.center_window()
        
        def center_window(self):
            """Center the window on screen."""
            self.update_idletasks()
            width = self.winfo_width()
            height = self.winfo_height()
            x = (self.winfo_screenwidth() // 2) - (width // 2)
            y = (self.winfo_screenheight() // 2) - (height // 2)
            self.geometry(f"{width}x{height}+{x}+{y}")
        
        def create_widgets(self):
            """Create all UI widgets."""
            
            # Main container
            self.main_frame = ctk.CTkFrame(self)
            self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)
            
            # Header
            self.header_label = ctk.CTkLabel(
                self.main_frame, 
                text="YouTube Downloader",
                font=ctk.CTkFont(size=28, weight="bold")
            )
            self.header_label.pack(pady=(0, 20))
            
            # URL Input Frame
            self.url_frame = ctk.CTkFrame(self.main_frame)
            self.url_frame.pack(fill="x", pady=(0, 15))
            
            self.url_label = ctk.CTkLabel(self.url_frame, text="Video/Playlist URL:", font=ctk.CTkFont(size=14))
            self.url_label.pack(anchor="w", padx=10, pady=(10, 5))
            
            self.url_entry = ctk.CTkEntry(self.url_frame, placeholder_text="Paste YouTube URL here...", height=40, font=ctk.CTkFont(size=14))
            self.url_entry.pack(fill="x", padx=10, pady=(0, 5))
            
            # Paste & Fetch buttons
            self.url_buttons_frame = ctk.CTkFrame(self.url_frame, fg_color="transparent")
            self.url_buttons_frame.pack(fill="x", padx=10, pady=(0, 10))
            
            self.paste_btn = ctk.CTkButton(self.url_buttons_frame, text="Paste", width=100, command=self.paste_url)
            self.paste_btn.pack(side="left", padx=(0, 10))
            
            self.fetch_btn = ctk.CTkButton(self.url_buttons_frame, text="Fetch Info", width=120, command=self.fetch_info)
            self.fetch_btn.pack(side="left")
            
            self.clear_btn = ctk.CTkButton(self.url_buttons_frame, text="Clear", width=100, fg_color="gray", command=self.clear_url)
            self.clear_btn.pack(side="right")
            
            # Options Frame
            self.options_frame = ctk.CTkFrame(self.main_frame)
            self.options_frame.pack(fill="x", pady=(0, 15))
            
            # Download Type
            self.type_label = ctk.CTkLabel(self.options_frame, text="Download Type:", font=ctk.CTkFont(size=14, weight="bold"))
            self.type_label.grid(row=0, column=0, padx=15, pady=10, sticky="w")
            
            self.download_type = ctk.StringVar(value="video")
            self.video_radio = ctk.CTkRadioButton(self.options_frame, text="Video (MP4)", variable=self.download_type, value="video", command=self.on_type_change)
            self.video_radio.grid(row=0, column=1, padx=10, pady=10)
            
            self.audio_radio = ctk.CTkRadioButton(self.options_frame, text="Audio Only", variable=self.download_type, value="audio", command=self.on_type_change)
            self.audio_radio.grid(row=0, column=2, padx=10, pady=10)
            
            # Quality Selection
            self.quality_label = ctk.CTkLabel(self.options_frame, text="Quality:", font=ctk.CTkFont(size=14, weight="bold"))
            self.quality_label.grid(row=1, column=0, padx=15, pady=10, sticky="w")
            
            self.quality_var = ctk.StringVar(value=self.config.get("quality", "best"))
            self.quality_combo = ctk.CTkComboBox(
                self.options_frame, 
                values=["best", "2160p (4K)", "1440p", "1080p", "720p", "480p", "360p"],
                variable=self.quality_var,
                width=150
            )
            self.quality_combo.grid(row=1, column=1, padx=10, pady=10, sticky="w")
            
            # Audio Format (initially hidden)
            self.audio_format_label = ctk.CTkLabel(self.options_frame, text="Audio Format:", font=ctk.CTkFont(size=14, weight="bold"))
            self.audio_format_var = ctk.StringVar(value=self.config.get("audio_format", "mp3"))
            self.audio_format_combo = ctk.CTkComboBox(
                self.options_frame,
                values=["mp3", "m4a", "flac", "wav", "opus", "aac"],
                variable=self.audio_format_var,
                width=120
            )
            
            # Audio Quality
            self.audio_quality_label = ctk.CTkLabel(self.options_frame, text="Bitrate:", font=ctk.CTkFont(size=14, weight="bold"))
            self.audio_quality_var = ctk.StringVar(value=self.config.get("audio_quality", "192"))
            self.audio_quality_combo = ctk.CTkComboBox(
                self.options_frame,
                values=["128 kbps", "192 kbps", "256 kbps", "320 kbps"],
                variable=self.audio_quality_var,
                width=120
            )
            
            # Output Directory
            self.output_frame = ctk.CTkFrame(self.main_frame)
            self.output_frame.pack(fill="x", pady=(0, 15))
            
            self.output_label = ctk.CTkLabel(self.output_frame, text="Output Directory:", font=ctk.CTkFont(size=14, weight="bold"))
            self.output_label.pack(anchor="w", padx=15, pady=(10, 5))
            
            self.output_entry_frame = ctk.CTkFrame(self.output_frame, fg_color="transparent")
            self.output_entry_frame.pack(fill="x", padx=15, pady=(0, 10))
            
            self.output_entry = ctk.CTkEntry(self.output_entry_frame, height=35)
            self.output_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
            self.output_entry.insert(0, self.config.get("output_dir", ""))
            
            self.browse_btn = ctk.CTkButton(self.output_entry_frame, text="Browse...", width=100, command=self.browse_output)
            self.browse_btn.pack(side="right")
            
            # Additional Options
            self.additional_frame = ctk.CTkFrame(self.main_frame)
            self.additional_frame.pack(fill="x", pady=(0, 15))
            
            self.additional_label = ctk.CTkLabel(self.additional_frame, text="Additional Options:", font=ctk.CTkFont(size=14, weight="bold"))
            self.additional_label.pack(anchor="w", padx=15, pady=(10, 5))
            
            self.checkboxes_frame = ctk.CTkFrame(self.additional_frame, fg_color="transparent")
            self.checkboxes_frame.pack(fill="x", padx=15, pady=(0, 10))
            
            self.subtitles_var = ctk.BooleanVar(value=self.config.get("subtitles", False))
            self.subtitles_cb = ctk.CTkCheckBox(self.checkboxes_frame, text="Download Subtitles", variable=self.subtitles_var)
            self.subtitles_cb.pack(side="left", padx=(0, 20))
            
            self.thumbnail_var = ctk.BooleanVar(value=self.config.get("thumbnail", False))
            self.thumbnail_cb = ctk.CTkCheckBox(self.checkboxes_frame, text="Download Thumbnail", variable=self.thumbnail_var)
            self.thumbnail_cb.pack(side="left")
            
            # Progress Section
            self.progress_frame = ctk.CTkFrame(self.main_frame)
            self.progress_frame.pack(fill="x", pady=(0, 15))
            
            self.progress_label = ctk.CTkLabel(self.progress_frame, text="Ready to download", font=ctk.CTkFont(size=12))
            self.progress_label.pack(anchor="w", padx=15, pady=(10, 5))
            
            self.progress_bar = ctk.CTkProgressBar(self.progress_frame)
            self.progress_bar.pack(fill="x", padx=15, pady=(0, 10))
            self.progress_bar.set(0)
            
            # Buttons
            self.buttons_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
            self.buttons_frame.pack(fill="x", pady=(0, 15))
            
            self.download_btn = ctk.CTkButton(
                self.buttons_frame, 
                text="Download", 
                font=ctk.CTkFont(size=16, weight="bold"),
                height=45,
                command=self.start_download
            )
            self.download_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))
            
            self.cancel_btn = ctk.CTkButton(
                self.buttons_frame, 
                text="Cancel", 
                font=ctk.CTkFont(size=16),
                height=45,
                fg_color="red",
                hover_color="darkred",
                state="disabled",
                command=self.cancel_download
            )
            self.cancel_btn.pack(side="right", width=120)
            
            # Log Area
            self.log_frame = ctk.CTkFrame(self.main_frame)
            self.log_frame.pack(fill="both", expand=True)
            
            self.log_label = ctk.CTkLabel(self.log_frame, text="Log:", font=ctk.CTkFont(size=14, weight="bold"))
            self.log_label.pack(anchor="w", padx=15, pady=(10, 5))
            
            self.log_text = ctk.CTkTextbox(self.log_frame, height=120, font=ctk.CTkFont(family="Consolas", size=12))
            self.log_text.pack(fill="both", expand=True, padx=15, pady=(0, 10))
            
            # Footer
            self.footer_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
            self.footer_frame.pack(fill="x", pady=(10, 0))
            
            self.theme_btn = ctk.CTkButton(self.footer_frame, text="Toggle Theme", width=130, command=self.toggle_theme)
            self.theme_btn.pack(side="left")
            
            self.history_btn = ctk.CTkButton(self.footer_frame, text="History", width=100, command=self.show_history)
            self.history_btn.pack(side="left", padx=10)
            
            self.open_folder_btn = ctk.CTkButton(self.footer_frame, text="Open Folder", width=120, command=self.open_output_folder)
            self.open_folder_btn.pack(side="right")
            
            # Initialize audio options visibility
            self.on_type_change()
        
        def on_type_change(self):
            """Handle download type change."""
            if self.download_type.get() == "audio":
                # Show audio options
                self.quality_label.grid_remove()
                self.quality_combo.grid_remove()
                self.audio_format_label.grid(row=1, column=0, padx=15, pady=10, sticky="w")
                self.audio_format_combo.grid(row=1, column=1, padx=10, pady=10, sticky="w")
                self.audio_quality_label.grid(row=1, column=2, padx=15, pady=10, sticky="w")
                self.audio_quality_combo.grid(row=1, column=3, padx=10, pady=10, sticky="w")
            else:
                # Show video options
                self.audio_format_label.grid_remove()
                self.audio_format_combo.grid_remove()
                self.audio_quality_label.grid_remove()
                self.audio_quality_combo.grid_remove()
                self.quality_label.grid(row=1, column=0, padx=15, pady=10, sticky="w")
                self.quality_combo.grid(row=1, column=1, padx=10, pady=10, sticky="w")
        
        def paste_url(self):
            """Paste URL from clipboard."""
            try:
                url = self.clipboard_get()
                self.url_entry.delete(0, "end")
                self.url_entry.insert(0, url)
            except:
                pass
        
        def clear_url(self):
            """Clear URL entry."""
            self.url_entry.delete(0, "end")
        
        def browse_output(self):
            """Browse for output directory."""
            directory = filedialog.askdirectory(initialdir=self.output_entry.get())
            if directory:
                self.output_entry.delete(0, "end")
                self.output_entry.insert(0, directory)
        
        def fetch_info(self):
            """Fetch video information."""
            url = self.url_entry.get().strip()
            if not url:
                messagebox.showwarning("Warning", "Please enter a URL first!")
                return
            
            self.log_message("Fetching video info...")
            self.fetch_btn.configure(state="disabled")
            
            def fetch():
                info = self.downloader.get_video_info(url)
                self.after(0, lambda: self.display_info(info))
                self.after(0, lambda: self.fetch_btn.configure(state="normal"))
            
            threading.Thread(target=fetch, daemon=True).start()
        
        def display_info(self, info: Optional[dict]):
            """Display fetched video info."""
            if not info:
                self.log_message("[ERROR] Could not fetch video info")
                return
            
            title = info.get("title", "Unknown")
            channel = info.get("channel", info.get("uploader", "Unknown"))
            duration = info.get("duration", 0)
            views = info.get("view_count", 0)
            
            self.log_message("=" * 50)
            self.log_message(f"Title: {title}")
            self.log_message(f"Channel: {channel}")
            
            if duration:
                mins, secs = divmod(duration, 60)
                hours, mins = divmod(mins, 60)
                if hours:
                    self.log_message(f"Duration: {int(hours)}:{int(mins):02d}:{int(secs):02d}")
                else:
                    self.log_message(f"Duration: {int(mins)}:{int(secs):02d}")
            
            if views:
                self.log_message(f"Views: {views:,}")
            
            if "entries" in info:
                entries = [e for e in info.get("entries", []) if e]
                self.log_message(f"Playlist with {len(entries)} videos")
            
            self.log_message("=" * 50)
        
        def log_message(self, message: str):
            """Add message to log."""
            self.log_text.insert("end", f"{message}\n")
            self.log_text.see("end")
        
        def update_progress(self, percent: float, status: str):
            """Update progress bar and label."""
            self.after(0, lambda: self.progress_bar.set(percent / 100))
            self.after(0, lambda: self.progress_label.configure(text=status))
        
        def start_download(self):
            """Start the download process."""
            url = self.url_entry.get().strip()
            output_dir = self.output_entry.get().strip()
            
            if not url:
                messagebox.showwarning("Warning", "Please enter a URL!")
                return
            
            if not output_dir:
                messagebox.showwarning("Warning", "Please select an output directory!")
                return
            
            if not is_valid_url(url):
                if not messagebox.askyesno("Warning", "This doesn't look like a YouTube URL. Continue anyway?"):
                    return
            
            # Get options
            audio_only = self.download_type.get() == "audio"
            quality = self.quality_var.get().split()[0]  # Extract "1080p" from "1080p (HD)"
            audio_format = self.audio_format_var.get()
            audio_quality = self.audio_quality_var.get().split()[0]  # Extract "192" from "192 kbps"
            subtitles = self.subtitles_var.get()
            thumbnail = self.thumbnail_var.get()
            
            # Save config
            self.config.update({
                "output_dir": output_dir,
                "quality": quality,
                "audio_only": audio_only,
                "audio_format": audio_format,
                "audio_quality": audio_quality,
                "subtitles": subtitles,
                "thumbnail": thumbnail,
            })
            save_config(self.config)
            
            # Update UI
            self.download_btn.configure(state="disabled")
            self.cancel_btn.configure(state="normal")
            self.progress_bar.set(0)
            self.log_message("\n" + "=" * 50)
            
            # Start download in thread
            def download():
                success = self.downloader.download(
                    url=url,
                    output_dir=output_dir,
                    quality=quality,
                    audio_only=audio_only,
                    audio_format=audio_format,
                    audio_quality=audio_quality,
                    subtitles=subtitles,
                    thumbnail=thumbnail
                )
                self.after(0, lambda: self.download_complete(success))
            
            self.download_thread = threading.Thread(target=download, daemon=True)
            self.download_thread.start()
        
        def download_complete(self, success: bool):
            """Handle download completion."""
            self.download_btn.configure(state="normal")
            self.cancel_btn.configure(state="disabled")
            
            if success:
                self.progress_bar.set(1)
                self.progress_label.configure(text="[OK] Download complete!")
                messagebox.showinfo("Success", "Download completed successfully!")
            else:
                if not self.downloader.is_cancelled:
                    self.progress_label.configure(text="[ERROR] Download failed")
                else:
                    self.progress_label.configure(text="[WARNING] Download cancelled")
                    self.progress_bar.set(0)
        
        def cancel_download(self):
            """Cancel the current download."""
            self.downloader.cancel()
            self.log_message("[WARNING] Cancelling download...")
        
        def toggle_theme(self):
            """Toggle between light and dark theme."""
            current = ctk.get_appearance_mode()
            new_theme = "light" if current == "Dark" else "dark"
            ctk.set_appearance_mode(new_theme)
            self.config["theme"] = new_theme
            save_config(self.config)
        
        def show_history(self):
            """Show download history in a popup."""
            history = load_history()
            
            if not history:
                messagebox.showinfo("History", "No download history found.")
                return
            
            # Create history window
            history_window = ctk.CTkToplevel(self)
            history_window.title("Download History")
            history_window.geometry("600x400")
            history_window.transient(self)
            
            # History list
            history_text = ctk.CTkTextbox(history_window, font=ctk.CTkFont(family="Consolas", size=12))
            history_text.pack(fill="both", expand=True, padx=20, pady=20)
            
            for entry in reversed(history[-50:]):
                date = entry.get("date", "Unknown")[:10]
                title = entry.get("title", "Unknown")
                history_text.insert("end", f"{date}\n")
                history_text.insert("end", f"   {title}\n\n")
        
        def open_output_folder(self):
            """Open the output folder in file explorer."""
            output_dir = self.output_entry.get().strip()
            if output_dir and Path(output_dir).exists():
                os.startfile(output_dir) if sys.platform == "win32" else webbrowser.open(f"file://{output_dir}")
            else:
                messagebox.showwarning("Warning", "Output directory doesn't exist!")


# ============== Fallback Standard Tkinter GUI ==============
class StandardYouTubeDownloaderGUI:
    """Standard tkinter GUI (fallback when customtkinter is not available)."""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("YouTube Downloader")
        self.root.geometry("750x650")
        self.root.minsize(650, 550)
        
        # Configure style
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # Load config
        self.config = load_config()
        
        # Downloader
        self.downloader = YouTubeDownloader(
            progress_callback=self.update_progress,
            log_callback=self.log_message
        )
        
        self.create_widgets()
    
    def create_widgets(self):
        """Create UI widgets."""
        # Main frame with padding
        main_frame = ttk.Frame(self.root, padding=20)
        main_frame.pack(fill="both", expand=True)
        
        # Header
        header = ttk.Label(main_frame, text="YouTube Downloader", font=("Segoe UI", 20, "bold"))
        header.pack(pady=(0, 20))
        
        # URL Frame
        url_frame = ttk.LabelFrame(main_frame, text="Video URL", padding=10)
        url_frame.pack(fill="x", pady=(0, 15))
        
        self.url_entry = ttk.Entry(url_frame, font=("Segoe UI", 12))
        self.url_entry.pack(fill="x", pady=(0, 10))
        
        url_btn_frame = ttk.Frame(url_frame)
        url_btn_frame.pack(fill="x")
        
        ttk.Button(url_btn_frame, text="Paste", command=self.paste_url).pack(side="left", padx=(0, 10))
        ttk.Button(url_btn_frame, text="Fetch Info", command=self.fetch_info).pack(side="left")
        ttk.Button(url_btn_frame, text="Clear", command=self.clear_url).pack(side="right")
        
        # Options Frame
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding=10)
        options_frame.pack(fill="x", pady=(0, 15))
        
        # Download type
        type_frame = ttk.Frame(options_frame)
        type_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(type_frame, text="Type:", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 10))
        
        self.download_type = tk.StringVar(value="video")
        ttk.Radiobutton(type_frame, text="Video", variable=self.download_type, value="video").pack(side="left", padx=(0, 15))
        ttk.Radiobutton(type_frame, text="Audio", variable=self.download_type, value="audio").pack(side="left")
        
        # Quality
        quality_frame = ttk.Frame(options_frame)
        quality_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(quality_frame, text="Quality:", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 10))
        
        self.quality_var = tk.StringVar(value=self.config.get("quality", "best"))
        quality_combo = ttk.Combobox(quality_frame, textvariable=self.quality_var, values=["best", "2160p", "1440p", "1080p", "720p", "480p", "360p"], width=15)
        quality_combo.pack(side="left")
        
        # Output Directory
        output_frame = ttk.LabelFrame(main_frame, text="Output Directory", padding=10)
        output_frame.pack(fill="x", pady=(0, 15))
        
        output_entry_frame = ttk.Frame(output_frame)
        output_entry_frame.pack(fill="x")
        
        self.output_entry = ttk.Entry(output_entry_frame, font=("Segoe UI", 11))
        self.output_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.output_entry.insert(0, self.config.get("output_dir", ""))
        
        ttk.Button(output_entry_frame, text="Browse...", command=self.browse_output).pack(side="right")
        
        # Checkboxes
        check_frame = ttk.Frame(main_frame)
        check_frame.pack(fill="x", pady=(0, 15))
        
        self.subtitles_var = tk.BooleanVar(value=self.config.get("subtitles", False))
        ttk.Checkbutton(check_frame, text="Subtitles", variable=self.subtitles_var).pack(side="left", padx=(0, 20))
        
        self.thumbnail_var = tk.BooleanVar(value=self.config.get("thumbnail", False))
        ttk.Checkbutton(check_frame, text="Thumbnail", variable=self.thumbnail_var).pack(side="left")
        
        # Progress
        progress_frame = ttk.LabelFrame(main_frame, text="Progress", padding=10)
        progress_frame.pack(fill="x", pady=(0, 15))
        
        self.progress_label = ttk.Label(progress_frame, text="Ready to download")
        self.progress_label.pack(anchor="w", pady=(0, 5))
        
        self.progress_bar = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress_bar.pack(fill="x")
        
        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill="x", pady=(0, 15))
        
        self.download_btn = ttk.Button(btn_frame, text="Download", command=self.start_download)
        self.download_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))
        
        self.cancel_btn = ttk.Button(btn_frame, text="Cancel", command=self.cancel_download, state="disabled")
        self.cancel_btn.pack(side="right", width=100)
        
        # Log
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding=10)
        log_frame.pack(fill="both", expand=True)
        
        self.log_text = tk.Text(log_frame, height=8, font=("Consolas", 10))
        self.log_text.pack(fill="both", expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(self.log_text, command=self.log_text.yview)
        scrollbar.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=scrollbar.set)
    
    def paste_url(self):
        try:
            url = self.root.clipboard_get()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, url)
        except:
            pass
    
    def clear_url(self):
        self.url_entry.delete(0, "end")
    
    def browse_output(self):
        directory = filedialog.askdirectory(initialdir=self.output_entry.get())
        if directory:
            self.output_entry.delete(0, "end")
            self.output_entry.insert(0, directory)
    
    def fetch_info(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Warning", "Please enter a URL!")
            return
        
        self.log_message("Fetching video info...")
        
        def fetch():
            info = self.downloader.get_video_info(url)
            if info:
                title = info.get("title", "Unknown")
                self.root.after(0, lambda: self.log_message(f"Title: {title}"))
        
        threading.Thread(target=fetch, daemon=True).start()
    
    def log_message(self, message: str):
        self.log_text.insert("end", f"{message}\n")
        self.log_text.see("end")
    
    def update_progress(self, percent: float, status: str):
        self.root.after(0, lambda: self.progress_bar.configure(value=percent))
        self.root.after(0, lambda: self.progress_label.configure(text=status))
    
    def start_download(self):
        url = self.url_entry.get().strip()
        output_dir = self.output_entry.get().strip()
        
        if not url:
            messagebox.showwarning("Warning", "Please enter a URL!")
            return
        
        if not output_dir:
            messagebox.showwarning("Warning", "Please select output directory!")
            return
        
        audio_only = self.download_type.get() == "audio"
        quality = self.quality_var.get()
        
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress_bar["value"] = 0
        
        def download():
            success = self.downloader.download(
                url=url,
                output_dir=output_dir,
                quality=quality,
                audio_only=audio_only,
                subtitles=self.subtitles_var.get(),
                thumbnail=self.thumbnail_var.get()
            )
            self.root.after(0, lambda: self.download_complete(success))
        
        threading.Thread(target=download, daemon=True).start()
    
    def download_complete(self, success: bool):
        self.download_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        
        if success:
            self.progress_bar["value"] = 100
            self.progress_label.configure(text="[OK] Download complete!")
            messagebox.showinfo("Success", "Download completed!")
        else:
            self.progress_label.configure(text="[ERROR] Download failed")
    
    def cancel_download(self):
        self.downloader.cancel()
        self.log_message("[WARNING] Cancelling...")
    
    def run(self):
        self.root.mainloop()


# ============== Main ==============
def main():
    """Run the GUI application."""
    if CTK_AVAILABLE:
        app = ModernYouTubeDownloaderGUI()
        app.mainloop()
    else:
        app = StandardYouTubeDownloaderGUI()
        app.run()


if __name__ == "__main__":
    main()
