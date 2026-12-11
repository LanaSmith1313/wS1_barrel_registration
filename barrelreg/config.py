"""Paths, profile and per-brain registration lookup, read from a TOML file (see config.example.toml).

Minimal config: [paths] brainreg (one brainreg output folder per brain, {brain} = brain ID) and work_dir. Everything else
has a default: the barrel atlas and the atlas brainreg used come from brainglobe (downloaded on first use), the voxel
size from that atlas, the image channels from the brainreg folder, the barrel template from the release assets.
The older layout (data_root + registration_params + [registration] dir_pattern) still works.
"""
import glob
import json
import os
import re
import tomllib
import urllib.request

import numpy as np
import pandas as pd
import tifffile

PROFILES = ("default", "aster")
BARREL_ATLAS = "allen_mouse_bluebrain_barrels_10um"
# barrel template (built by build-template from the Blue Brain flatmap of this atlas): downloaded when missing
TEMPLATE_URL = "https://github.com/abisi/wS1_barrel_registration/releases/download/template-v1/template.npz"


def open_volume(f):
    """A .npy or .tiff volume, memory-mapped."""
    return np.load(f, mmap_mode="r") if str(f).endswith(".npy") else tifffile.memmap(f, mode="r")


def brainglobe_annotation(name, cache_dir):
    """(annotation file, resolution um) of a brainglobe atlas, downloaded to ~/.brainglobe if missing. Atlases in the
    newer brainglobe format (no annotation.tiff) are written once to <cache_dir>/<name>_annotation.npy."""
    idx = f"{cache_dir}/atlases.json"
    known = json.load(open(idx)) if os.path.exists(idx) else {}
    if name in known and os.path.exists(known[name]["file"]):
        return known[name]["file"], known[name]["resolution_um"]
    try:
        from brainglobe_atlasapi import BrainGlobeAtlas
    except ImportError:
        raise SystemExit(f"atlas {name}: pip install brainglobe-atlasapi, or set [paths] atlas_dir / "
                         "registration_annotation") from None
    print(f"atlas {name}: loading with brainglobe (downloaded on first use) ...", flush=True)
    a = BrainGlobeAtlas(name, check_latest=False)
    res = float(a.resolution[0])
    f = os.path.join(str(a.root_dir), "annotation.tiff")
    if not os.path.exists(f):
        os.makedirs(cache_dir, exist_ok=True)
        f = f"{cache_dir}/{name}_annotation.npy"
        np.save(f + ".part.npy", np.asarray(a.annotation))
        os.replace(f + ".part.npy", f)
    known[name] = dict(file=f, resolution_um=res)
    json.dump(known, open(idx, "w"), indent=1)
    return f, res


class Config:
    def __init__(self, path):
        with open(path, "rb") as f:
            c = tomllib.load(f)
        self.path = os.path.abspath(path)
        base = os.path.dirname(self.path)
        p = c["paths"]
        rel = lambda x: x if not x or os.path.isabs(x) else os.path.join(base, x)
        self.data_root = p.get("data_root", "")
        fmt = dict(data_root=self.data_root)
        self.work_dir = rel(p["work_dir"].format(**fmt))
        self._atlas_dir = p.get("atlas_dir")  # None: brainglobe
        self.flatmap_nrrd = p.get("flatmap_nrrd", "")  # only for convert-flatmap / build-template
        # annotation of the atlas the coarse registration went to (older configs: perens_annotation); None: the atlas
        # named in brainreg.json, from brainglobe
        self.registration_annotation = p.get("registration_annotation", p.get("perens_annotation"))
        self.cells_dir = p.get("cells_dir", "").format(**fmt)
        self.export_dir = p.get("export_dir", f"{self.work_dir}/export").format(**fmt)
        r = c.get("registration", {})
        if "brainreg" in p:  # one pattern with {brain}: the brains are the folders it matches
            self.dir_pattern = p["brainreg"]
            self.params = self._find_brains(self.dir_pattern.format(data_root=self.data_root, brain="{brain}"))
            if p.get("brains"):
                self.params = self.params.loc[[b for b in p["brains"]]]
        else:  # brain table + dir_pattern
            self.registration_params = rel(p["registration_params"])
            self.dir_pattern = r["dir_pattern"]
            self.params = pd.read_csv(self.registration_params, dtype=str).set_index("brain")
        self.channel_glob = r.get("channel_glob", "downsampled_*ch_{ch}.tiff")
        self.raw_ch0_glob = r.get("raw_ch0_glob", "")
        self._voxel_um = r.get("voxel_um")
        self._registration_atlas_um = r.get("registration_atlas_um")

        # [fit]: profile "default" (the full pipeline: candidate fits, report, review) or "aster" (the source
        # repository's single fit per brain with its settings unchanged)
        f = c.get("fit", {})
        self.profile = f.get("profile", "default")
        if self.profile not in PROFILES:
            raise ValueError(f"profile must be one of {PROFILES}, not {self.profile!r}")
        # brainglobe hemisphere values (1 left, 2 right); profile default fits one
        self.hemispheres = tuple(int(h) for h in f.get("hemispheres", [1] if self.profile == "default" else [1, 2]))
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

    @staticmethod
    def _find_brains(pattern):
        if "{brain}" not in pattern:
            raise SystemExit(f"[paths] brainreg must contain {{brain}}: {pattern}")
        lit = lambda x: re.escape(x.replace("\\", "/")).replace(r"\*", "[^/]*")  # glob * in the pattern
        head, tail = pattern.split("{brain}", 1)
        rx = re.compile(f"^{lit(head)}(?P<brain>[^/]+){lit(tail)}$")
        found = {}
        for d in sorted(glob.glob(pattern.replace("{brain}", "*"))):
            m = rx.match(d.replace("\\", "/"))
            if m and os.path.exists(f"{d}/brainreg.json"):
                found.setdefault(m.group("brain"), d)
        if not found:
            raise SystemExit(f"no brainreg folder (with brainreg.json) matches {pattern}")
        return pd.DataFrame(dict(dir=[found[b] for b in sorted(found)]), index=pd.Index(sorted(found), name="brain"))

    # ------------------------------------------------------------------ atlases
    def brainreg_json(self, bid=None):
        bid = bid or self.params.index[0]
        f = f"{self.reg_dir(bid)}/brainreg.json"
        return json.load(open(f)) if os.path.exists(f) else {}

    @property
    def annotation(self):
        """Annotation file of the Allen + Blue Brain barrel atlas."""
        if self._atlas_dir:
            return f"{self._atlas_dir}/annotation.tiff"
        return brainglobe_annotation(BARREL_ATLAS, f"{self.work_dir}/atlas")[0]

    def _registration_atlas(self):
        """(annotation file, resolution um) of the atlas the brains were registered to."""
        if self.registration_annotation:
            return self.registration_annotation, float(self._registration_atlas_um or 20.0)
        name = self.brainreg_json().get("atlas")
        if not name:
            raise SystemExit("no atlas name in brainreg.json: set [paths] registration_annotation")
        return brainglobe_annotation(name, f"{self.work_dir}/atlas")

    @property
    def registration_atlas_um(self):
        """Voxel size (um) of the atlas the brains were registered to (brainreg's downsampled grid)."""
        if self._registration_atlas_um is None:
            self._registration_atlas_um = self._registration_atlas()[1]
        return float(self._registration_atlas_um)

    @property
    def voxel_um(self):
        """Voxel size (um) of the brainreg downsampled stacks: the registration atlas resolution."""
        return float(self._voxel_um if self._voxel_um is not None else self.registration_atlas_um)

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
        if "dir" in self.params.columns:
            return self.params.at[bid, "dir"]
        return self.dir_pattern.format(data_root=self.data_root, brain=bid, **self.params.loc[bid].to_dict())

    def channel_files(self, reg, max_ch=8):
        """{channel: downsampled stack} of a brainreg folder: the files matching channel_glob, or else downsampled.tiff
        (the registration channel, 0) then brainreg's additional channels (downsampled_<name>.tiff, 1, 2, ...)."""
        out = {}
        for c in range(max_ch):
            f = [f for f in sorted(glob.glob(f"{reg}/{self.channel_glob.format(ch=c)}"))
                 if not os.path.basename(f).startswith("downsampled_standard")]
            if f:
                out[c] = f[0]
        if out:
            return out
        fs = [f"{reg}/downsampled.tiff"] if os.path.exists(f"{reg}/downsampled.tiff") else []
        fs += [f for f in sorted(glob.glob(f"{reg}/downsampled_*.tiff"))
               if not os.path.basename(f).startswith("downsampled_standard")]
        return dict(enumerate(fs))

    def ds_file(self, reg, ch):
        f = self.channel_files(reg).get(ch)
        if not f:
            raise FileNotFoundError(f"no downsampled channel {ch} in {reg} (channel_glob {self.channel_glob})")
        return f

    def channels(self, reg, max_ch=8):
        """Image channels with a downsampled file in this brainreg folder (0, 1, ...)."""
        return sorted(self.channel_files(reg, max_ch))

    def raw_ch0(self, bid):
        return glob.glob(self.raw_ch0_glob.format(data_root=self.data_root, brain=bid))[0]

    def registration_atlas(self):
        """Annotation of the coarse-registration atlas (.npy or .tiff), memory-mapped."""
        return open_volume(self._registration_atlas()[0])

    def ensure_template(self):
        """work_dir/template.npz: built by build-template if a flatmap is configured, else downloaded."""
        if os.path.exists(self.template_file):
            return
        if self.flatmap_nrrd:
            raise SystemExit(f"no template in {self.work_dir}: run the convert-flatmap and build-template steps once")
        os.makedirs(self.work_dir, exist_ok=True)
        print(f"downloading the barrel template ({TEMPLATE_URL}) ...", flush=True)
        try:
            urllib.request.urlretrieve(TEMPLATE_URL, self.template_file + ".part")
        except Exception as e:
            raise SystemExit(f"could not download the template ({e}). Build it instead: set [paths] flatmap_nrrd to the "
                             "Blue Brain flatmap and run the convert-flatmap and build-template steps once") from None
        os.replace(self.template_file + ".part", self.template_file)

    def template(self):
        if self._template is None:
            self._template = dict(np.load(self.template_file))
        return self._template
