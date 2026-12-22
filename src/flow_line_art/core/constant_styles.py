"""Flow Line Art's side of the constant-width styles in core/constant (from Line Art Studio).

These styles keep one line width and draw tone by how tightly the line packs, so their path comes
from a search that can take up to a minute. The tab computes it once, the job keeps it, and the
slicing step reuses it instead of searching again.
"""
from __future__ import annotations

from .constant import art as engine_art, modes as engine_modes, stipple, tour
from .constant.image import GrayImage as EngineImage
from .image import GrayImage

ENGINE_MODES = {"tsp": "tsp", "frequency": "waves", "adaptive": "hilbert"}  # Flow mode -> engine mode
MODES = tuple(ENGINE_MODES)
Canceled = stipple.Canceled
never = stipple.never
ENGINE_ERRORS = (engine_art.ArtError, tour.TourError)  # art.py turns these into Flow's ArtError


def is_constant(mode: str) -> bool:
    return mode in ENGINE_MODES


def engine_params(params) -> engine_art.Params:
    """The engine's settings for a Flow job: the same shape and size, and the engine's own line settings."""
    outline = params.outline
    return engine_art.Params(
        mode=ENGINE_MODES[params.mode],
        shape=outline.name,
        width=2 * outline.half_width,
        height=2 * outline.half_height,
        line_width=params.line_width,
        spacing=params.spacing,
        invert=params.invert,
        gamma=params.gamma,
        contrast=params.contrast,
        speed=params.speed,
        margin=params.margin,
        art_layers=params.art_layers,
        auto_tone=params.auto_tone,
    )


def engine_machine(machine) -> engine_art.Machine:
    return engine_art.Machine(nozzle=machine.nozzle, max_volumetric=machine.max_volumetric)


def _engine_image(image: GrayImage | None) -> EngineImage | None:
    return None if image is None else EngineImage(image.width, image.height, image.data)


def check(params, machine) -> None:
    """Raises the engine's ArtError for settings it cannot draw."""
    engine_params(params).validate(engine_machine(machine))


def route(params, image: GrayImage | None, machine, stop=never) -> list:
    """The line's points, centered on the origin with y up. Slow: run it off the UI thread when possible."""
    line = engine_modes.generate(engine_params(params), _engine_image(image), engine_machine(machine), stop)
    return [tuple(point) for point in line.points]


def route_key(params, image: GrayImage) -> str:
    """Same key, same route: printer values such as speed or layer height leave the route alone."""
    return engine_art.route_key(engine_params(params), _engine_image(image))
