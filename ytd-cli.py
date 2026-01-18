import yt_dlp

playlistUrl =input("enter video url : ")

try:
    ydl_opts = {
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mp4",
        "outtmp1": "%(playlist_title)s/%(title)s.%(ext)s",
        "quiet": False
        }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([playlistUrl])
except Exception as error:
    print(error)
