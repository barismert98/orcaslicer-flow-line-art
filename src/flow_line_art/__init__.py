"""Flow Line Art for OrcaSlicer 2.5."""
import base64
import json
import os
import re
import threading

import orca

from . import plate
from .core import art as art_module
from .core import constant_styles
from .core import pipeline, placeholder, preview
from .core import sampler
from .core import shape as shape_module
from .core.image import GrayImage
from .ui import PAGE_HTML

JOB_FILE = "job.json"
STATUS_FILE = "last_run.json"
BASE_NAME = "flow_line_art_disc"
SAMPLER_NAME = "flow_line_art_sampler"
PREVIEW_SIZE = 640
STARTING_CONTRAST = 1.2  # read best on the benchmark once automatic tone is on


def storage_path(name):
    return os.path.join(orca.host.plugin.storage(), name)


def read_json(name):
    try:
        with open(storage_path(name), encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return None


def write_json(name, data):
    with open(storage_path(name), "w", encoding="utf-8") as handle:
        json.dump(data, handle)


def preset_value(key):
    try:
        return orca.host.preset_bundle().full_config_value(key)
    except (RuntimeError, KeyError):
        return None


def current_layer_height():
    try:
        return float(preset_value("layer_height"))
    except (TypeError, ValueError):
        return 0.2


def stack_heights(params, layer_height):
    """Thickness of the base, the art and the whole print, given the slicer's first layer."""
    try:
        first = float(preset_value("initial_layer_print_height"))
    except (TypeError, ValueError):
        first = layer_height
    base = first + (params.base_layers - 1) * layer_height
    art = params.art_layers * layer_height
    return {"base": base, "art": art, "total": base + art}


def prime_tower_on():
    """A preset that does not say counts as on, so nobody gets a warning about nothing."""
    return str(preset_value("enable_prime_tower")) not in ("0", "false")


def printer_state():
    return {
        "nozzle": art_module.machine_from_config(preset_value).nozzle,
        "layer_height": current_layer_height(),
        "tower": prime_tower_on(),
    }


def slicing_step_selected():
    return "Flow Line Art G-code" in str(preset_value("slicing_pipeline_plugin") or "")


def presets_unsaved():
    """OrcaSlicer 2.5.2 opens the base as a project, which stops on unsaved preset changes."""
    try:
        return bool(orca.host.plater().is_presets_dirty())
    except (RuntimeError, AttributeError):
        return False


def before_save_state():
    """What the note above the save button needs; a saved job means the permission questions were answered."""
    return {"unsaved": presets_unsaved(), "first_save": not os.path.exists(storage_path(JOB_FILE))}


def filament_slots():
    """The project's filaments, in slot order; slot numbers start at 1."""
    try:
        names = list(orca.host.preset_bundle().current_filament_preset_names())
    except (RuntimeError, AttributeError):
        names = []
    colors = re.findall(r"#[0-9A-Fa-f]{6}", str(preset_value("filament_colour") or ""))
    count = max(len(names), len(colors), 1)
    return [
        {
            "slot": index + 1,
            "name": names[index] if index < len(names) else f"Filament {index + 1}",
            "color": colors[index] if index < len(colors) else "#808080",
        }
        for index in range(count)
    ]


def running_version():
    return str(orca.host.app_info()["version"])


def disc_on_plate():
    try:
        objects = orca.host.model().objects()
    except RuntimeError:
        return False
    return any(BASE_NAME in (obj.input_file or obj.name or "") for obj in objects)


def base_record(params, height):
    """The plate base for these settings. Circles and squares keep the record older versions wrote."""
    record = {
        "diameter": params.diameter,
        "height": height,
        "square": params.square,
        "filaments": [params.base_filament, params.art_filament],
    }
    if params.outline.name not in ("circle", "square"):
        record.update(shape=params.outline.name, width=params.outline.width, height=params.outline.height, total_height=height)
    return record


def image_from_message(raw):
    return GrayImage.from_base64(raw["width"], raw["height"], raw["data"]) if raw else None


class FlowLineArtPage(orca.pages.PagesPluginCapabilityBase):
    # The last constant-width route and its key: the search is slow, so saving reuses the previewed line.
    _route_key = None
    _route = None
    _generation = 0  # a newer preview request cancels an older route search
    _worker = None

    def get_name(self):
        return "Flow Line Art"

    def get_ui(self):
        return PAGE_HTML

    def get_icon(self):
        """OrcaSlicer strips the extension, adds .svg and uses an existing path as it is."""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.svg").replace("\\", "/")

    def on_message(self, data):
        handlers = {
            "init": self._init,
            "preview": self._preview,
            "save": self._save,
            "sampler": self._sampler,
            "gamma": self._gamma,
            "status": self._status,
            "state": self._state,
        }
        handler = handlers.get(data.get("cmd"))
        if handler is None:
            return
        try:
            handler(data)
        except (art_module.ArtError, ValueError, OSError) as error:
            self.post_message({"type": "error", "message": str(error)})

    def _init(self, _data):
        machine = art_module.machine_from_config(preset_value)
        nozzle = machine.nozzle
        size = art_module.Params.diameter
        defaults = art_module.Params(
            shape="circle",
            width=size,
            height=size,
            nozzle=nozzle,
            layer_height=current_layer_height(),
            width_min=round(nozzle * 0.6, 2),
            width_max=round(nozzle * 1.6, 2),
            pitch=round(nozzle * 1.625, 2),
            auto_tone=True,
            contrast=STARTING_CONTRAST,
        )
        self.post_message({
            "type": "init",
            "params": defaults.to_dict(),
            "limits": art_module.slider_limits(),
            "shapes": shape_module.page_table(),
            "machine": {
                "nozzle": nozzle,
                "filament": machine.filament_diameter,
                "layer_height": current_layer_height(),
                "max_flow": machine.max_volumetric,
                "bed": list(machine.bed),
                "pause": bool(machine.pause_gcode),
            },
            "filaments": filament_slots(),
            "printer": printer_state(),
            "selected": slicing_step_selected(),
            "before_save": before_save_state(),
        })
        self._status(None)

    def _state(self, _data):
        """What the checklist shows: read from the presets each time, never remembered."""
        self.post_message({
            "type": "state",
            "printer": printer_state(),
            "selected": slicing_step_selected(),
            "filaments": filament_slots(),
            "before_save": before_save_state(),
            "status": read_json(STATUS_FILE),
        })

    def _request(self, data):
        """Settings, picture, printer and layer height for a tab message, checked against the project."""
        machine = art_module.machine_from_config(preset_value)
        params = art_module.Params.from_dict(data["params"])
        params.check_slider_limits()
        slots = len(filament_slots())
        if max(params.base_filament, params.art_filament) > slots:
            raise art_module.ArtError(f"This project has {slots} filament(s). Add more in the filament list first.")
        image = image_from_message(data.get("image"))
        return params, image, machine, params.layer_height or current_layer_height()

    def _known_route(self, params, image):
        if not constant_styles.is_constant(params.mode) or image is None:
            return None
        return self._route if constant_styles.route_key(params, image) == self._route_key else None

    def _remember_route(self, params, image, route):
        self._route_key, self._route = constant_styles.route_key(params, image), route

    def _build(self, data):
        """Settings, picture and line. A constant-width line not previewed yet is searched here, on this thread."""
        params, image, machine, layer = self._request(data)
        route = self._known_route(params, image)
        if constant_styles.is_constant(params.mode) and route is None:
            route = art_module.constant_route(params, image, machine)
            self._remember_route(params, image, route)
        return params, image, art_module.build(params, image, machine, layer, route)

    def _preview_reply(self):
        """The parts of a preview read from OrcaSlicer: gathered on the UI thread, never from a worker."""
        return {
            "filaments": filament_slots(),
            "printer": printer_state(),
            "selected": slicing_step_selected(),
            "before_save": before_save_state(),
        }

    def _post_preview(self, art, host_state):
        coverage = preview.render(art, PREVIEW_SIZE)
        self.post_message({
            "type": "preview",
            "size": PREVIEW_SIZE,
            "data": base64.b64encode(coverage).decode("ascii"),
            "stats": art.stats(),
            "hilbert": art_module.hilbert_info(art.params) if art.params.mode == "hilbert" else None,
            "stack": stack_heights(art.params, art.layer_height),
            **host_state,
        })

    def _preview(self, data):
        params, image, machine, layer = self._request(data)
        self._generation += 1
        if constant_styles.is_constant(params.mode):
            self._preview_constant(params, image, machine, layer)
            return
        self._post_preview(art_module.build(params, image, machine, layer), self._preview_reply())

    def _preview_constant(self, params, image, machine, layer):
        """Searches the route on a worker thread; a newer request cancels it."""
        generation = self._generation
        host_state = self._preview_reply()

        def stop():
            if generation != self._generation:
                raise constant_styles.Canceled()

        def work():
            try:
                route = self._known_route(params, image) or art_module.constant_route(params, image, machine, stop)
                art = art_module.build(params, image, machine, layer, route)
                stop()
                self._remember_route(params, image, route)
                self._post_preview(art, host_state)
            except constant_styles.Canceled:
                pass
            except ValueError as error:  # ArtError included
                if generation == self._generation:
                    self.post_message({"type": "error", "message": str(error)})

        worker = threading.Thread(target=work, name="flow-line-art-route", daemon=True)
        try:
            worker.start()
            self._worker = worker
        except PermissionError:  # the user refused threads: slower, but it still works
            work()

    def _save(self, data):
        params, image, art = self._build(data)
        stack = stack_heights(params, art.layer_height)
        height = stack["total"]
        disc = base_record(params, height)
        rim = params.outline.outline()
        previous = read_json(JOB_FILE) or {}
        job = pipeline.job_to_dict(params, image, self._known_route(params, image))
        job["disc"] = disc
        write_json(JOB_FILE, job)
        if params.two_filaments:
            bed = art.machine.bed
            content = placeholder.two_filament_3mf(
                rim,
                stack["base"],
                height,
                params.base_filament,
                params.art_filament,
                ((bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2),
                running_version(),
            )
            path = storage_path(BASE_NAME + ".3mf")
        else:
            content = placeholder.base_stl(rim, height)
            path = storage_path(BASE_NAME + ".stl")
        with open(path, "wb") as handle:
            handle.write(content)
        if disc_on_plate():
            state = "present" if previous.get("disc") == disc else "stale"
        else:
            state = "added" if plate.add_to_plate(path) else "manual"
        self.post_message({"type": "saved", "stl": path, "height": height, "plate": state})

    def _sampler(self, data):
        """Saves a sampler job and adds its plate of numbered drafts, built from the tab's settings.

        The one-width plate first finds each draft's line, which takes a while, so that runs on a worker
        thread; everything read from OrcaSlicer or the storage folder is read here first."""
        layout = sampler.LAYOUTS.get(data.get("layout", sampler.FLOW.key))
        if layout is None:
            raise art_module.ArtError("Unknown sampler plate.")
        machine = art_module.machine_from_config(preset_value)
        params = art_module.Params.from_dict(data["params"])
        params.check_slider_limits()
        if not params.two_filaments:
            raise art_module.ArtError("The sampler needs separate base and line filaments.")
        slots = len(filament_slots())
        if max(params.base_filament, params.art_filament) > slots:
            raise art_module.ArtError(f"This project has {slots} filament(s). Add more in the filament list first.")
        sampler.check_fits(machine, layout)
        image = image_from_message(data.get("image"))
        layer = params.layer_height or current_layer_height()
        base_top = stack_heights(params, layer)["base"]
        bed = machine.bed
        middle = ((bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2)
        drafts = sampler.all_params(params, layout)
        tower = sampler.tower_from_config(preset_value) if prime_tower_on() else None
        objects = [
            placeholder.TwoPartObject(sampler.name(index, layout), draft.outline.outline(), base_top, base_top + draft.art_layers * layer, position)
            for index, (draft, position) in enumerate(zip(drafts, sampler.plate_positions(middle, bed, tower, layout, sampler.excluded_boxes(preset_value))))
        ]
        project_path, job_path = storage_path(SAMPLER_NAME + ".3mf"), storage_path(JOB_FILE)
        project = placeholder.objects_3mf(objects, params.base_filament, params.art_filament, running_version())
        height = base_top + max(draft.art_layers for draft in drafts) * layer

        def finish(routes):
            with open(project_path, "wb") as handle:
                handle.write(project)
            with open(job_path, "w", encoding="utf-8") as handle:
                json.dump(sampler.job(params, image, pipeline.JOB_FORMAT_VERSION, layout, routes), handle)
            state = "added" if plate.add_to_plate(project_path) else "manual"
            self.post_message({"type": "saved", "stl": project_path, "height": height, "plate": state, "sampler": True})

        if layout is sampler.FLOW:
            finish(None)
            return

        def work():
            try:
                finish(sampler.find_routes(params, image, machine, layout))
            except (ValueError, OSError) as error:  # ArtError included
                self.post_message({"type": "error", "message": str(error)})

        worker = threading.Thread(target=work, name="flow-line-art-sampler", daemon=True)
        try:
            worker.start()
            self._worker = worker
        except PermissionError:  # the user refused threads: slower, but it still works
            work()

    def _gamma(self, data):
        gamma = art_module.gamma_from_step(int(data["index"]), int(data["steps"]))
        self.post_message({"type": "gamma", "value": round(gamma, 2)})

    def _status(self, _data):
        self.post_message({"type": "status", "status": read_json(STATUS_FILE)})


class FlowLineArtSlicing(orca.slicing.SlicingPipelineCapabilityBase):
    def get_name(self):
        return "Flow Line Art G-code"

    def execute(self, ctx):
        if ctx.step != orca.slicing.Step.psGCodePostProcess:
            return orca.ExecutionResult.success("")
        try:
            with open(ctx.gcode_path, encoding="utf-8", newline="") as handle:
                text = handle.read()
            outcome = pipeline.process(text, read_json(JOB_FILE), ctx.config_value)
            if outcome.changed:
                with open(ctx.gcode_path, "w", encoding="utf-8", newline="") as handle:
                    handle.write(outcome.text)
        except (art_module.ArtError, ValueError, OSError) as error:
            write_json(STATUS_FILE, {"ok": False, "message": str(error)})
            return orca.ExecutionResult.failure(orca.PluginResult.RecoverableError, f"Flow Line Art: {error}")
        write_json(STATUS_FILE, {"ok": True, "changed": outcome.changed, "message": outcome.message})
        return orca.ExecutionResult.success(outcome.message)


@orca.plugin
class FlowLineArtPlugin(orca.base):
    def register_capabilities(self):
        orca.request_permissions(threading=True)  # the constant-width route search runs off the UI thread
        orca.register_capability(FlowLineArtPage)
        orca.register_capability(FlowLineArtSlicing)
