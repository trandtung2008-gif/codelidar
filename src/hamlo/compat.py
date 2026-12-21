"""Explicit legacy function and class imports for regression and migration."""

from hamlo.analysis.reference import (
    design_boundary as design_boundary,
    design_from_params as design_from_params,
    estimate_design as estimate_design,
    surface_distance as surface_distance,
)
from hamlo.analysis.sections import (
    analyse_stations as analyse_stations,
    section_specs as section_specs,
    station_summary as station_summary,
    summarise_surface_deviation as summarise_surface_deviation,
)
from hamlo.analysis.segmentation import (
    _angular_span as _angular_span,
    _core_mask as _core_mask,
    _cylinder_detail as _cylinder_detail,
    _plane_detail as _plane_detail,
    _segment_shaft_surfaces as _segment_shaft_surfaces,
    _shaft_wall_detail as _shaft_wall_detail,
    _wall_detail as _wall_detail,
    segment_surfaces as segment_surfaces,
)
from hamlo.analysis.shaft_volume import (
    calculate_shaft_volumes as calculate_shaft_volumes,
    shaft_volume_radii as shaft_volume_radii,
    shaft_volume_reference as shaft_volume_reference,
)
from hamlo.analysis.surface import (
    analyse_surface as analyse_surface,
    classify_surface_zone as classify_surface_zone,
    cluster_changed as cluster_changed,
    cycle_comparison as cycle_comparison,
    estimate_normals as estimate_normals,
    recalc_threshold as recalc_threshold,
    summarise_surface as summarise_surface,
    surface_core_filter as surface_core_filter,
    surface_distances as surface_distances,
    surface_icp_note as surface_icp_note,
)
from hamlo.analysis.tunnel import (
    bin_radius_grid as bin_radius_grid,
    build_radius_grid as build_radius_grid,
    polar_theta_r as polar_theta_r,
    register_ransac as register_ransac,
    robust_peak as robust_peak,
    robust_peak_grid as robust_peak_grid,
    stable_mask as stable_mask,
)
from hamlo.config import (
    DATA_DIR as DATA_DIR,
    GAUSS_SIGMA_Z as GAUSS_SIGMA_Z,
    INPUT_EXTS as INPUT_EXTS,
    MAX_LOAD_POINTS as MAX_LOAD_POINTS,
    MEDFILT_SIZE as MEDFILT_SIZE,
    R0 as R0,
    RANSAC_ITERS as RANSAC_ITERS,
    RANSAC_MAX_SAMPLE as RANSAC_MAX_SAMPLE,
    RANSAC_TAU as RANSAC_TAU,
    ROBUST_PEAK_FRAC as ROBUST_PEAK_FRAC,
    ROBUST_PEAK_MIN as ROBUST_PEAK_MIN,
    SAVGOL_POLY as SAVGOL_POLY,
    SAVGOL_WINDOW as SAVGOL_WINDOW,
    SEC_CORE_MARGIN as SEC_CORE_MARGIN,
    SEC_END_BAND as SEC_END_BAND,
    SEC_MIN_PTS as SEC_MIN_PTS,
    SEC_OB_LIMIT as SEC_OB_LIMIT,
    SEC_OB_TOL as SEC_OB_TOL,
    SEC_REF_LEN as SEC_REF_LEN,
    SEC_SHAFT_BOTTOM_BAND as SEC_SHAFT_BOTTOM_BAND,
    SEC_SHAFT_DENSITY_FRAC as SEC_SHAFT_DENSITY_FRAC,
    SEC_SHAFT_DZ_RATIO as SEC_SHAFT_DZ_RATIO,
    SEC_SHAFT_MIN_DEPTH as SEC_SHAFT_MIN_DEPTH,
    SEC_SHAFT_MIN_WIDTH as SEC_SHAFT_MIN_WIDTH,
    SEC_SHAFT_RADIAL_TOL as SEC_SHAFT_RADIAL_TOL,
    SEC_SHAFT_SPREAD_TOL as SEC_SHAFT_SPREAD_TOL,
    SEC_SHAFT_STABLE_RATIO as SEC_SHAFT_STABLE_RATIO,
    SEC_SHAFT_WALL_BAND as SEC_SHAFT_WALL_BAND,
    SEC_SLAB_HALF as SEC_SLAB_HALF,
    SEC_SLICE_MAX_PTS as SEC_SLICE_MAX_PTS,
    SEC_STATION_MAX_PTS as SEC_STATION_MAX_PTS,
    SEC_STATION_STEP as SEC_STATION_STEP,
    SEC_UB_RATIO_MAX as SEC_UB_RATIO_MAX,
    SEC_UB_TOL as SEC_UB_TOL,
    SHAFT_VOLUME_MIN_HALF_POINTS as SHAFT_VOLUME_MIN_HALF_POINTS,
    SHAFT_VOLUME_RADIAL_SPREAD as SHAFT_VOLUME_RADIAL_SPREAD,
    SHAFT_VOLUME_SECTORS as SHAFT_VOLUME_SECTORS,
    SHAFT_VOLUME_SOURCE as SHAFT_VOLUME_SOURCE,
    STABLE_THETA_LIM as STABLE_THETA_LIM,
    STABLE_Z_HI as STABLE_Z_HI,
    STABLE_Z_LO as STABLE_Z_LO,
    STD_THETA as STD_THETA,
    SURF_CONFIG as SURF_CONFIG,
    SURF_CORE_SPACING as SURF_CORE_SPACING,
    SURF_DEPTH as SURF_DEPTH,
    SURF_K_DIST as SURF_K_DIST,
    SURF_K_NORMAL as SURF_K_NORMAL,
    SURF_MAX_CORES as SURF_MAX_CORES,
    SURF_MIN_ZONE_CORES as SURF_MIN_ZONE_CORES,
    SURF_ORDER_NOTE as SURF_ORDER_NOTE,
    SURF_STARTUP_CONFIG as SURF_STARTUP_CONFIG,
    SURF_THRESHOLD_MM as SURF_THRESHOLD_MM,
    SURF_VOXEL_REF as SURF_VOXEL_REF,
    SURF_VOXEL_TGT as SURF_VOXEL_TGT,
    SURF_ZONE_VOXEL as SURF_ZONE_VOXEL,
    Z_LEVELS as Z_LEVELS,
)
from hamlo.geometry.axes import (
    _shaft_depth_cut as _shaft_depth_cut,
    _shaft_section_stable as _shaft_section_stable,
    evaluate_tunnel_data as evaluate_tunnel_data,
    find_tunnel_axis_and_boundaries as find_tunnel_axis_and_boundaries,
)
from hamlo.geometry.cloud import (
    icp_align as icp_align,
    subsample_points as subsample_points,
    voxel_downsample as voxel_downsample,
)
from hamlo.geometry.fitting import (
    _mad_sigma as _mad_sigma,
    _safe_range as _safe_range,
    robust_circle_fit as robust_circle_fit,
    robust_plane_fit as robust_plane_fit,
)
from hamlo.io.dependencies import (
    HAS_PYE57 as HAS_PYE57,
    openpyxl as openpyxl,
    pye57 as pye57,
)
from hamlo.io.discovery import (
    _natural_key as _natural_key,
    discover_files_in as discover_files_in,
    get_last_folder as get_last_folder,
)
from hamlo.io.point_cloud import (
    read_e57_points as read_e57_points,
    read_point_cloud as read_point_cloud,
)
from hamlo.io.topcon import (
    read_topcon_alg as read_topcon_alg,
    validate_topcon_e57 as validate_topcon_e57,
)
from hamlo.ui.section_dialog import (
    DecompositionDialog as DecompositionDialog,
)
from hamlo.ui.shaft_volume_panel import (
    ShaftVolumePanel as ShaftVolumePanel,
)
from hamlo.ui.surface_app import (
    SurfaceMonitorApp as SurfaceMonitorApp,
)
from hamlo.ui.surface_plots import (
    SurfaceOverlayDialog as SurfaceOverlayDialog,
)
from hamlo.ui.tunnel_app import (
    MultiDayTunnelApp as MultiDayTunnelApp,
)
from hamlo.ui.viewer import (
    Fast3DViewer as Fast3DViewer,
    _project3d as _project3d,
)
from hamlo.app import main as main
