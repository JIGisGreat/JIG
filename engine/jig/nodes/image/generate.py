"""The nodes that make a picture (docs/ai/models/generating-images.md), a node for each step as
ComfyUI has: Encode Prompt, Empty Latent and Empty Video Latent (a video's, Wan's), Random Noise,
Basic Scheduler, the guiders, Sample, and VAE Decode and Encode. Conditionings and latents pass as
references to files in the cache, so each step's result is cached and a later step changed runs only
from there."""

from ...messages import Message
from ...node import Input, Node, Output, node
from ...runtimes.pytorch.schedulers import SAMPLERS, SCHEDULERS
from ..common import progress
from .read import IMAGE

PROMPT = "What the picture shows, in words"
MODEL = "The diffusion model, from Load Diffusion Model"
CONDITIONING = "A prompt's conditioning, from Encode Prompt"
LATENT = "A latent: from Empty Latent to make a picture from noise, or VAE Encode to start from one"
SIZE = "In pixels, rounded to a multiple of 16"
VIDEO_SIZE = "In pixels, rounded to a multiple of 16; Wan 2.2 TI2V takes a multiple of 32"


@node("image.encode_prompt", label="Encode Prompt", category="Image", slow=True, icon="lucide:type")
class EncodePrompt(Node):
    """A prompt read by the text encoder, as the Conditioning the guiders steer the picture
    with. For a negative prompt, encode one too and give it to CFG Guider: an exclusion ("no
    hats") goes there, as the encoder reads the words and not the "no". A safety check reads
    the prompt on this machine, and Sample refuses one that may produce something illegal."""

    text_encoder = Input("text_encoder", description="From Load Text Encoder")
    text = Input(str, multiline=True, description=PROMPT)
    conditioning = Output("conditioning")

    async def run(self, text_encoder: dict, text: str) -> dict:
        return {"conditioning": await self.ctx.ops.encode_prompt(text_encoder, text)}


@node("image.empty_latent", label="Empty Latent", category="Image", icon="lucide:square-dashed")
class EmptyLatent(Node):
    """An empty Latent of a picture's size, for Sample to make a picture from noise; Batch Size
    makes that many pictures at once."""

    width = Input(int, default=1024, min=16, max=8192, description=SIZE)
    height = Input(int, default=1024, min=16, max=8192, description=SIZE)
    batch_size = Input(int, default=1, min=1, max=64, description="How many pictures")
    latent = Output("latent")

    def run(self, width: int, height: int, batch_size: int) -> dict:
        return {"latent": self.ctx.ops.empty_latent(width, height, batch_size)}


@node(
    "image.empty_video_latent",
    label="Empty Video Latent",
    category="Image",
    slow=True,
    icon="lucide:clapperboard",
    search=("video", "wan", "frames", "text to video", "image to video", "start image"),
)
class EmptyVideoLatent(Node):
    """An empty Latent of a video's size and length, for Sample to make a video from noise with
    a video model (Wan): Frames is rounded to one more than a multiple of 4, as Wan makes four
    frames of each latent frame after the first. VAE Decode gives its frames. With a Start Image
    (Wan 2.2 TI2V), the video starts from it: scaled to cover the video, cut at its middle and
    encoded by the VAE as the first frame, which Sample keeps. A Start Image asks the user once
    whether a real person in it agreed to being in the video."""

    width = Input(int, default=832, min=16, max=8192, description=VIDEO_SIZE)
    height = Input(int, default=480, min=16, max=8192, description=VIDEO_SIZE)
    frames = Input(
        int,
        default=33,
        min=1,
        max=1025,
        description="How many, rounded to one more than a multiple of 4: 81 is 5 seconds at 16 a "
        "second, as Wan makes them",
    )
    start_image = Input(
        "image", default="", description="A picture the video starts from; empty for none"
    )
    vae = Input(
        "vae",
        default={},
        name="VAE",
        description="From Load VAE, the video model's, for Start Image",
    )
    latent = Output("latent")

    async def run(
        self, width: int, height: int, frames: int, start_image: str | None, vae: dict | None
    ) -> dict:
        made = self.ctx.ops.empty_video_latent(width, height, frames)
        if start_image:
            # The video carries on from it: asked, once the rest is checked, whether a real
            # person there agreed, once a picture.
            made = await self.ctx.ops.start_video_latent(
                made,
                vae or None,
                start_image,
                cause=self.ctx.cause,
                asked=lambda: self.ctx.ops.ask_likeness(start_image, "start", self.ctx),
            )
        return {"latent": made}


@node("image.random_noise", label="Random Noise", category="Image", icon="lucide:dices")
class RandomNoise(Node):
    """The Noise a picture starts from, by its seed: the same seed, settings and prompt make the
    same picture. 0 picks one at random, and the picture is still cached, as a reply is."""

    seed = Input(int, default=0, min=0, description="The seed; 0 for a random one")
    noise = Output("noise")

    def run(self, seed: int) -> dict:
        return {"noise": self.ctx.ops.random_noise(seed)}


@node("image.basic_scheduler", label="Basic Scheduler", category="Image", icon="lucide:chart-line")
class BasicScheduler(Node):
    """The Sigmas of a picture's steps, the noise left after each, for the diffusion model's
    family. Denoise below 1 starts part way, for a picture from VAE Encode to keep that much of
    itself."""

    model = Input("diffusion_model", description=MODEL)
    scheduler = Input(
        "enum",
        options=SCHEDULERS,
        default="simple",
        description="How the noise falls from step to step",
    )
    steps = Input(int, default=8, min=1, max=200, description="How many steps")
    denoise = Input(
        float,
        default=1.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="How much of the picture is made anew: 1 all of it",
    )
    sigmas = Output("sigmas")

    def run(self, model: dict, scheduler: str, steps: int, denoise: float) -> dict:
        return {"sigmas": self.ctx.ops.image_sigmas(model, scheduler, steps, denoise)}


@node("image.basic_guider", label="Basic Guider", category="Image", icon="lucide:compass")
class BasicGuider(Node):
    """A Guider that steers the diffusion model by one prompt, as a distilled model (Z-Image
    Turbo) wants."""

    model = Input("diffusion_model", description=MODEL)
    conditioning = Input("conditioning", description=CONDITIONING)
    guider = Output("guider")

    def run(self, model: dict, conditioning: str) -> dict:
        return {"guider": self.ctx.ops.guider(model, conditioning)}


@node("image.cfg_guider", label="CFG Guider", category="Image", icon="lucide:compass")
class CFGGuider(Node):
    """A Guider that steers the diffusion model toward one prompt and away from another,
    classifier-free guidance, CFG times as hard. It runs the model twice a step."""

    model = Input("diffusion_model", description=MODEL)
    positive = Input("conditioning", description="What the picture shows, from Encode Prompt")
    negative = Input("conditioning", description="What it doesn't, from Encode Prompt")
    cfg = Input(float, default=4.0, min=0.0, max=30.0, description="How hard it's guided")
    guider = Output("guider")

    def run(self, model: dict, positive: str, negative: str, cfg: float) -> dict:
        return {"guider": self.ctx.ops.guider(model, positive, negative, cfg)}


@node("image.sample", label="Sample", category="Image", slow=True, icon="lucide:sparkles")
class Sample(Node):
    """The Latent made from Noise down the Sigmas, by the Sampler, as the Guider steers it; its
    progress on the node a step at a time. Denoised Latent is the last step's picture before
    its noise was taken. VAE Decode makes them pictures."""

    noise = Input("noise", description="From Random Noise")
    guider = Input("guider", description="From Basic Guider or CFG Guider")
    sampler = Input("enum", options=SAMPLERS, default="euler", description="How each step is taken")
    sigmas = Input("sigmas", description="From Basic Scheduler")
    latent = Input("latent", description=LATENT)
    output = Output("latent")
    denoised_output = Output("latent")

    async def run(
        self, noise: dict, guider: dict, sampler: str, sigmas: list, latent: dict
    ) -> dict:
        show = progress(self)
        done = await self.ctx.ops.sample(
            noise,
            guider,
            sampler,
            sigmas,
            latent,
            lambda i, n: show(i / n, Message("Step {i} of {n}", i=i, n=n)),
        )
        return {"output": done["latent"], "denoised_output": done["denoised"]}


@node(
    "image.vae_decode",
    label="VAE Decode",
    category="Image",
    slow=True,
    icon="lucide:image",
    search=("latent to image", "decode"),
)
class VAEDecode(Node):
    """A Latent's pictures: Image the first, and Images a list of one for each in its batch,
    or of a video's frames in order, for Images to Video; its progress on the node."""

    latent = Input("latent", description="From Sample")
    vae = Input("vae", description="From Load VAE")
    image = Output("image")
    images = Output("image", description="One for each in the latent's batch, or each frame")

    async def run(self, latent: dict, vae: dict) -> dict:
        show = progress(self)
        made = await self.ctx.ops.vae_decode(
            vae, latent, lambda i, n: show(i / n, Message("{i} of {n}", i=i, n=n))
        )
        return {"image": made[0], "images": made}


@node(
    "image.vae_encode",
    label="VAE Encode",
    category="Image",
    slow=True,
    icon="lucide:image",
    search=("image to latent", "img2img", "encode"),
)
class VAEEncode(Node):
    """A picture as a Latent to start from, cut at its middle to a multiple of 16 pixels each
    way; with Basic Scheduler's Denoise below 1, Sample keeps that much of it."""

    image = Input("image", description=IMAGE)
    vae = Input("vae", description="From Load VAE")
    latent = Output("latent")

    async def run(self, image: str, vae: dict) -> dict:
        return {"latent": await self.ctx.ops.vae_encode(vae, image, cause=self.ctx.cause)}
