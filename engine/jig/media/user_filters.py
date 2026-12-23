"""Filter's own text checked (docs/nodes/media/reading-and-editing.md#filter-and-files): FFmpeg
filters that read or write no files (Save Media's Extra Arguments are `extra_arguments.py`'s).

Some of FFmpeg's filters take a file (`movie=` reads one, `metadata=…:file=` writes one, `ladspa`
and `frei0r` load a library), any filter's option written `/name=` is read from a file (FFmpeg 7),
and a Preview runs a recipe's filters to play it. So a chain is read as FFmpeg reads it, and only
filters on ALLOWED, which take no file, pass: a list of what's allowed, rather than of what isn't,
can't miss a filter FFmpeg adds later.

FFmpeg reads a chain in two levels, each with its `av_get_token`: the chain cut at `,` into
filters, a filter's name before `=` and its options after; then the options cut at `:`, each
`key=value` or a value by its place. At each level `\\x` is x and `'…'` is what's inside, and
`[`, `]` and `;` would name links or start another chain, which a step's chain can't have. `token`
is that function, so what the check reads is what FFmpeg runs."""

from __future__ import annotations

import re

from .reading import Invalid

_SPACE = " \n\t\r"

# Filters that take no file, by FFmpeg's name: one input and one output, so each fits in a chain.
ALLOWED = frozenset(
    {
        # Picture: colour.
        *("eq", "hue", "colorbalance", "colorchannelmixer", "colorlevels", "colorcontrast"),
        *("colorcorrect", "colortemperature", "colorize", "huesaturation", "vibrance"),
        *("exposure", "monochrome", "negate", "grayworld", "lutrgb", "lutyuv", "lut"),
        *("curves", "colorspace", "colormatrix", "tonemap", "normalize", "amplify"),
        *("chromashift", "rgbashift", "pseudocolor", "colorhold", "colorkey", "chromakey"),
        "lumakey",
        # Picture: shape and time.
        *("hflip", "vflip", "transpose", "rotate", "scale", "zscale", "crop", "pad", "setsar"),
        *("setdar", "format", "fps", "framerate", "setpts", "settb", "trim", "reverse", "loop"),
        *("tpad", "fillborders", "lenscorrection", "perspective", "shear", "scroll", "zoompan"),
        *("minterpolate", "framestep", "mpdecimate", "decimate", "select", "setparams"),
        # Picture: blur, sharpen, noise and edges.
        *("boxblur", "gblur", "avgblur", "smartblur", "dblur", "unsharp", "cas", "noise"),
        *("vignette", "fade", "deband", "deflicker", "edgedetect", "hqdn3d", "nlmeans"),
        *("atadenoise", "vaguedenoiser", "owdenoise", "removegrain", "bm3d", "chromanr"),
        *("median", "bilateral", "pixelize", "erosion", "dilation", "deflate", "inflate"),
        *("convolution", "sobel", "prewitt", "roberts", "scharr", "kirsch", "gradfun"),
        *("deblock", "dedot", "fspp", "spp", "pp7", "hqx", "xbr", "super2xsai", "geq"),
        *("tmix", "tblend", "lagfun", "photosensitivity", "fftfilt", "maskfun", "limiter"),
        # Picture: interlacing, fields and planes.
        *("yadif", "bwdif", "w3fdif", "estdif", "kerndeint", "fieldorder", "setfield", "il"),
        *("interlace", "separatefields", "swapuv", "shuffleplanes"),
        # Picture: drawing and scopes.
        *("drawbox", "drawgrid", "drawtext", "datascope", "oscilloscope", "waveform"),
        *("vectorscope", "histogram", "thumbnail", "blackframe", "cropdetect", "idet"),
        *("null", "copy"),
        # Sound.
        *("volume", "highpass", "lowpass", "bandpass", "bandreject", "equalizer", "bass"),
        *("treble", "lowshelf", "highshelf", "allpass", "biquad", "acompressor", "compand"),
        *("dynaudnorm", "loudnorm", "aecho", "chorus", "flanger", "aphaser", "tremolo"),
        *("vibrato", "afade", "atempo", "asetrate", "aresample", "pan", "channelmap"),
        *("stereotools", "extrastereo", "silenceremove", "agate", "alimiter", "anlmdn"),
        *("afftdn", "adelay", "apad", "asetpts", "aformat", "earwax", "crystalizer"),
        *("deesser", "asubboost", "speechnorm", "rubberband", "areverse", "atrim", "anull"),
        *("acrusher", "aexciter", "superequalizer", "firequalizer", "apulsator", "haas"),
        *("compensationdelay", "adeclick", "adeclip", "dcshift", "virtualbass", "aemphasis"),
        *("asetnsamples", "volumedetect", "silencedetect", "astats", "aloop", "aselect"),
        *("asettb", "adenorm", "acontrast", "asoftclip", "adynamicequalizer"),
        "adynamicsmooth",
    }
)
# Filters on ALLOWED with an option that names a file, which is refused; their options are each
# given by name, as one given by its place could be that one.
FILE_OPTIONS = {
    "curves": frozenset({"psfile", "plot"}),
    "drawtext": frozenset({"fontfile", "textfile"}),
    "loudnorm": frozenset({"stats_file"}),
    "firequalizer": frozenset({"dumpfile"}),
}
# An option's name as FFmpeg reads one before its `=`.
_KEY = re.compile(r"[ \n\t\r]*([A-Za-z0-9/._-]*)[ \n\t\r]*=")


def token(text: str, at: int, stops: str) -> tuple[str, int]:
    """FFmpeg's `av_get_token`: from `at`, past leading white space, up to a character in
    `stops`, `\\x` taken as x and `'…'` as what's inside; trailing white space that wasn't
    quoted or escaped dropped. Returns it and where it stopped."""
    while at < len(text) and text[at] in _SPACE:
        at += 1
    out: list[str] = []
    end = 0  # how much of out is kept whatever white space follows
    while at < len(text) and text[at] not in stops:
        c = text[at]
        at += 1
        if c == "\\" and at < len(text):
            out.append(text[at])
            at += 1
            end = len(out)
        elif c == "'":
            while at < len(text) and text[at] != "'":
                out.append(text[at])
                at += 1
            if at < len(text):
                at += 1
                end = len(out)
        else:
            out.append(c)
    while len(out) > end and out[-1] in _SPACE:
        out.pop()
    return "".join(out), at


def _options(args: str) -> list[tuple[str | None, str]]:
    """A filter's options, as FFmpeg's `av_opt_get_key_value` reads them: each its name (None
    for one given by its place) and its value."""
    out: list[tuple[str | None, str]] = []
    at = 0
    while at < len(args):
        m = _KEY.match(args, at)
        key = m.group(1) if m else None
        value, at = token(args, m.end() if m else at, ":")
        out.append((key, value))
        at += 1  # past the :
    return out


def check_chain(text: str, name: str) -> None:
    """Refuse a chain of filters (Filter's Video or Audio, `name`) unless each is on ALLOWED,
    with no option that names a file."""
    at = 0
    while at < len(text):
        found, at = token(text, at, "=,;[")
        filter_name = found.split("@", 1)[0]
        if not filter_name:
            raise Invalid(
                "Filter's {name} has an empty filter, or a link's [label], which a chain here "
                "can't have",
                name=name,
            )
        if filter_name not in ALLOWED:
            raise Invalid(
                "Filter's {name} has {filter}, which isn't one of the filters Filter runs: "
                "those that read and write no files",
                name=name,
                filter=repr(filter_name),
            )
        args = ""
        if at < len(text) and text[at] == "=":
            args, at = token(text, at + 1, "[],;")
        for key, _ in _options(args):
            refused = FILE_OPTIONS.get(filter_name, frozenset())
            if key is None and refused:
                raise Invalid(
                    "Filter's {filter} takes its options by name here, as in {filter}=x=1",
                    filter=filter_name,
                )
            if key is not None and (not key or key.startswith("/") or key in refused):
                raise Invalid(
                    "Filter's {filter} can't take {option}, which reads or writes a file",
                    filter=filter_name,
                    option=repr(key),
                )
        while at < len(text) and text[at] in _SPACE:
            at += 1
        if at < len(text):
            if text[at] != "," or at == len(text) - 1:
                raise Invalid(
                    "Filter's {name} is one chain of filters, separated by commas, with no ; "
                    "and no [labels]",
                    name=name,
                )
            at += 1
