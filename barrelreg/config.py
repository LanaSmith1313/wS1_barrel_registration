"""Paths, profile and per-brain registration lookup, read from a TOML file (see config.example.toml)."""
import glob
import os
import tomllib

import numpy as np
import pandas as pd
import tifffile

PROFILES = ("default", "aster")


class Config:
    def __init__(self, path):
        with open(path, "rb") as f:
            c = tomllib.load(f)
        self.path = os.path.abspath(path)
        base = os.path.dirname(self.path)
        p = c["paths"]
        fmt = dict(data_root=p["data_root"])
        self.atlas_dir = p["atlas_dir"]
        self.flatmap_nrrd = p["flatmap_nrrd"]
        # annotation of the atlas the coarse registration went to (older configs: perens_annotation)
        self.registration_annotation = p.get("registration_annotation", p.get("perens_annotation"))
        self.data_root = p["data_root"]
        self.work_dir = p["work_dir"]
        self.cells_dir = p.get("cells_dir", "").format(**fmt)
        self.export_dir = p.get("export_dir", f"{self.work_dir}/export").format(**fmt)
        params = p["registration_params"]
        self.registration_params = params if os.path.isabs(params) else os.path.join(base, params)
        r = c["registration"]
        self.dir_pattern = r["dir_pattern"]
        self.channel_glob = r["channel_glob"]
        self.raw_ch0_glob = r.get("raw_ch0_glob", "")
        self.voxel_um = float(r["voxel_um"])
        self.registration_atlas_um = float(r.get("registration_atlas_um", 20.0))
        self.params = pd.read_csv(self.registration_params, dtype=str).set_index("brain")

        # [fit]: profile "default" (the full pipeline: candidate fits, report, review) or "aster" (the source
        # repository's single fit per brain with its settings unchanged)
        f = c.get("fit", {})
        self.profile = f.get("profile", "default")
        if self.profile not in PROFILES:
            raise ValueError(f"profile must be one of {PROFILES}, not {self.profile!r}")
        self.hemispheres = tuple(int(h) for h in f.get("hemispheres", [1, 2]))
        self.lesion_mask = bool(f.get("lesion_mask", False))
        self.sharpen = tuple(float(a) for a in f.get("sharpen", [0, 1]))  # unsharp-mask amounts fitted (0 = none)
        self.channels_fit = f.get("channels")  # None = every channel present
        self.jobs = int(f.get("jobs", 4))
        self.threads = int(f.get("threads", 4))

        # [tracks] (optional): probe tracks in the report and on the review page
        t = c.get("tracks", {})
        self.tracks_glob = t.get("glob", "segmentation/sample_space/tracks/**/*.points")
        self.insertions = t.get("insertions", "")  # csv: mouse_name, probe_id, target_area
        self.track_target = t.get("target", "wS1")

        # [export] (optional): copy each mouse's final fit into its session folders
        e = c.get("export", {})
        self.anatomy_glob = e.get("anatomy_glob", "")  # e.g. "{data_root}/{mouse}/{mouse}_*/Anatomy"
        self.anatomy_subdir = e.get("anatomy_subdir", "wS1_barrel_registration")
        self.mouse_regex = e.get("mouse_regex", r"^([A-Za-z]+\d+)")
        self._template = None

    # ------------------------------------------------------------------ files
    @property
    def flatmap_crop(self):
        return f"{self.work_dir}/flatmap_atlas_crop.npy"

    @property
    def flatmap_crop_lo(self):
        return f"{self.work_dir}/flatmap_atlas_crop_lo.npy"

    @property
    def template_file(self):
        return f"{self.work_dir}/template.npz"

    @property
    def annotation(self):
        return f"{self.atlas_dir}/annotation.tiff"

    def brain_dir(self, bid):
        """Fit outputs of a brain, as in the source repository: <work_dir>/<brain>/ (h1/, h2/, volumes, figures).
        A candidate fit of the default profile goes to <work_dir>/<brain>/candidates/<name>/ (same layout): the
        pipeline sets BARRELREG_OUT_DIR for it."""
        return os.environ.get("BARRELREG_OUT_DIR") or f"{self.work_dir}/{bid}"

    def home_dir(self, bid):
        """<work_dir>/<brain>: the chosen fit, candidates/, report/, chosen.json."""
        return f"{self.work_dir}/{bid}"

    def candidates_dir(self, bid):
        return f"{self.home_dir(bid)}/candidates"

    def report_dir(self, bid):
        return f"{self.home_dir(bid)}/report"

    @property
    def review_dir(self):
        return f"{self.work_dir}/review"

    @property
    def final_dir(self):
        return f"{self.work_dir}/final"

    def reg_dir(self, bid):
        """brainreg output folder of this brain (its row in registration_params fills the pattern)."""
        return self.dir_pattern.format(data_root=self.data_root, brain=bid, **self.params.loc[bid].to_dict())

    def ds_file(self, reg, ch):
        f = [f for f in glob.glob(f"{reg}/{self.channel_glob.format(ch=ch)}") if "standard" not in f]
        if not f:
            raise FileNotFoundError(f"no downsampled channel {ch} in {reg} (channel_glob {self.channel_glob})")
        return f[0]

    def channels(self, reg, max_ch=8):
        """Image channels with a downsampled file in this brainreg folder (0, 1, ...)."""
        return [c for c in range(max_ch)
                if any("standard" not in f for f in glob.glob(f"{reg}/{self.channel_glob.format(ch=c)}"))]

    def raw_ch0(self, bid):
        return glob.glob(self.raw_ch0_glob.format(data_root=self.data_root, brain=bid))[0]

    def registration_atlas(self):
        """Annotation of the coarse-registration atlas (.npy or .tiff), memory-mapped."""
        f = self.registration_annotation
        return np.load(f, mmap_mode="r") if f.endswith(".npy") else tifffile.memmap(f, mode="r")

    def template(self):
        if self._template is None:
            self._template = dict(np.load(self.template_file))
        return self._template
