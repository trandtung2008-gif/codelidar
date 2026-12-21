"""Explicit legacy function and class imports for regression and migration."""

from hamlo.analysis.reference import design_boundary as design_boundary
from hamlo.analysis.reference import design_from_params as design_from_params
from hamlo.analysis.reference import estimate_design as estimate_design
from hamlo.analysis.reference import surface_distance as surface_distance
from hamlo.analysis.sections import analyse_stations as analyse_stations
from hamlo.analysis.sections import section_specs as section_specs
from hamlo.analysis.sections import station_summary as station_summary
from hamlo.analysis.sections import summarise_surface_deviation as summarise_surface_deviation
from hamlo.analysis.segmentation import _angular_span as _angular_span
from hamlo.analysis.segmentation import _core_mask as _core_mask
from hamlo.analysis.segmentation import _cylinder_detail as _cylinder_detail
from hamlo.analysis.segmentation import _plane_detail as _plane_detail
from hamlo.analysis.segmentation import _segment_shaft_surfaces as _segment_shaft_surfaces
from hamlo.analysis.segmentation import _shaft_wall_detail as _shaft_wall_detail
from hamlo.analysis.segmentation import _wall_detail as _wall_detail
from hamlo.analysis.segmentation import segment_surfaces as segment_surfaces
from hamlo.analysis.shaft_volume import calculate_shaft_volumes as calculate_shaft_volumes
from hamlo.analysis.shaft_volume import shaft_volume_radii as shaft_volume_radii
from hamlo.analysis.shaft_volume import shaft_volume_reference as shaft_volume_reference
from hamlo.analysis.surface import analyse_surface as analyse_surface
from hamlo.analysis.surface import classify_surface_zone as classify_surface_zone
from hamlo.analysis.surface import cluster_changed as cluster_changed
from hamlo.analysis.surface import cycle_comparison as cycle_comparison
from hamlo.analysis.surface import estimate_normals as estimate_normals
from hamlo.analysis.surface import recalc_threshold as recalc_threshold
from hamlo.analysis.surface import summarise_surface as summarise_surface
from hamlo.analysis.surface import surface_core_filter as surface_core_filter
from hamlo.analysis.surface import surface_distances as surface_distances
from hamlo.analysis.surface import surface_icp_note as surface_icp_note
from hamlo.analysis.tunnel import bin_radius_grid as bin_radius_grid
from hamlo.analysis.tunnel import build_radius_grid as build_radius_grid
from hamlo.analysis.tunnel import polar_theta_r as polar_theta_r
from hamlo.analysis.tunnel import register_ransac as register_ransac
from hamlo.analysis.tunnel import robust_peak as robust_peak
from hamlo.analysis.tunnel import robust_peak_grid as robust_peak_grid
from hamlo.analysis.tunnel import stable_mask as stable_mask
from hamlo.app import main as main
from hamlo.config import DATA_DIR as DATA_DIR
from hamlo.config import GAUSS_SIGMA_Z as GAUSS_SIGMA_Z
from hamlo.config import INPUT_EXTS as INPUT_EXTS
from hamlo.config import MAX_LOAD_POINTS as MAX_LOAD_POINTS
from hamlo.config import MEDFILT_SIZE as MEDFILT_SIZE
from hamlo.config import R0 as R0
from hamlo.config import RANSAC_ITERS as RANSAC_ITERS
from hamlo.config import RANSAC_MAX_SAMPLE as RANSAC_MAX_SAMPLE
from hamlo.config import RANSAC_TAU as RANSAC_TAU
from hamlo.config import ROBUST_PEAK_FRAC as ROBUST_PEAK_FRAC
from hamlo.config import ROBUST_PEAK_MIN as ROBUST_PEAK_MIN
from hamlo.config import SAVGOL_POLY as SAVGOL_POLY
from hamlo.config import SAVGOL_WINDOW as SAVGOL_WINDOW
from hamlo.config import SEC_CORE_MARGIN as SEC_CORE_MARGIN
from hamlo.config import SEC_END_BAND as SEC_END_BAND
from hamlo.config import SEC_MIN_PTS as SEC_MIN_PTS
from hamlo.config import SEC_OB_LIMIT as SEC_OB_LIMIT
from hamlo.config import SEC_OB_TOL as SEC_OB_TOL
from hamlo.config import SEC_REF_LEN as SEC_REF_LEN
from hamlo.config import SEC_SHAFT_BOTTOM_BAND as SEC_SHAFT_BOTTOM_BAND
from hamlo.config import SEC_SHAFT_DENSITY_FRAC as SEC_SHAFT_DENSITY_FRAC
from hamlo.config import SEC_SHAFT_DZ_RATIO as SEC_SHAFT_DZ_RATIO
from hamlo.config import SEC_SHAFT_MIN_DEPTH as SEC_SHAFT_MIN_DEPTH
from hamlo.config import SEC_SHAFT_MIN_WIDTH as SEC_SHAFT_MIN_WIDTH
from hamlo.config import SEC_SHAFT_RADIAL_TOL as SEC_SHAFT_RADIAL_TOL
from hamlo.config import SEC_SHAFT_SPREAD_TOL as SEC_SHAFT_SPREAD_TOL
from hamlo.config import SEC_SHAFT_STABLE_RATIO as SEC_SHAFT_STABLE_RATIO
from hamlo.config import SEC_SHAFT_WALL_BAND as SEC_SHAFT_WALL_BAND
from hamlo.config import SEC_SLAB_HALF as SEC_SLAB_HALF
from hamlo.config import SEC_SLICE_MAX_PTS as SEC_SLICE_MAX_PTS
from hamlo.config import SEC_STATION_MAX_PTS as SEC_STATION_MAX_PTS
from hamlo.config import SEC_STATION_STEP as SEC_STATION_STEP
from hamlo.config import SEC_UB_RATIO_MAX as SEC_UB_RATIO_MAX
from hamlo.config import SEC_UB_TOL as SEC_UB_TOL
from hamlo.config import SHAFT_VOLUME_MIN_HALF_POINTS as SHAFT_VOLUME_MIN_HALF_POINTS
from hamlo.config import SHAFT_VOLUME_RADIAL_SPREAD as SHAFT_VOLUME_RADIAL_SPREAD
from hamlo.config import SHAFT_VOLUME_SECTORS as SHAFT_VOLUME_SECTORS
from hamlo.config import SHAFT_VOLUME_SOURCE as SHAFT_VOLUME_SOURCE
from hamlo.config import STABLE_THETA_LIM as STABLE_THETA_LIM
from hamlo.config import STABLE_Z_HI as STABLE_Z_HI
from hamlo.config import STABLE_Z_LO as STABLE_Z_LO
from hamlo.config import STD_THETA as STD_THETA
from hamlo.config import SURF_CONFIG as SURF_CONFIG
from hamlo.config import SURF_CORE_SPACING as SURF_CORE_SPACING
from hamlo.config import SURF_DEPTH as SURF_DEPTH
from hamlo.config import SURF_K_DIST as SURF_K_DIST
from hamlo.config import SURF_K_NORMAL as SURF_K_NORMAL
from hamlo.config import SURF_MAX_CORES as SURF_MAX_CORES
from hamlo.config import SURF_MIN_ZONE_CORES as SURF_MIN_ZONE_CORES
from hamlo.config import SURF_ORDER_NOTE as SURF_ORDER_NOTE
from hamlo.config import SURF_STARTUP_CONFIG as SURF_STARTUP_CONFIG
from hamlo.config import SURF_THRESHOLD_MM as SURF_THRESHOLD_MM
from hamlo.config import SURF_VOXEL_REF as SURF_VOXEL_REF
from hamlo.config import SURF_VOXEL_TGT as SURF_VOXEL_TGT
from hamlo.config import SURF_ZONE_VOXEL as SURF_ZONE_VOXEL
from hamlo.config import Z_LEVELS as Z_LEVELS
from hamlo.geometry.axes import _shaft_depth_cut as _shaft_depth_cut
from hamlo.geometry.axes import _shaft_section_stable as _shaft_section_stable
from hamlo.geometry.axes import evaluate_tunnel_data as evaluate_tunnel_data
from hamlo.geometry.axes import find_tunnel_axis_and_boundaries as find_tunnel_axis_and_boundaries
from hamlo.geometry.cloud import icp_align as icp_align
from hamlo.geometry.cloud import subsample_points as subsample_points
from hamlo.geometry.cloud import voxel_downsample as voxel_downsample
from hamlo.geometry.fitting import _mad_sigma as _mad_sigma
from hamlo.geometry.fitting import _safe_range as _safe_range
from hamlo.geometry.fitting import robust_circle_fit as robust_circle_fit
from hamlo.geometry.fitting import robust_plane_fit as robust_plane_fit
from hamlo.io.dependencies import HAS_PYE57 as HAS_PYE57
from hamlo.io.dependencies import openpyxl as openpyxl
from hamlo.io.dependencies import pye57 as pye57
from hamlo.io.discovery import _natural_key as _natural_key
from hamlo.io.discovery import discover_files_in as discover_files_in
from hamlo.io.discovery import get_last_folder as get_last_folder
from hamlo.io.point_cloud import read_e57_points as read_e57_points
from hamlo.io.point_cloud import read_point_cloud as read_point_cloud
from hamlo.io.topcon import read_topcon_alg as read_topcon_alg
from hamlo.io.topcon import validate_topcon_e57 as validate_topcon_e57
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
from hamlo.ui.viewer import Fast3DViewer as Fast3DViewer
from hamlo.ui.viewer import _project3d as _project3d
