"""Encode Prompt, and the safety check where image and video prompts reach a model
(docs/architecture/safeguards/image-safety-check.md#the-safety-check). Encode Prompt can't tell a
prompt from a negative prompt, as the guiders take both from it, so what the check made of its
prompt is kept in the engine's own record by the conditioning's contents (`conditionings.Record`)
and Sample, which every picture and video goes through, refuses one made of a refused prompt as its
Positive, or as its Negative when CFG between 0 and 1 steers toward it. A conditioning the record
hasn't, one the check never saw or one written or changed by anything else, is refused too."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import conditionings, prompt_check, references
from .base import Invalid, OperationsBase
from .part_kinds import _part


class PromptCheckOps(OperationsBase):
    # `GenerateOps'`.
    _step: Callable[..., Awaitable[Any]]
    _tensor: Callable[[Any, str], str]
    _into: Callable[[], str]

    def _verdicts(self) -> conditionings.Record:
        """The engine's record of what the safety check made of each conditioning it made,
        kept from its first use until the engine stops."""
        found = self.__dict__.get("_verdict_record")
        if found is None:
            found = self.__dict__["_verdict_record"] = conditionings.Record()
        return found

    async def encode_prompt(self, encoder: Any, text: str) -> str:
        """Encode Prompt: `text`, as written, as a conditioning, `tensor:<id>`, carrying what the
        safety check made of it."""
        part = _part(encoder, "text_encoders")
        body = {"encoder": part["file"], "text": text, "into": self._into()}
        done = await self._step(part, "/encode", 1, lambda: self.pytorch.run("/encode", body))
        refused = await asyncio.to_thread(prompt_check.refused, text)
        verdict = conditionings.REFUSED if refused else conditionings.PASSED

        def mark() -> str:
            found = Path(self._tensor("tensor:" + done["conditioning"], "conditioning"))
            marked = conditionings.with_checked(found.read_bytes(), verdict)
            made = references.content_id(marked)
            path = self.tensors.folder / f"{made}.safetensors"
            self.tensors.write(path, marked)
            self._verdicts().keep(made, verdict)
            # The unmarked one is left to no one, as Wan VACE's context is.
            if found.resolve() != path.resolve():
                found.unlink(missing_ok=True)
            return "tensor:" + made

        return await asyncio.to_thread(mark)

    async def _prompts_checked(self, guider: dict[str, Any]) -> None:
        """Refuse a guider whose prompt the check refused, or that the engine's record of what
        it checked hasn't."""
        steered = [("Positive", guider.get("positive"))]
        # As the worker reads it: a CFG of 0 or none runs as 1.
        cfg = float(guider.get("cfg") or 1.0)
        if guider.get("negative") and 0 < cfg < 1:
            steered.append(("Negative", guider["negative"]))
        for what, ref in steered:
            path = Path(self._tensor(ref, "conditioning"))
            verdict = self._verdicts().of(await asyncio.to_thread(path.read_bytes))
            if verdict == conditionings.REFUSED:
                raise Invalid(prompt_check.REFUSAL)
            if verdict != conditionings.PASSED:
                raise Invalid(
                    "{what} wasn't made by Encode Prompt: link one from it and run again",
                    what=what,
                )
