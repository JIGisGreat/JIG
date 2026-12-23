"""Filter's own text and Save Media's Extra Arguments checked
(docs/nodes/media/reading-and-editing.md#filter-and-files): filters that read or write files are
refused wherever a chain is given, read as FFmpeg reads it."""

import asyncio
import shlex
import shutil

import pytest
from test_media import fresh_encoders, media_ops, save  # noqa: F401  (fixtures)

from jig import media
from jig.executor import NodeError
from jig.media import extra_arguments, recipes, user_filters
from jig.operations import Invalid


def refused(video: str) -> None:
    with pytest.raises(media.Invalid):
        recipes._step({"op": "filter", "video": video, "audio": ""})


def passed(video: str) -> str:
    return recipes._step({"op": "filter", "video": video, "audio": ""})["video"]


@pytest.mark.parametrize(
    "chain",
    [
        "eq=brightness=0.1,hue=s=0",
        "  eq = brightness=0.1 , hue=s=0 ",
        "drawtext=text='a\\, b\\: c':fontsize=20:x=10",
        "setpts=PTS/2",
        "scale=320:-2,format=yuv420p",
        "eq@one=contrast=1.2",
        # An escaped comma is part of an option's value, not a filter after it.
        "hue=s=0\\,movie=x",
        "curves=preset=vintage",
        "loudnorm=I=-16",
        "",
    ],
)
def test_filters_that_take_no_file_pass(chain):
    passed(chain)


@pytest.mark.parametrize(
    "chain",
    [
        # QA-20's: a Preview's proxy emptied the file.
        "metadata=mode=print:file=/tmp/victim.txt",
        "movie=/etc/passwd",
        "amovie=/etc/passwd",
        "subtitles=/etc/passwd",
        "ass=x.ass",
        "lut3d=file=x.cube",
        "sendcmd=f=cmds.txt",
        "zmq",
        "ladspa=file=/lib/x.so",
        "frei0r=filter_name=/lib/x.so",
        # Hidden by FFmpeg's quoting and escaping, which take them out before it reads the name.
        "'movie'=/etc/passwd",
        "mo\\vie=/etc/passwd",
        "null,'mov'ie=x",
        # Any option written /name= is read from a file.
        "drawtext=/text=/etc/passwd",
        "eq=/brightness=/etc/passwd",
        # A file option of a filter otherwise allowed, by name or by its place.
        "drawtext=fontfile=/etc/passwd:text=x",
        "drawtext=/etc/passwd",
        "curves=psfile=x.acv",
        "curves=plot=/tmp/out.plt",
        "loudnorm=stats_file=/tmp/x",
        "firequalizer=dumpfile=/tmp/x",
        # Leaving the chain: labels, a second chain, an empty filter.
        "null;[0:v]null",
        "[0:v]null",
        "null[x]",
        "eq,",
        "eq,,hue",
        "no_such_filter",
    ],
)
def test_filters_that_read_or_write_files_are_refused(chain):
    refused(chain)


def test_audio_is_checked_too():
    with pytest.raises(media.Invalid, match="Audio"):
        recipes._step({"op": "filter", "video": "", "audio": "amovie=/etc/passwd"})


def test_the_token_reads_as_ffmpeg_does():
    assert user_filters.token("  a\\,b'c,d' e  ,f", 0, ",") == ("a,bc,d e", 15)
    assert user_filters.token("'x ' ", 0, ",") == ("x ", 5)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg isn't installed")
def test_a_preview_cant_write_a_file(ops, tmp_path):
    victim = ops.paths.files / "victim.txt"
    victim.write_text("keep me")
    step = {"op": "filter", "video": f"metadata=mode=print:file={victim}", "audio": ""}
    recipe = {"source": "clip.mp4", "steps": [step]}
    with pytest.raises(Invalid, match="isn't one of the filters"):
        asyncio.run(ops.media_playback(recipe))
    assert victim.read_text() == "keep me"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg isn't installed")
def test_extra_arguments_have_no_filters_or_inputs(ops, tmp_path):
    for extra in ("-vf movie=/etc/passwd", "-filter:v null", "-i /etc/passwd", "-/vf x"):
        with pytest.raises(NodeError, match="Extra Arguments can't have"):
            save(ops, tmp_path, file="x.mp4", extra=extra)
    with pytest.raises(NodeError, match="Extra Arguments can't have"):
        save(ops, tmp_path, file="x.mp4", extra=f"-vstats_file {tmp_path / 'stats.log'}")
    assert not (tmp_path / "stats.log").exists()
    save(ops, tmp_path, file="ok.mp4", extra="-r 30 -b:a 128k")


def test_extra_arguments_are_options_on_the_list_with_their_values():
    """Only the encoding and stream options listed, each with its value: an argument left over
    would be another output, and many options read or write a file of their own."""
    allowed = (
        "-r 30000/1001 -b:v 4M -maxrate 6M -bufsize 8M -preset slow -tune film",
        "-pix_fmt yuv420p10le -color_primaries bt709 -ar 48000 -ac 2 -c:a aac -b:a 192k",
        "-map 0 -map -0:d -map_metadata -1 -metadata:s:a:0 language=eng -disposition:s:0 default",
        "-c:s mov_text -movflags +faststart -tag:v hvc1 -an -shortest -t 10",
        "-x264-params keyint=60:min-keyint=30:aq-mode=3 -x265-params crf=20:no-sao=1",
    )
    for extra in allowed:
        extra_arguments.check_extra(shlex.split(extra))
    for extra in (
        "-map 0 -c copy -f data /data/agents/x.json",  # -f, then another output
        "-r 30 out.mkv",
        "-progress /tmp/p.txt",
        "-passlogfile /tmp/x",
        "-stats_enc_pre /tmp/x",
        "-stats_mux_pre /tmp/x",
        "-sdp_file /tmp/x",
        "-report",
        "-fpre /tmp/x.ffpreset",
        "-vpre x",
        "-hls_segment_filename /tmp/x%d.ts",
        "-segment_list /tmp/x",
        "-x264-params stats=/tmp/x.log",
        "-x264-params keyint=60:qpfile=q.txt",
        "-x265-params csv=x.csv",
        "-c:v ../x",
        "-b:v",
        "-vf null",
        "-i /etc/passwd",
    ):
        with pytest.raises(media.Invalid):
            extra_arguments.check_extra(shlex.split(extra))
