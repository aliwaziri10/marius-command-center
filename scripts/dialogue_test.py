"""One 8 second Agnes clip with two spoken lines. Test only.

Touches no database, no storage and no live video. The clip is saved as
dialogue_test.mp4 and the workflow offers it as a download.
"""

import subprocess

import requests

from agnes_client import create_agnes_task, poll_agnes_task

PROMPT = (
    "Cinematic, photorealistic, 1890s prairie railway platform at golden hour. "
    "A grey-haired woman in a dark dress and a young man in a brown waistcoat "
    "and wide-brimmed hat stand facing each other, both faces clearly visible, "
    "medium two-shot, steady camera. Brisk, lively movement. "
    "The man steps forward and says in English, urgently, in a young male voice: "
    "\"The train leaves in five minutes.\" "
    "Then the woman lifts her bag and replies, firmly, in an older female voice: "
    "\"Then the children leave with me.\" "
    "Their lips move in sync with the words. No music, no narrator, no subtitles. "
    "No new people or buildings appear."
)


def main():
    video_id = create_agnes_task(PROMPT, num_frames=8 * 24 + 1)
    url = poll_agnes_task(video_id, max_wait=1800)
    response = requests.get(url, timeout=300)
    response.raise_for_status()
    with open("dialogue_test.mp4", "wb") as f:
        f.write(response.content)
    streams = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
         "-of", "csv=p=0", "dialogue_test.mp4"],
        capture_output=True, text=True,
    ).stdout.split()
    print(f"Saved dialogue_test.mp4. Streams: {streams}")
    print("Sound track present." if "audio" in streams else "NO SOUND TRACK in this clip.")


if __name__ == "__main__":
    main()
