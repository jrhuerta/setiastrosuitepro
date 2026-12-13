"""
Centralized command ID normalization table.
Used by both the command drop handler and the preview command store
to ensure consistent cid strings throughout the replay system.

Scope: this table is the vocabulary for the *replay / bundle* system —
tools that produce a repeatable, headless single-image edit. Canonical cids
match the reg() names in MainWindow._create_actions.

normalize_command_id() passes any unknown id through unchanged (lower-cased),
so tools that are NOT replayable steps are intentionally omitted here:
  - viewers / analysis:  histogram, psf_viewer, image_peeker, image_compare,
    magnitude_tool, snr_tool, dither_analysis, isophote, whats_in_my_sky,
    whats_in_my_image, finder_chart, atlas, exo_detector, supernova_hunter,
    lunar_solver
  - capture / stacking:  blink, live_stacking, quick_stack, stacking_suite,
    planetary_stacker
  - project / view I/O:  open, save_as, checkpoint_save, undo, redo,
    project_new/save/load, view_bundles, function_bundles, zoom_1_1, autostretch
    (export_fits IS a replayable bundle step — see aliases below)
  - masks / interactive: create_mask, invert_mask, remove_mask, show_mask,
    hide_mask, blemish_blaster, clone_stamp, signature positioning, star_spikes,
    astrospike, slap, mosaic_master, surface_mosaic, planet_projection, flythrough
  - not-yet-headless single-image edits (add when they gain a headless path):
    ppp, freqsep, selective_color, selective_lum, mono_to_rgb, nbtorgb,
    narrowband_normalization, narrowband_integration, contsub, nbextract,
    add_stars

canonical_command_id() is the one lookup for every caller. It reads this
table first, then the spellings that only the script commands
(ops/commands.py) or the History labels (HISTORY_LABEL_COMMAND_IDS below)
know. The tool-layer aliases in tool_specs/ (stretch, wb, halo, histogram …)
are command-line words and are deliberately not read here.
"""

from setiastro.saspro.ops import commands as _script_commands

COMMAND_ID_ALIASES: dict[str, str] = {
    # ---- geometry ----
    "flip_horizontal": "geom_flip_horizontal",
    "geom_flip_h": "geom_flip_horizontal",
    "geom_flip_horizontal": "geom_flip_horizontal",
    "flip_vertical": "geom_flip_vertical",
    "geom_flip_v": "geom_flip_vertical",
    "geom_flip_vertical": "geom_flip_vertical",
    "geom_rotate_clockwise": "geom_rotate_clockwise",
    "rotate_clockwise": "geom_rotate_clockwise",
    "geom_rot_cw": "geom_rotate_clockwise",
    "rotate_counterclockwise": "geom_rotate_counterclockwise",
    "geom_rot_ccw": "geom_rotate_counterclockwise",
    "geom_rotate_counterclockwise": "geom_rotate_counterclockwise",
    "rotate_180": "geom_rotate_180",
    "geom_rot_180": "geom_rotate_180",
    "geom_rotate_180": "geom_rotate_180",
    "rotate_any": "geom_rotate_any",
    "rotate_arbitrary": "geom_rotate_any",
    "geom_rotate_any": "geom_rotate_any",
    "invert": "geom_invert",
    "geom_invert": "geom_invert",
    "rescale": "geom_rescale",
    "geom_rescale": "geom_rescale",
    "geom_resize_canvas": "geom_resize_canvas",
    "resize_canvas": "geom_resize_canvas",

    # ---- stretch / tone ----
    "stat_stretch": "stat_stretch",
    "statistical_stretch": "stat_stretch",
    "statistical stretch": "stat_stretch",
    "star_stretch": "star_stretch",
    "star stretch": "star_stretch",
    "levels": "levels",
    "histogram_transform": "levels",
    "histogram transform": "levels",
    "histogram transformation": "levels",
    # NOTE: 'histogram' (bare) is a SEPARATE viewer action in reg()
    # (act_histogram), NOT Levels. Deliberately not aliased to 'levels'
    # (it used to be — that was a mis-route for the histogram viewer).
    "ghs": "ghs",
    "hyperbolic_stretch": "ghs",
    "generalized_hyperbolic_stretch": "ghs",
    "universal_hyperbolic_stretch": "ghs",
    "uhs": "ghs",
    "hyperbolic stretch": "ghs",
    "generalized hyperbolic stretch": "ghs",
    "curves": "curves",
    "pedestal": "pedestal",
    "linear_fit": "linear_fit",
    "linear fit": "linear_fit",

    # ---- background / color ----
    "abe": "abe",
    "automatic_background_extraction": "abe",
    "srgc": "srgc",
    "survey_gradient": "srgc",

    # spectrophotometric colour calibration (spectral_calibration_preset)
    "sfcc": "sfcc",
    "spcc": "sfcc",
    "sssc": "sssc",
    "survey_reference_gradient_correction": "srgc",
    "graxpert": "graxpert",
    "grax": "graxpert",
    "remove_gradient_graxpert": "graxpert",
    "background_neutral": "background_neutral",
    "background neutralization": "background_neutral",
    "background neutralisation": "background_neutral",
    "white_balance": "white_balance",
    "white balance": "white_balance",
    "remove_green": "remove_green",
    "remove green": "remove_green",
    "scnr": "remove_green",
    "scnr (remove green)": "remove_green",
    "remove green (scnr)": "remove_green",
    "satchroma": "satchroma",
    "sat_chroma": "satchroma",
    "sat chroma": "satchroma",
    "fx": "fx",

    # ---- stars ----
    "remove_stars": "remove_stars",
    "star_removal": "remove_stars",
    "starnet": "remove_stars",
    "darkstar": "remove_stars",

    # ---- AI tools ----
    "aberrationai": "aberrationai",
    "aberration_ai": "aberrationai",   # ops/commands.py's canonical spelling
    "aberration": "aberrationai",
    "ai_aberration": "aberrationai",
    "aberration correction (ai)": "aberrationai",
    "cosmic": "cosmic_clarity",
    "cosmicclarity": "cosmic_clarity",
    "cosmic_clarity": "cosmic_clarity",
    "cosmic clarity": "cosmic_clarity",
    "cosmic clarity – denoise": "cosmic_clarity",
    "cosmic clarity – sharpen": "cosmic_clarity",
    "cosmic clarity - denoise": "cosmic_clarity",
    "cosmic clarity - sharpen": "cosmic_clarity",
    # NOTE: cosmicclaritysat (satellite trail removal) is a DISTINCT tool —
    # keep it self-mapped so nothing collapses it into cosmic_clarity.
    "cosmicclaritysat": "cosmicclaritysat",
    "syqontools": "syqontools",
    "rcastro": "rcastro",
    "rc_astro": "rcastro",
    "rc-astro": "rcastro",
    "rc astro": "rcastro",
    "blurxterminator": "rcastro",
    "starxterminator": "rcastro",
    "noisexterminator": "rcastro",

    # ---- processing ----
    "texture_clarity": "texture_clarity",
    "texture and clarity": "texture_clarity",
    "texture clarity": "texture_clarity",
    "crop": "crop",
    "geom_crop": "crop",
    "wavescale_hdr": "wavescale_hdr",
    "wavescalehdr": "wavescale_hdr",
    "wavescale": "wavescale_hdr",
    "wavescale_dark_enhance": "wavescale_dark_enhance",
    "wavescale_dark_enhancer": "wavescale_dark_enhance",
    "wavescale dark enhancer": "wavescale_dark_enhance",
    "wsde": "wavescale_dark_enhance",
    "dark_enhancer": "wavescale_dark_enhance",
    "clahe": "clahe",
    "morphology": "morphology",
    "pixel_math": "pixel_math",
    "pixel math": "pixel_math",
    "halo_b_gon": "halo_b_gon",
    "halo-b-gon": "halo_b_gon",
    "convo": "convo",
    "convolution": "convo",
    "deconvolution": "convo",
    "convo_deconvo": "convo",
    "cosmetic_correction": "cosmetic_correction",
    "cosmetic correction": "cosmetic_correction",
    "cosmetic": "cosmetic_correction",
    "banding_blaster": "banding_blaster",
    "banding blaster": "banding_blaster",
    "banding": "banding_blaster",
    "banding_reduction": "banding_blaster",
    "banding reduction": "banding_blaster",
    "unwarp": "unwarp",
    "remove_sip": "unwarp",
    "remove sip": "unwarp",
    "multiscale_decomp": "multiscale_decomp",
    "multiscale decomposition": "multiscale_decomp",
    "multiscale": "multiscale_decomp",
    "signature_insert": "signature_insert",
    "signature / insert": "signature_insert",
    "signature": "signature_insert",
    "debayer": "debayer",

    # ---- luminance / channels ----
    "rgb_to_mono": "rgb_to_mono",
    "rgb to mono": "rgb_to_mono",
    "rgb → mono": "rgb_to_mono",
    "rgb2mono": "rgb_to_mono",
    "convert_to_mono": "rgb_to_mono",
    "mono_to_rgb": "mono_to_rgb",
    "mono to rgb": "mono_to_rgb",
    "mono → rgb": "mono_to_rgb",
    "mono2rgb": "mono_to_rgb",
    "convert_to_rgb": "mono_to_rgb",
    "swap_rb": "swap_rb",
    "swap_r_b": "swap_rb",
    "swap r/b": "swap_rb",
    "swap r ↔ b": "swap_rb",
    "extract_luminance": "extract_luminance",
    "extract luminance": "extract_luminance",
    "extract_luma": "extract_luminance",
    "recombine_luminance": "recombine_luminance",
    "recombine luminance": "recombine_luminance",
    "recombine_luma": "recombine_luminance",
    "rgb_extract": "rgb_extract",
    "rgb extract": "rgb_extract",
    "extract_rgb": "rgb_extract",
    "rgb_combine": "rgb_combine",
    "rgb combine": "rgb_combine",
    "combine_rgb": "rgb_combine",

    # ---- combine / alignment / astrometry ----
    "image_combine": "image_combine",
    "image combine": "image_combine",
    "hdr_composition": "hdr_composition",
    "hdr composition": "hdr_composition",
    "hdrcomposition": "hdr_composition",
    "star_alignment": "star_align",
    "align_stars": "star_align",
    "star align": "star_align",
    "star_align": "star_align",
    "star_register": "star_register",
    "stellar_registration": "star_register",
    "star registration": "star_register",
    "rgb_align": "rgb_align",
    "rgb align": "rgb_align",
    "plate_solve": "plate_solve",
    "plate solve": "plate_solve",
    "platesolve": "plate_solve",

    # ---- export / I/O steps used in function bundles ----
    "export_fits": "export_fits",
    "export fits": "export_fits",
    "save_fits": "export_fits",
    "save as fits": "export_fits",
}


# History step names (lower-cased) → command id, used by History Explorer and
# replay_last_action_on_base. Moved here from history_explorer.py, which still
# imports it as _NAME_TO_COMMAND_ID.
HISTORY_LABEL_COMMAND_IDS: dict[str, str] = {
    # Background neutralization / WB
    "background neutralization": "background_neutral",
    "background neutralisation": "background_neutral",
    "background neutral": "background_neutral",
    "bn": "background_neutral",
    "white balance": "white_balance",

    # Simple tools with no real preset
    "pedestal removal": "pedestal",
    "pedestal": "pedestal",
    "linear fit": "linear_fit",

    # Stretching / tone tools
    "statistical stretch": "stat_stretch",
    "stat stretch": "stat_stretch",
    "star stretch": "star_stretch",
    "curves": "curves",
    "ghs": "ghs",
    "generalized hyperbolic stretch": "ghs",
    "levels": "levels",
    "histogram transform": "levels",
    "histogram transformation": "levels",

    # Background/gradient
    "abe": "abe",
    "automatic background extraction": "abe",
    "adbe": "abe",
    "graxpert": "graxpert",

    # Star / color tools
    "remove stars": "remove_stars",
    "remove green": "remove_green",

    # Convolution / deconvolution
    "convo / deconvo": "convo",
    "convo/deconvo": "convo",
    "convolution / deconvolution": "convo",
    "convolution": "convo",
    "deconvolution": "convo",

    # Wavescale tools
    "wavescale hdr": "wavescale_hdr",
    "wave scale hdr": "wavescale_hdr",
    "wavescale dark enhancer": "wavescale_dark_enhance",
    "wave scale dark enhancer": "wavescale_dark_enhance",
    "dark structure enhance": "wavescale_dark_enhance",

    # Other image-processing tools
    "clahe": "clahe",
    "morphology": "morphology",
    "pixel math": "pixel_math",
    "pixelmath": "pixel_math",
    "halo-b-gon": "halo_b_gon",
    "halo b gon": "halo_b_gon",
    "aberration ai": "aberrationai",
    "cosmic clarity": "cosmic_clarity",
    "rgb → mono": "rgb_to_mono",
    "rgb to mono": "rgb_to_mono",
    "mono → rgb": "mono_to_rgb",
    "mono to rgb": "mono_to_rgb",
    "swap r ↔ b": "swap_rb",
    "swap r/b": "swap_rb",
}

_OTHER_SPELLINGS: dict[str, str] | None = None


def _other_spellings() -> dict[str, str]:
    """Spellings the script commands or History labels know and COMMAND_ID_ALIASES
    does not, each mapped to the id COMMAND_ID_ALIASES gives its target. Built once."""
    global _OTHER_SPELLINGS
    if _OTHER_SPELLINGS is None:
        pairs = list(_script_commands.ALIASES.items())
        for spec in _script_commands.COMMAND_REGISTRY.values():
            pairs += [(alias, spec.id) for alias in spec.aliases]
        pairs += list(HISTORY_LABEL_COMMAND_IDS.items())
        out: dict[str, str] = {}
        for spelling, target in pairs:
            key = str(spelling or "").strip().lower()
            if key and key not in COMMAND_ID_ALIASES:
                out.setdefault(key, COMMAND_ID_ALIASES.get(target, target))
        _OTHER_SPELLINGS = out
    return _OTHER_SPELLINGS


def canonical_command_id(cid: str) -> str:
    """The one id for any command spelling: a toolbar id, a script alias or a
    History label. An unknown spelling comes back stripped and lower-cased."""
    key = str(cid or "").strip().lower()
    if key in COMMAND_ID_ALIASES:
        return COMMAND_ID_ALIASES[key]
    return _other_spellings().get(key, key)


def normalize_command_id(cid: str) -> str:
    """Normalize a raw command id or step name to the canonical cid string."""
    return canonical_command_id(cid)
