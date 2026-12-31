"""Public timing helpers, retained for existing course projects."""
from engine.course_audio import (estimate, pack_voice, read_srt, read_voice, split_copy,
                                 srt_content, stock_voice, timeline as _timeline)


def timeline(words, subtitles, file, render, out, tts, concat):
    return _timeline(words, subtitles, file, render, out, tts, concat, voice_picker=stock_voice)
