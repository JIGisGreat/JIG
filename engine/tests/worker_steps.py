"""The stand-in worker's Generate Music and Generate Geometry (`image_worker.py`). Generate Music:
its prompt a tensor of what it was given, its latent the seed, the prompt's path and the silence it
read, in eight steps, and its sound silence as long as asked, in two pieces, at 48 kHz. Generate
Geometry: the picture seen as a tensor of its path and the encoder's family, the latent the seed,
steps, guidance and condition's path, in its steps, and the mesh a tetrahedron, Y up, its apex at
Y 1, in as many lattices as the resolution halves to 48 or more."""

STEPS = """
    def music_prompt(self, got):
        said = {k: got[k] for k in ("caption", "lyrics", "language", "bpm", "key", "seconds")}
        made = conditioning(json.dumps(said), parts[got["encoder"]]["family"])
        self.answer(200, {"prompt": keep(got["into"], made), "working": 2**20})

    def music(self, got):
        with open(got["silence"], "rb") as f:
            silence = f.read().decode()
        said = json.dumps([got["seed"], got["seconds"], got["prompt"], silence]).encode()
        self.streamed(got["steps"], {"latent": keep(got["into"], said), "working": 2**20})

    def music_decode(self, got):
        path, samples = os.path.join(got["into"], "music.wav"), int(got["seconds"] * 48000)
        with wave.open(path, "wb") as w:
            w.setparams((2, 2, 48000, 0, "NONE", ""))
            w.writeframes(bytes(4 * samples))
        self.streamed(2, {"sound": path, "seconds": samples / 48000, "working": 2**20})

    def shape_condition(self, got):
        said = json.dumps([got["image"], parts[got["encoder"]]["family"]])
        self.answer(200, {"condition": keep(got["into"], conditioning(said, "")), "working": 2**20})

    def shape(self, got):
        said = [got["seed"], got["steps"], got["guidance"], got["condition"]]
        latent = keep(got["into"], json.dumps(said).encode())
        self.streamed(got["steps"], {"latent": latent, "working": 2**20})

    def shape_decode(self, got):
        import numpy as np
        path = os.path.join(got["into"], "shape.npz")
        points = [[0, 0, 0], [1, 0, 0], [0, 0, -1], [0, 1, 0]]
        np.savez(path, vertices=np.array(points, "float32"),
                 faces=np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]], "int32"))
        n, cells = 1, got["resolution"]
        while cells % 2 == 0 and cells // 2 >= 48:
            n, cells = n + 1, cells // 2
        self.streamed(n, {"mesh": path, "vertices": 4, "faces": 4, "working": 2**20})
"""
