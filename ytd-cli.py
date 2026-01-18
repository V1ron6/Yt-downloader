import yt_dlp
import argparse
import sys
import re
import json
import os
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'

def colorize(text: str, color: str) -> str:
    """Add color to text for terminal output."""
    return f"{color}{text}{Colors.END}"

# Default configuration
DEFAULT_CONFIG = {
    "output_dir": "./downloads",
    "quality": "best",
    "audio_only": False,
    "subtitles": False,
    "thumbnail": False,
    "rate_limit": None,
    "concurrent_downloads": 3,
    "embed_metadata": True,
    "sponsorblock": False,
}

CONFIG_PATH = Path.home() / ".ytd-cli-config.json"
HISTORY_PATH = Path.home() / ".ytd-cli-history.json"


def load_config() -> dict:
    """Load configuration from file or return defaults."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r") as f:
                config = json.load(f)
                return {**DEFAULT_CONFIG, **config}
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> None:
    """Save configuration to file."""
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2)
        print(colorize(f"[OK] Config saved to {CONFIG_PATH}", Colors.GREEN))
    except Exception as e:
        print(colorize(f"[ERROR] Failed to save config: {e}", Colors.RED))


def load_history() -> list:
    """Load download history."""
    if HISTORY_PATH.exists():
        try:
            with open(HISTORY_PATH, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_to_history(url: str, title: str, output_path: str) -> None:
    """Add entry to download history."""
    history = load_history()
    history.append({
        "url": url,
        "title": title,
        "path": output_path,
        "date": datetime.now().isoformat(),
    })
    # Keep last 100 entries
    history = history[-100:]
    try:
        with open(HISTORY_PATH, "w") as f:
            json.dump(history, f, indent=2)
    except Exception:
        pass


def show_history(limit: int = 20) -> None:
    """Display download history."""
    history = load_history()
    if not history:
        print(colorize("No download history found.", Colors.YELLOW))
        return
    
    print(colorize("\nDownload History:", Colors.HEADER + Colors.BOLD))
    print("=" * 60)
    for entry in history[-limit:]:
        date = entry.get("date", "Unknown")[:10]
        title = entry.get("title", "Unknown")[:45]
        print(f"  {colorize(date, Colors.CYAN)} | {title}")
    print("=" * 60)


def is_valid_url(url: str) -> bool:
    """Validate if the URL is a valid YouTube URL."""
    youtube_pattern = r'(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+'
    return bool(re.match(youtube_pattern, url))


def get_format_options(quality: str, audio_only: bool) -> dict:
    """Get format options based on user preferences."""
    if audio_only:
        return {
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        }
    
    quality_formats = {
        "best": "bestvideo+bestaudio/best",
        "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
        "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
        "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
        "360p": "bestvideo[height<=360]+bestaudio/best[height<=360]",
    }
    
    return {
        "format": quality_formats.get(quality, quality_formats["best"]),
        "merge_output_format": "mp4",
    }


def progress_hook(d: dict) -> None:
    """Display download progress."""
    if d["status"] == "downloading":
        percent = d.get("_percent_str", "N/A")
        speed = d.get("_speed_str", "N/A")
        eta = d.get("_eta_str", "N/A")
        print(f"\rDownloading: {percent} | Speed: {speed} | ETA: {eta}    ", end="", flush=True)
    elif d["status"] == "finished":
        print(f"\n[OK] Download complete! Processing...")


def download_video(url: str, output_dir: str, quality: str, audio_only: bool, 
                   subtitles: bool, thumbnail: bool) -> bool:
    """Download video with specified options."""
    
    output_path = Path(output_dir).resolve()
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Build output template
    outtmpl = str(output_path / "%(playlist_title)s" / "%(title)s.%(ext)s")
    if audio_only:
        outtmpl = str(output_path / "%(playlist_title)s" / "%(title)s.%(ext)s")
    
    ydl_opts = {
        **get_format_options(quality, audio_only),
        "outtmpl": outtmpl,
        "quiet": False,
        "no_warnings": False,
        "progress_hooks": [progress_hook],
        "ignoreerrors": True,  # Continue on download errors for playlists
        "retries": 3,
        "fragment_retries": 3,
    }
    
    if subtitles:
        ydl_opts.update({
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en", "ar"],
        })
    
    if thumbnail:
        ydl_opts["writethumbnail"] = True
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            print(f"\nFetching info for: {url}")
            info = ydl.extract_info(url, download=False)
            
            if info:
                title = info.get("title", "Unknown")
                if "entries" in info:
                    print(f"Playlist: {info.get('title', 'Unknown')}")
                    print(f"Videos: {len(info['entries'])} items")
                else:
                    print(f"Video: {title}")
                    duration = info.get("duration")
                    if duration:
                        mins, secs = divmod(duration, 60)
                        print(f"Duration: {int(mins)}:{int(secs):02d}")
            
            print("\n" + "=" * 50)
            ydl.download([url])
            print("\n" + "=" * 50)
            print(f"All downloads saved to: {output_path}")
            return True
            
    except yt_dlp.utils.DownloadError as e:
        print(f"\n[ERROR] Download Error: {e}")
        return False
    except yt_dlp.utils.ExtractorError as e:
        print(f"\n[ERROR] Extractor Error: {e}")
        return False
    except Exception as e:
        print(f"\n[ERROR] Unexpected Error: {type(e).__name__}: {e}")
        return False


def interactive_mode() -> None:
    """Run in interactive mode with user prompts."""
    print("\n" + "=" * 50)
    print("   YouTube Downloader CLI")
    print("=" * 50)
    
    url = input("\nEnter video/playlist URL: ").strip()
    
    if not url:
        print("[ERROR] No URL provided. Exiting.")
        sys.exit(1)
    
    if not is_valid_url(url):
        print("[WARNING] URL doesn't look like a YouTube link, but will try anyway...")
    
    print("\nDownload type:")
    print("  1. Video (MP4)")
    print("  2. Audio only (MP3)")
    choice = input("Choose [1/2] (default: 1): ").strip()
    audio_only = choice == "2"
    
    quality = "best"
    if not audio_only:
        print("\nVideo quality:")
        print("  1. Best available")
        print("  2. 1080p")
        print("  3. 720p")
        print("  4. 480p")
        print("  5. 360p")
        q_choice = input("Choose [1-5] (default: 1): ").strip()
        quality_map = {"1": "best", "2": "1080p", "3": "720p", "4": "480p", "5": "360p"}
        quality = quality_map.get(q_choice, "best")
    
    output_dir = input("\nOutput directory (default: ./downloads): ").strip()
    if not output_dir:
        output_dir = "./downloads"
    
    subs = input("\nDownload subtitles? [y/N]: ").strip().lower() == "y"
    thumb = input("Download thumbnail? [y/N]: ").strip().lower() == "y"
    
    download_video(url, output_dir, quality, audio_only, subs, thumb)


def main():
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description=colorize("YouTube Downloader CLI - Download videos and playlists easily", Colors.BOLD),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s URL                           Download video in best quality
  %(prog)s URL -a                        Download audio only (MP3)
  %(prog)s URL -a --audio-format flac    Download as FLAC
  %(prog)s URL -q 720p                   Download in 720p
  %(prog)s URL -q 2160p                  Download in 4K
  %(prog)s URL -s -t                     Include subtitles and thumbnail
  %(prog)s URL --sponsorblock            Skip sponsored segments
  %(prog)s URL -r 1M                     Limit speed to 1MB/s
  %(prog)s URL --proxy socks5://...      Use proxy
  %(prog)s URL --cookies chrome          Use cookies from Chrome
  %(prog)s URL --playlist-range 1-10     Download first 10 videos
  %(prog)s -b urls.txt                   Batch download from file
  %(prog)s URL --info                    Show video info only
  %(prog)s URL --formats                 List available formats
  %(prog)s --history                     Show download history
        """
    )
    
    # Positional arguments
    parser.add_argument("url", nargs="?", help="YouTube video or playlist URL")
    
    # Output options
    output_group = parser.add_argument_group("Output Options")
    output_group.add_argument("-o", "--output", default=config['output_dir'], 
                              help=f"Output directory (default: {config['output_dir']})")
    output_group.add_argument("--template", metavar="TMPL",
                              help="Output filename template (yt-dlp format)")
    
    # Quality options
    quality_group = parser.add_argument_group("Quality Options")
    quality_group.add_argument("-q", "--quality", default=config['quality'],
                               choices=["best", "2160p", "1440p", "1080p", "720p", "480p", "360p"],
                               help=f"Video quality (default: {config['quality']})")
    quality_group.add_argument("-f", "--format", metavar="FORMAT_ID",
                               help="Specific format ID (use --formats to list)")
    
    # Audio options
    audio_group = parser.add_argument_group("Audio Options")
    audio_group.add_argument("-a", "--audio", action="store_true",
                             help="Download audio only")
    audio_group.add_argument("--audio-format", default="mp3",
                             choices=["mp3", "m4a", "flac", "wav", "opus", "aac"],
                             help="Audio format (default: mp3)")
    audio_group.add_argument("--audio-quality", default="192",
                             choices=["128", "192", "256", "320"],
                             help="Audio quality in kbps (default: 192)")
    
    # Additional content
    content_group = parser.add_argument_group("Additional Content")
    content_group.add_argument("-s", "--subtitles", action="store_true",
                               help="Download subtitles")
    content_group.add_argument("-t", "--thumbnail", action="store_true",
                               help="Download/embed thumbnail")
    content_group.add_argument("--sponsorblock", action="store_true",
                               default=config.get('sponsorblock', False),
                               help="Skip sponsored segments using SponsorBlock")
    content_group.add_argument("--no-metadata", action="store_true",
                               help="Don't embed metadata")
    
    # Network options
    network_group = parser.add_argument_group("Network Options")
    network_group.add_argument("-r", "--rate-limit", metavar="RATE",
                               help="Limit download speed (e.g., 1M, 500K)")
    network_group.add_argument("--proxy", metavar="URL",
                               help="Use proxy (e.g., socks5://127.0.0.1:1080)")
    network_group.add_argument("--cookies", metavar="SOURCE",
                               help="Cookie file path or browser name (chrome, firefox, edge)")
    
    # Playlist options
    playlist_group = parser.add_argument_group("Playlist Options")
    playlist_group.add_argument("--playlist-range", metavar="RANGE",
                                help="Playlist items to download (e.g., 1-10, 5,7,9)")
    
    # Batch & utility options
    util_group = parser.add_argument_group("Utility Options")
    util_group.add_argument("-b", "--batch", metavar="FILE",
                            help="Batch download from text file (one URL per line)")
    util_group.add_argument("-c", "--concurrent", type=int, 
                            default=config.get('concurrent_downloads', 3),
                            help="Concurrent downloads for batch mode (default: 3)")
    util_group.add_argument("--info", action="store_true",
                            help="Show video info without downloading")
    util_group.add_argument("--info-json", action="store_true",
                            help="Output video info as JSON")
    util_group.add_argument("--formats", action="store_true",
                            help="List available formats")
    util_group.add_argument("--history", action="store_true",
                            help="Show download history")
    util_group.add_argument("-i", "--interactive", action="store_true",
                            help="Run in interactive mode")
    
    args = parser.parse_args()
    
    # Handle utility commands
    if args.history:
        show_history()
        return
    
    # If no URL provided or interactive flag, run interactive mode
    if args.interactive or (not args.url and not args.batch):
        interactive_mode()
        return
    
    # Batch download mode
    if args.batch:
        batch_download(
            file_path=args.batch,
            output_dir=args.output,
            quality=args.quality,
            audio_only=args.audio,
            concurrent=args.concurrent,
            subtitles=args.subtitles,
            thumbnail=args.thumbnail,
            rate_limit=args.rate_limit,
            proxy=args.proxy,
            cookies=args.cookies,
            sponsorblock=args.sponsorblock,
            embed_metadata=not args.no_metadata
        )
        return
    
    # URL validation
    if not is_valid_url(args.url):
        print(colorize("[WARNING] URL doesn't look like a YouTube link, but will try anyway...", Colors.YELLOW))
    
    # Info only mode
    if args.info or args.info_json:
        get_video_info(args.url, json_output=args.info_json)
        return
    
    # List formats mode
    if args.formats:
        list_formats(args.url)
        return
    
    # Regular download
    download_video(
        url=args.url,
        output_dir=args.output,
        quality=args.quality,
        audio_only=args.audio,
        subtitles=args.subtitles,
        thumbnail=args.thumbnail,
        rate_limit=args.rate_limit,
        proxy=args.proxy,
        cookies=args.cookies,
        sponsorblock=args.sponsorblock,
        embed_metadata=not args.no_metadata,
        format_id=args.format,
        audio_format=args.audio_format,
        audio_quality=args.audio_quality,
        playlist_range=args.playlist_range,
        output_template=args.template
    )


if __name__ == "__main__":
    main()
