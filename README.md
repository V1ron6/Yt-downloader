# YouTube Downloader

A powerful YouTube video and playlist downloader with both CLI and GUI interfaces.

## Features

- Download videos in multiple qualities (4K, 1440p, 1080p, 720p, 480p, 360p)
- Extract audio in various formats (MP3, M4A, FLAC, WAV, Opus, AAC)
- Download entire playlists
- Download subtitles (multiple languages)
- Download thumbnails
- Resume interrupted downloads
- Rate limiting support
- Proxy support
- Cookie support for age-restricted content
- Download history tracking
- Persistent configuration

## Installation

### Prerequisites

1. **Python 3.8+** - Download from [python.org](https://www.python.org/downloads/)

2. **FFmpeg** - Required for audio extraction and video merging
   - **Windows**: `winget install FFmpeg` or download from [ffmpeg.org](https://ffmpeg.org/download.html)
   - **macOS**: `brew install ffmpeg`
   - **Linux**: `sudo apt install ffmpeg` (Debian/Ubuntu) or `sudo dnf install ffmpeg` (Fedora)

### Install Dependencies

```bash
pip install -r requirements.txt
```

Or install manually:

```bash
pip install yt-dlp customtkinter
```

## Usage

### GUI Application

Run the graphical interface:

```bash
python ytd-gui.py
```

**GUI Features:**
- Paste URL from clipboard
- Fetch video info before downloading
- Choose between video and audio-only downloads
- Select quality/format
- Download subtitles and thumbnails
- Real-time progress tracking
- View download history
- Dark/Light theme toggle

### CLI Application

#### Basic Usage

```bash
# Download a video (best quality)
python ytd-cli.py "https://youtube.com/watch?v=VIDEO_ID"

# Interactive mode (guided prompts)
python ytd-cli.py
```

#### Download Options

```bash
# Download in specific quality
python ytd-cli.py URL -q 1080p
python ytd-cli.py URL -q 720p
python ytd-cli.py URL -q 2160p    # 4K

# Download audio only
python ytd-cli.py URL -a
python ytd-cli.py URL -a --audio-format flac
python ytd-cli.py URL -a --audio-format mp3 --audio-quality 320

# Custom output directory
python ytd-cli.py URL -o "./my_videos"

# With subtitles and thumbnail
python ytd-cli.py URL -s -t
```

#### Advanced Options

```bash
# Rate limit download speed
python ytd-cli.py URL -r 1M      # 1 MB/s
python ytd-cli.py URL -r 500K    # 500 KB/s

# Use proxy
python ytd-cli.py URL --proxy socks5://127.0.0.1:1080

# Use browser cookies (for age-restricted content)
python ytd-cli.py URL --cookies chrome
python ytd-cli.py URL --cookies firefox

# Download specific playlist items
python ytd-cli.py URL --playlist-range 1-10
python ytd-cli.py URL --playlist-range 5,7,9
```

#### Utility Commands

```bash
# Show video info without downloading
python ytd-cli.py URL --info

# Output info as JSON
python ytd-cli.py URL --info-json

# List all available formats
python ytd-cli.py URL --formats

# View download history
python ytd-cli.py --history

# Batch download from file
python ytd-cli.py -b urls.txt -c 3    # 3 concurrent downloads
```

### CLI Arguments Reference

| Argument | Short | Description |
|----------|-------|-------------|
| `--output` | `-o` | Output directory |
| `--quality` | `-q` | Video quality (best/2160p/1440p/1080p/720p/480p/360p) |
| `--audio` | `-a` | Download audio only |
| `--audio-format` | | Audio format (mp3/m4a/flac/wav/opus/aac) |
| `--audio-quality` | | Audio bitrate (128/192/256/320) |
| `--subtitles` | `-s` | Download subtitles |
| `--thumbnail` | `-t` | Download thumbnail |
| `--rate-limit` | `-r` | Limit download speed |
| `--proxy` | | Use proxy server |
| `--cookies` | | Cookie file or browser name |
| `--playlist-range` | | Playlist items to download |
| `--batch` | `-b` | Batch download from file |
| `--concurrent` | `-c` | Concurrent downloads for batch |
| `--info` | | Show video info |
| `--formats` | | List available formats |
| `--history` | | Show download history |
| `--interactive` | `-i` | Run in interactive mode |

## Configuration

Settings are automatically saved to:
- CLI: `~/.ytd-cli-config.json`
- GUI: `~/.ytd-gui-config.json`

Download history is saved to:
- CLI: `~/.ytd-cli-history.json`
- GUI: `~/.ytd-gui-history.json`

## Supported Formats

### Video Qualities
- Best available
- 2160p (4K)
- 1440p (2K)
- 1080p (Full HD)
- 720p (HD)
- 480p (SD)
- 360p

### Audio Formats
- MP3 (most compatible)
- M4A (better quality)
- FLAC (lossless)
- WAV (uncompressed)
- Opus (efficient)
- AAC

### Audio Bitrates
- 128 kbps
- 192 kbps (default)
- 256 kbps
- 320 kbps (highest)

## Troubleshooting

### "FFmpeg not found"
Make sure FFmpeg is installed and added to your system PATH.

### "Unable to download video"
- Check if the URL is correct
- Try using cookies with `--cookies chrome`
- Check your internet connection
- The video might be private or region-locked

### "Age-restricted video"
Use browser cookies:
```bash
python ytd-cli.py URL --cookies chrome
```

### GUI not showing modern theme
Install customtkinter:
```bash
pip install customtkinter
```

## License

This project is for educational purposes. Please respect YouTube's Terms of Service and copyright laws when downloading content.

## Acknowledgments

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) - The core download engine
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) - Modern GUI framework
