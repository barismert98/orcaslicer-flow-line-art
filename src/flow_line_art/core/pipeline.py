"""From a saved job and a sliced file to the edited file."""
from __future__ import annotations

from dataclasses import dataclass, replace as dc_replace

from . import art as art_module
from . import gcode, sampler, splice
from .image import GrayImage


JOB_FORMAT_VERSION = 5  # 2 added the top-level mode, 3 the shape, 4 Waves and the row direction, 5 the constant-width route; older jobs still load


@dataclass(frozen=True)
class Outcome:
    text: str
    changed: bool
    message: str


def job_to_dict(params: art_module.Params, image: GrayImage | None, route: list | None = None) -> dict:
    """`route`: a constant-width style's path, kept so the slicing step does not search for it again."""
    data = {"version": JOB_FORMAT_VERSION, "mode": params.mode, "params": params.to_dict(), "image": None}
    if image is not None:
        data["image"] = {"width": image.width, "height": image.height, "data": image.to_base64()}
    if route is not None:
        data["route"] = [list(point) for point in route]
    return data


def route_from_dict(data: dict) -> list | None:
    route = data.get("route")
    return None if route is None else [tuple(point) for point in route]


def job_from_dict(data: dict) -> tuple:
    params = art_module.Params.from_dict(data["params"])
    raw = data.get("image")
    image = GrayImage.from_base64(raw["width"], raw["height"], raw["data"]) if raw else None
    return params, image


def _process_sampler(text: str, job: dict, get_config) -> Outcome:
    try:
        new_text, filled = sampler.process(text, job, get_config)
    except splice.NotPlaceholder as reason:
        return Outcome(text, False, f"Not the Flow Line Art sampler: {reason}. G-code left as it is.")
    return Outcome(new_text, True, f"Filled {filled} sampler drafts.")


def process(text: str, job: dict | None, get_config) -> Outcome:
    """Raises ArtError or ValueError when the disc matches but the art cannot be built."""
    if job is None:
        return Outcome(text, False, "No saved job; G-code left as it is.")
    if splice.is_done(text):
        return Outcome(text, False, "Already processed.")
    if job.get("mode") == sampler.SAMPLER_MODE:
        return _process_sampler(text, job, get_config)
    params, image = job_from_dict(job)
    lines = text.split("\n")
    try:
        top = splice.locate(lines, params.art_layers)
        splice.check_shape(top, params.outline)
    except splice.NotPlaceholder as reason:
        return Outcome(text, False, f"Not the Flow Line Art disc: {reason}. G-code left as it is.")

    machine = dc_replace(art_module.machine_from_config(get_config, top.tool), relative_e=top.relative_e)
    if params.layer_height and abs(params.layer_height - top.height) > 0.005:
        raise art_module.ArtError(
            f"The job uses a {params.layer_height:g} mm layer height but this slice uses {top.height:g} mm. "
            "Change the process preset's layer height, or the job's, and slice again."
        )
    if params.two_filaments and top.tool + 1 != params.art_filament:
        raise art_module.ArtError(
            f"The art layers use filament {top.tool + 1}, but the job asks for filament {params.art_filament}. "
            "Delete the base from the plate, press the save button again, and slice."
        )
    if params.nozzle and abs(params.nozzle - machine.nozzle) > 0.001:
        raise art_module.ArtError(
            f"The job is for a {params.nozzle:g} mm nozzle but the printer preset uses {machine.nozzle:g} mm."
        )
    splice.check_bed(top, params.outline, machine)
    art = art_module.build(params, image, machine, top.height, route_from_dict(job))
    block = gcode.emit(
        art,
        top.center[0],
        top.center[1],
        top.z,
        top.relative_e,
        debt_before=top.debt_start,
        e_after=top.e_end,
        pause=params.color_change == "pause" and not params.two_filaments,
        upper_layers=top.upper,
    )
    stats = art.stats()
    stop_note = f", {stats['stops']} stops" if stats["stops"] else ""
    message = (
        f"Replaced the top {params.art_layers} layer(s) with a {stats['length_mm'] / 1000:.1f} m line from Z{top.z:g}, "
        f"{stats['time_s'] / 60:.0f} min{stop_note}."
    )
    return Outcome("\n".join(splice.replace(lines, top, block)), True, message)
