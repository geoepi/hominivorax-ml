#!/usr/bin/env Rscript

suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
})
script_dir <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))))
source(file.path(script_dir, "cartographic_style.R"))
source(file.path(script_dir, "interpretation_figures.R"))

render_cartography <- function(input_root, output_root, boundary_root, require_master, verify_existing) {
  input_root <- normalizePath(input_root, mustWork = TRUE)
  parent <- normalizePath(dirname(output_root), mustWork = TRUE)
  output_root <- file.path(parent, basename(output_root))
  destination_link <- Sys.readlink(output_root)
  if (output_root == input_root || startsWith(output_root, paste0(input_root, "/")) ||
      (!verify_existing && file.exists(output_root)) || (!is.na(destination_link) && nzchar(destination_link))) {
    stop("Use a new figure directory outside the numerical source root")
  }
  staging <- tempfile(paste0(".", basename(output_root), "-"), tmpdir = parent)
  if (!dir.create(staging)) stop("Unable to create a cartography staging directory")
  on.exit(unlink(staging, recursive = TRUE), add = TRUE)

  archive_rel <- "predictions/weekly_predictions.parquet"
  model_rel <- "model/fullfit_a3_model.json"
  qa_rel <- "manifests/geotiff_qa.csv"
  fit_rel <- "manifests/fullfit_fit_manifest.json"
  master_rel <- "structured_a3_fullfit_output_manifest.csv"
  identity <- function(rel) {
    paths <- file.path(input_root, rel)
    setNames(vapply(paths, a3_sha256, character(1)), rel)
  }
  master <- NULL
  master_identity <- character()
  if (file.exists(file.path(input_root, master_rel))) {
    master_files <- c(master_rel, "structured_a3_fullfit_output_manifest.json")
    master_identity <- identity(master_files)
    master <- fread(file.path(input_root, master_rel))
    for (rel in master_files) {
      sidecar <- paste0(rel, ".sha256")
      declared <- strsplit(readLines(file.path(input_root, sidecar), n = 1L), "[[:space:]]+")[[1]][1]
      if (!identical(declared, unname(master_identity[rel]))) stop("Invalid master sidecar: ", rel)
      master_identity <- c(master_identity, identity(sidecar))
    }
  } else if (require_master) {
    stop("A completed full-fit master manifest is required")
  }

  fit <- jsonlite::read_json(file.path(input_root, fit_rel))
  qa <- fread(file.path(input_root, qa_rel), select = c("week", "variable", "relative_path", "sha256", "model_sha", "fit_end_week"))
  metric_qa <- qa[variable %in% names(A3_METRICS) & week != "study_period"]
  weeks <- sort(unique(metric_qa$week))
  latest <- tail(weeks, 6L)
  dates <- as.Date(paste0(substr(latest, 1, 4), "-01-04"))
  dates <- dates - ((as.POSIXlt(dates)$wday + 6L) %% 7L) + 7L * (as.integer(substr(latest, 7, 8)) - 1L)
  stopifnot(
    identical(fit$status, "fit_complete"), identical(fit$model, "STRUCTURED_A3_FULLFIT"),
    length(latest) == 6L, all(diff(dates) == 7), !anyDuplicated(qa$relative_path),
    nrow(metric_qa) == length(A3_METRICS) * length(weeks),
    !anyDuplicated(metric_qa[, .(week, variable)]),
    length(unique(qa$model_sha)) == 1L, identical(unique(qa$fit_end_week), tail(weeks, 1L)),
    all(grepl("^(geotiff|raster_summaries)/[A-Za-z0-9_/-]+[.]tif$", qa$relative_path))
  )

  effect_selection <- "interpretation/effects/selected_effect_predictors.csv"
  interp_files <- c(
    "model/fullfit_a3_coefficients.csv", "interpretation/importance/predictive_importance.csv",
    "interpretation/effects/effect_response.csv", effect_selection,
    "interpretation/seasonality/seasonal_effect.csv"
  )
  source_rel <- c(archive_rel, model_rel, qa_rel, fit_rel, qa$relative_path, interp_files)
  sources <- identity(source_rel)
  if (!identical(unname(sources[qa$relative_path]), qa$sha256) ||
      !identical(unname(sources[model_rel]), unique(qa$model_sha))) {
    stop("GeoTIFF QA or fitted-model checksum mismatch")
  }
  if (!is.null(master)) {
    if (anyDuplicated(master$relative_path) ||
        !identical(unname(sources), master$sha256[match(names(sources), master$relative_path)])) {
      stop("Validated source files differ from the full-fit master manifest")
    }
  }

  columns <- c("week", "model_node_id", "raster_cell", "row", "column", "x", "y", "lon", "lat",
               names(A3_METRICS), "observed_count")
  predictions <- as.data.table(arrow::read_parquet(file.path(input_root, archive_rel), col_select = tidyselect::all_of(columns)))
  setorder(predictions, week, raster_cell)
  nodes <- predictions[week == latest[1], .(model_node_id, raster_cell, row, column, x, y, lon, lat)]
  node_columns <- names(nodes)
  stopifnot(
    identical(sort(unique(predictions$week)), weeks),
    nrow(nodes) == 10037L, !anyDuplicated(nodes$model_node_id), !anyDuplicated(nodes$raster_cell),
    nrow(predictions) == nrow(nodes) * length(weeks)
  )
  for (wk in weeks) {
    if (!identical(predictions[week == wk, ..node_columns], nodes)) stop("Grid changed in ", wk)
  }
  historical <- fread(file.path(
    script_dir, "../../p7b_science_figures/results/figure_03_focal_h1_map_data.csv"
  ), select = "model_node_id")
  extent_rows <- lapply(A3_EXTENTS, function(spec) a3_extent_cells(nodes, spec$bbox))
  texas_nodes <- nodes$model_node_id[extent_rows$MEXICO_TEXAS_BORDER_CORRIDOR]
  stopifnot(
    length(texas_nodes) == A3_EXTENTS$MEXICO_TEXAS_BORDER_CORRIDOR$expected_cells,
    setequal(texas_nodes, historical$model_node_id)
  )

  template <- terra::rast(file.path(input_root, metric_qa$relative_path[1L]))
  cells <- nodes$raster_cell
  xy <- terra::xyFromCell(template, cells)
  stopifnot(
    identical(as.integer(terra::cellFromXY(template, as.matrix(nodes[, .(x, y)]))), as.integer(cells)),
    all(terra::rowFromCell(template, cells) == nodes$row),
    all(terra::colFromCell(template, cells) == nodes$column),
    max(abs(xy - as.matrix(nodes[, .(x, y)]))) < 1e-6
  )
  ll <- sf::st_coordinates(sf::st_transform(sf::st_as_sf(nodes, coords = c("x", "y"),
                             crs = sf::st_crs(terra::crs(template))), 4326))
  if (max(abs(ll - as.matrix(nodes[, .(lon, lat)]))) > 1e-6) stop("Grid longitude/latitude mismatch")
  geometry <- a3_cell_geometry(template, cells)

  boundary_names <- unlist(lapply(A3_BOUNDARY_FILES, function(file) {
    Sys.glob(file.path(boundary_root, paste0(sub("[.]shp$", "", file), ".*")))
  }), use.names = FALSE)
  focal_boundary <- file.path(script_dir, "../../p7c_figure_refinement/results/boundaries/study_states_wgs84.csv")
  boundary_names <- c(boundary_names, focal_boundary)
  boundary_hashes <- setNames(vapply(boundary_names, a3_sha256, character(1)), basename(boundary_names))
  if (verify_existing) {
    prior <- jsonlite::read_json(file.path(output_root, "figure_manifest.json"))
    prior_sources <- unlist(prior$inputs_sha256)
    index_path <- file.path(output_root, "figure_manifest.csv")
    grid_path <- file.path(output_root, "grid_value_qa.csv")
    stopifnot(
      identical(prior$status, "complete"), identical(prior$specification, A3_CARTOGRAPHY_VERSION),
      identical(prior_sources[names(sources)], sources),
      identical(prior_sources[names(master_identity)[names(master_identity) %in% names(prior_sources)]],
                master_identity[names(master_identity) %in% names(prior_sources)]),
      identical(unlist(prior$boundary_sha256), boundary_hashes),
      identical(a3_sha256(index_path), prior$figure_manifest_sha256),
      identical(a3_sha256(grid_path), prior$grid_value_qa_sha256)
    )
    index <- fread(index_path, select = c("file", "sha256"))
    stopifnot(nrow(index) == prior$figure_files, !anyDuplicated(index$file),
              all(grepl("^[A-Za-z0-9_/-]+[.](png|pdf|gif)$", index$file)),
              identical(unname(vapply(file.path(output_root, index$file), a3_sha256, character(1))), index$sha256))
    message("Verified existing cartography: ", output_root)
    return(invisible(NULL))
  }
  boundaries <- a3_read_boundaries(boundary_root)
  focal_states <- sf::st_as_sf(fread(focal_boundary), wkt = "geometry_wkt", crs = 4326)
  countries <- boundaries$countries
  international_border <- local({
    previous <- sf::sf_use_s2(FALSE)
    on.exit(sf::sf_use_s2(previous))
    find_country <- function(code) sf::st_boundary(sf::st_make_valid(sf::st_geometry(countries[countries$ADM0_A3 == code, ])))
    suppressWarnings(sf::st_intersection(find_country("USA"), find_country("MEX")))
  })
  border_lines <- suppressWarnings(sf::st_collection_extract(international_border, "LINESTRING"))
  border_xy <- sf::st_coordinates(border_lines)
  border_bbox <- A3_EXTENTS$US_MEXICO_BORDER_CORRIDOR$bbox
  stopifnot(
    nrow(border_xy) > 20L, min(border_xy[, 1]) < -117, max(border_xy[, 1]) > -98,
    all(border_xy[, 1] >= border_bbox[1] & border_xy[, 1] <= border_bbox[2]),
    all(border_xy[, 2] >= border_bbox[3] & border_xy[, 2] <= border_bbox[4])
  )
  endpoints <- list(pacific = unname(border_xy[which.min(border_xy[, 1]), 1:2]),
                    gulf = unname(border_xy[which.max(border_xy[, 1]), 1:2]))
  stopifnot(
    max(abs(endpoints$pacific - c(-117.13, 32.54))) < 0.25,
    max(abs(endpoints$gulf - c(-97.15, 25.96))) < 0.25
  )
  states <- boundaries$states
  named_states <- c("California", "Arizona", "New Mexico", "Texas")
  stopifnot(all(named_states %in% states$name))
  border_states <- states[states$name %in% named_states, ]
  crop <- sf::st_as_sfc(sf::st_bbox(c(xmin = -118, xmax = -96, ymin = 24, ymax = 35), crs = 4326))
  stopifnot(all(lengths(sf::st_intersects(border_states, crop)) > 0L))

  limits <- vapply(names(A3_METRICS), function(metric) {
    values <- predictions[[metric]]
    if (any(is.infinite(values)) || any(values < 0, na.rm = TRUE)) stop("Invalid metric: ", metric)
    if (metric == "p_occurrence") {
      if (any(values > 1, na.rm = TRUE)) stop("Invalid probability")
      return(1)
    }
    max(c(values[is.finite(values)], 0), na.rm = TRUE)
  }, numeric(1))
  limits[limits == 0] <- 1
  expected_positive <- predictions$expected_count[which(predictions$expected_count > 0)]
  reference <- if (length(expected_positive)) median(expected_positive) else NULL
  positive_probability <- predictions$p_occurrence[which(predictions$p_occurrence > 0)]
  probability_reference <- if (length(positive_probability)) median(positive_probability) else NULL

  snapshot_weeks <- unique(c(weeks[1L], weeks[ceiling(length(weeks) / 2)],
                            weeks[which(weeks >= "2026-W17")[1L]],
                            tail(weeks, 3L)[1L], tail(weeks, 1L)))
  snapshot_weeks <- snapshot_weeks[!is.na(snapshot_weeks)]
  # Use archive values for display, verifying their correspondence with the float32 GeoTIFFs.
  verified <- list()
  checks <- list()
  for (wk in weeks) {
    archive_rows <- predictions[week == wk]
    for (metric in names(A3_METRICS)) {
      rel <- metric_qa[week == wk & variable == metric, relative_path]
      raster <- terra::rast(file.path(input_root, rel))
      terra::compareGeom(template, raster, stopOnError = TRUE)
      all_values <- terra::values(raster, mat = FALSE)
      source_values <- archive_rows[[metric]]
      values <- all_values[cells]
      stopifnot(!any(!is.na(all_values[-cells])), identical(is.na(values), is.na(source_values)))
      differences <- abs(values - source_values)
      stopifnot(all(differences <= pmax(abs(source_values) * 6e-8, 1e-37), na.rm = TRUE))
      verified[[paste(wk, metric)]] <- source_values
      checks[[length(checks) + 1L]] <- data.table(
        week = wk, metric = metric, modeled_cells = length(cells), missing = sum(is.na(values)),
        max_absolute_difference = max(c(0, differences), na.rm = TRUE), geotiff = rel
      )
    }
  }

  index <- list()
  record <- function(rel, type, view, metric, ws, upper, transform, inputs, size) {
    index[[length(index) + 1L]] <<- data.table(
      file = rel, type = type, extent = view, metric = metric, weeks = paste(ws, collapse = ";"),
      scale_min = if (is.na(upper)) NA_real_ else 0, scale_max = upper, transformation = transform,
      width_in = size[1], height_in = size[2],
      source_files = paste(inputs, collapse = ";"), sha256 = a3_sha256(file.path(staging, rel))
    )
  }
  save_plot <- function(plot, stem, type, view, metric, ws, upper, transform, inputs, size) {
    for (format in c("png", "pdf")) {
      rel <- paste0(stem, ".", format)
      dest <- file.path(staging, rel)
      dir.create(dirname(dest), recursive = TRUE, showWarnings = FALSE)
      device <- if (format == "pdf") grDevices::cairo_pdf else "png"
      ggplot2::ggsave(dest, plot, device = device, width = size[1], height = size[2], dpi = 200, bg = "white")
      record(rel, type, view, metric, ws, upper, transform, inputs, size)
    }
  }

  for (view in names(A3_EXTENTS)) {
    spec <- A3_EXTENTS[[view]]
    spec$native_bbox <- as.vector(terra::ext(template))
    spec$native_crs <- sf::st_crs(terra::crs(template))
    rows <- extent_rows[[view]]
    # Include intersecting edge tiles for display. Membership is separately registered by centroid.
    display <- geometry
    map_crs <- spec$native_crs
    view_boundaries <- boundaries
    if (!is.null(spec$bbox)) {
      map_crs <- sf::st_crs(4326)
      view_boundaries$states <- focal_states
      display <- sf::st_transform(geometry, map_crs)
      frame_box <- sf::st_as_sfc(sf::st_bbox(setNames(spec$bbox, c("xmin", "xmax", "ymin", "ymax"))[c(1, 3, 2, 4)], crs = map_crs))
      drawn <- which(lengths(sf::st_intersects(sf::st_set_crs(display, NA), sf::st_set_crs(frame_box, NA))) > 0L)
    } else {
      drawn <- seq_along(geometry)
    }
    bounds <- if (is.null(spec$bbox)) spec$native_bbox else spec$bbox
    crop_bounds <- setNames(bounds[c(1, 3, 2, 4)], c("xmin", "ymin", "xmax", "ymax"))
    layers <- lapply(view_boundaries, function(layer) {
      projected <- sf::st_transform(layer, map_crs)
      outlines <- sf::st_boundary(sf::st_geometry(sf::st_make_valid(projected)))
      # Crop linework in the coordinate plane, without creating an artificial border at the frame.
      outlines <- sf::st_set_crs(outlines, NA)
      sf::st_sf(geometry = sf::st_set_crs(suppressWarnings(sf::st_crop(outlines, crop_bounds)), map_crs))
    })
    make_frame <- function(ws, values) {
      do.call(rbind, lapply(ws, function(wk) {
        if (is.null(spec$bbox)) {
          data.table(week = wk, value = values(wk), x = xy[, 1], y = xy[, 2])
        } else {
          sf::st_sf(week = wk, value = values(wk)[drawn], geometry = display[drawn])
        }
      }))
    }
    prefix <- tolower(view)
    for (metric in names(A3_METRICS)) {
      animation_frames <- tempfile("frames-", tmpdir = staging)
      dir.create(animation_frames)
      metric_label <- unname(A3_METRICS[metric])
      upper <- limits[[metric]]
      metric_values <- function(wk) verified[[paste(wk, metric)]]
      for (kind in c("weekly", "six_week", "progression")) {
        groups <- switch(kind, weekly = as.list(latest), six_week = list(latest), progression = list(snapshot_weeks))
        for (ws in groups) {
          panelled <- length(ws) > 1L
          subtitle <- paste(spec$label, if (panelled) "Fitted-period comparison" else ws, sep = " | ")
          contrast_reference <- switch(metric, expected_count = reference, p_occurrence = probability_reference)
          scales_to_draw <- if (kind == "six_week" && !is.null(contrast_reference)) {
            c("linear", "scaled_log1p")
          } else "linear"
          for (transformation in scales_to_draw) {
            enhanced <- transformation == "scaled_log1p"
            frame <- make_frame(ws, metric_values)
            plot <- a3_map(
              frame, spec, layers, a3_fill_scale(metric_label, upper, if (enhanced) contrast_reference else NULL),
              if (enhanced) paste(metric_label, "(enhanced contrast)") else metric_label, subtitle,
              if (panelled) spec$columns else NULL
            )
            size <- if (!panelled) spec$size else if (spec$columns == 2L) c(13, 12) else c(14, 9.5)
            stem <- file.path(prefix, kind, paste0(metric, if (!panelled) paste0("_", ws), if (enhanced) "_enhanced"))
            inputs <- c(archive_rel, metric_qa[week %in% ws & variable == metric, relative_path])
            save_plot(plot, stem, kind, view, metric, ws, upper, transformation, inputs, size)
            if (kind == "weekly") {
              frame_path <- file.path(animation_frames, sprintf("frame_%02d.png", match(ws, latest)))
              ggplot2::ggsave(frame_path, plot, width = size[1], height = size[2], dpi = 96,
                              bg = "white")
            }
          }
        }
      }
      gif_rel <- file.path(prefix, "animation", paste0(metric, ".gif"))
      gif_path <- file.path(staging, gif_rel)
      dir.create(dirname(gif_path), recursive = TRUE, showWarnings = FALSE)
      helper <- file.path(script_dir, "gif_from_png_frames.py")
      status <- system2("python3", c(shQuote(helper), "--frames", shQuote(animation_frames),
                        "--output", shQuote(gif_path), "--fps", "2", "--palette",
                        shQuote(paste(sub("^#", "", A3_PALETTE), collapse = ","))))
      if (status != 0L || !file.exists(gif_path)) stop("GIF encoding failed for ", view, " / ", metric)
      record(gif_rel, "animation", view, metric, latest, upper, "linear",
             c(archive_rel, metric_qa[week %in% latest & variable == metric, relative_path]), spec$size)
      if (view == "FULL_DOMAIN") {
        existing <- list.files(animation_frames, full.names = TRUE)
        unlink(existing)
        workers <- max(1L, as.integer(Sys.getenv("SLURM_CPUS_PER_TASK", "1")))
        render_frame <- function(wk) {
          frame <- make_frame(wk, metric_values)
          plot <- a3_map(frame, spec, layers, a3_fill_scale(metric_label, upper),
                         metric_label, paste(spec$label, wk, sep = " | "))
          ggplot2::ggsave(file.path(animation_frames, sprintf("frame_%04d.png", match(wk, weeks))),
                          plot, width = spec$size[1], height = spec$size[2], dpi = 75, bg = "white")
          TRUE
        }
        frame_results <- parallel::mclapply(weeks, render_frame, mc.cores = workers)
        if (!all(vapply(frame_results, isTRUE, logical(1)))) stop("Fitted-period frame rendering failed")
        period_rel <- file.path(prefix, "animation", paste0(metric, "_fitted_period.gif"))
        period_path <- file.path(staging, period_rel)
        status <- system2("python3", c(shQuote(helper), "--frames", shQuote(animation_frames),
                          "--output", shQuote(period_path), "--fps", "4", "--palette",
                          shQuote(paste(sub("^#", "", A3_PALETTE), collapse = ","))))
        if (status != 0L || !file.exists(period_path)) stop("Fitted-period GIF encoding failed for ", metric)
        record(period_rel, "animation_fitted_period", view, metric, weeks, upper, "linear",
               c(archive_rel, metric_qa[variable == metric, relative_path]), spec$size)
      }
      unlink(animation_frames, recursive = TRUE)
    }
    observation_values <- function(wk) predictions[week == wk, observed_count]
    obs_upper <- max(c(1, predictions[week %in% latest, observed_count]), na.rm = TRUE)
    for (ws in c(as.list(latest), list(latest))) {
      panelled <- length(ws) > 1L
      plot <- a3_map(
        make_frame(ws, observation_values), spec, layers, a3_fill_scale("Recorded count", obs_upper),
        "Recorded counts by modeled cell", paste(spec$label, if (panelled) "Latest six weeks" else ws, sep = " | "),
        if (panelled) spec$columns else NULL
      )
      size <- if (!panelled) spec$size else if (spec$columns == 2L) c(13, 12) else c(14, 9.5)
      stem <- file.path(prefix, "observation_context", if (panelled) "recorded_counts_six_week" else paste0("recorded_counts_", ws))
      save_plot(plot, stem, "observation_context", view, "observed_count", ws, obs_upper, "linear", archive_rel, size)
    }
    extent_rows[[view]] <- list(
      crs = if (is.null(spec$bbox)) sf::st_crs(geometry)$wkt else "EPSG:4326",
      bounds = if (is.null(spec$bbox)) spec$native_bbox else spec$bbox,
      modeled_cell_count = length(rows), display_cell_count = length(drawn),
      model_node_ids = sort(nodes$model_node_id[rows]), weekly_size_inches = spec$size,
      comparison_columns = spec$columns
    )
  }

  interpretation_root <- file.path(staging, "interpretation")
  interpretation <- a3_render_interpretation(input_root, interpretation_root,
                                             unname(sources[model_rel]), as.character(Sys.Date()))
  for (file in list.files(interpretation_root, pattern = "[.](pdf|png)$", recursive = TRUE)) {
    stem <- sub("[.](pdf|png)$", "", basename(file))
    inputs <- interpretation[figure == stem, source_table]
    if (startsWith(stem, "effect_response_")) inputs <- c(inputs, effect_selection)
    stopifnot(length(inputs) > 0L, all(inputs %in% interp_files))
    record(file.path("interpretation", file), "interpretation", NA_character_, NA_character_,
           character(), NA_real_, NA_character_, inputs, c(NA_real_, NA_real_))
  }

  figures <- rbindlist(index)
  enhanced_views <- sum(!vapply(list(reference, probability_reference), is.null, logical(1)))
  expected <- a3_figure_inventory(length(latest), enhanced_views, nrow(interpretation))
  actual <- table(figures$type)
  if (anyDuplicated(figures$file) || !setequal(names(actual), names(expected)) ||
      any(as.integer(actual[names(expected)]) != expected)) {
    stop("Figure inventory mismatch. Actual: ", paste(names(actual), actual, collapse = ", "),
         ". Expected: ", paste(names(expected), expected, collapse = ", "))
  }
  fwrite(figures, file.path(staging, "figure_manifest.csv"))
  fwrite(rbindlist(checks), file.path(staging, "grid_value_qa.csv"))
  if (!identical(identity(names(c(sources, master_identity))), c(sources, master_identity)) ||
      !identical(unname(vapply(boundary_names, a3_sha256, character(1))), unname(boundary_hashes))) {
    stop("Source identity changed during rendering")
  }
  jsonlite::write_json(list(
    status = "complete", specification = A3_CARTOGRAPHY_VERSION,
    renderer_revision = system2("git", c("-C", shQuote(script_dir), "rev-parse", "HEAD"), stdout = TRUE)[1L],
    generated_utc = format(Sys.time(), tz = "UTC", usetz = TRUE),
    fitted_through = tail(weeks, 1L), plotted_weeks = latest, progression_weeks = snapshot_weeks,
    model_sha256 = unname(sources[model_rel]), inputs_sha256 = as.list(c(sources, master_identity)),
    numerical_inputs_unchanged = TRUE, master_manifest_verified = !is.null(master),
    extents = extent_rows, border_endpoints = endpoints, border_bbox = as.list(sf::st_bbox(border_lines)),
    border_states = named_states, boundary_sha256 = as.list(boundary_hashes),
    grid_membership = "Inclusive EPSG:4326 centroid bounds; all modeled cells in full domain",
    display_clipping = "Original projected cell polygons reprojected for display and clipped at the frame; no value resampling",
    palette = A3_PALETTE, nodata = A3_NODATA, background = A3_BACKGROUND,
    metric_upper_limits = as.list(limits), primary_transformation = "linear",
    expected_count_log1p_reference = reference, occurrence_log1p_reference = probability_reference,
    prediction_observation_layers = FALSE, observation_context = "Restricted Atlas product: counts on modeled cells",
    metrics = as.list(A3_METRICS), figure_files = nrow(figures), animation_fps = list(latest_six = 2L, fitted_period = 4L),
    figure_manifest_sha256 = a3_sha256(file.path(staging, "figure_manifest.csv")),
    grid_value_qa_sha256 = a3_sha256(file.path(staging, "grid_value_qa.csv"))
  ), file.path(staging, "figure_manifest.json"), auto_unbox = TRUE, pretty = TRUE, digits = NA)
  if (file.exists(output_root) || !file.rename(staging, output_root)) stop("Could not publish ", output_root)
  message("Cartography complete: ", output_root)
}

args <- commandArgs(trailingOnly = TRUE)
option <- function(name, default = NULL) {
  index <- match(name, args)
  if (is.na(index) && !is.null(default)) return(default)
  if (is.na(index) || index == length(args) || startsWith(args[index + 1L], "--")) {
    stop("Missing value for ", name)
  }
  args[index + 1L]
}
render_cartography(
  option("--input-root"), option("--output-root"), option("--boundary-root", A3_BOUNDARY_ROOT),
  require_master = !("--before-finalize" %in% args), verify_existing = "--verify-existing" %in% args
)
