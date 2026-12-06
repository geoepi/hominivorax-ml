#!/usr/bin/env Rscript

source("analysis/structured_a3_fullfit/scripts/cartographic_style.R")
rgb <- t(grDevices::col2rgb(A3_PALETTE)) / 255
linear <- ifelse(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055)^2.4)
luminance <- as.vector(linear %*% c(0.2126, 0.7152, 0.0722))
stopifnot(
  all(diff(luminance) < 0), luminance[1] > 0.88, tail(luminance, 1) < 0.08,
  length(unique(c(A3_PALETTE[1], A3_NODATA, A3_BACKGROUND))) == 3L,
  identical(A3_EXTENTS$MEXICO_TEXAS_BORDER_CORRIDOR$bbox, c(-107.5, -96, 24, 33)),
  identical(A3_EXTENTS$MEXICO_TEXAS_BORDER_CORRIDOR$expected_cells, 1689L),
  identical(A3_EXTENTS$US_MEXICO_BORDER_CORRIDOR$bbox, c(-118, -96, 24, 35)),
  identical(A3_EXTENTS$US_MEXICO_BORDER_CORRIDOR$columns, 2L)
)
nodes <- data.frame(lon = c(-117.5, -107.5, -96, -95.9), lat = c(32.5, 24, 33, 30))
stopifnot(
  identical(a3_extent_cells(nodes, A3_EXTENTS$US_MEXICO_BORDER_CORRIDOR$bbox), 1:3),
  identical(a3_extent_cells(nodes, A3_EXTENTS$MEXICO_TEXAS_BORDER_CORRIDOR$bbox), 2:3)
)
raster <- terra::rast(nrow = 2, ncol = 2, xmin = -107, xmax = -105, ymin = 30, ymax = 32, crs = "EPSG:3857")
geometry <- a3_cell_geometry(raster, c(1L, 4L))
stopifnot(isTRUE(all.equal(unname(sf::st_coordinates(sf::st_centroid(geometry))), unname(terra::xyFromCell(raster, c(1L, 4L))))))
frame <- sf::st_sf(week = rep(c("2026-W45", "2026-W46"), each = 2),
                   value = c(0, NA_real_, 0.8, 0.1), geometry = rep(geometry, 2))
centers <- terra::xyFromCell(raster, c(1L, 4L))
frame_xy <- cbind(sf::st_drop_geometry(frame), as.data.frame(rbind(centers, centers)))
extent <- list(bbox = NULL, native_bbox = as.vector(terra::ext(raster)), native_crs = sf::st_crs(frame))
plot <- a3_map(frame_xy, extent, list(), a3_fill_scale("Probability", 1), "Occurrence", "Six weeks", 2)
built <- ggplot2::ggplot_build(plot)
stopifnot(
  length(plot$layers) == 1L, inherits(plot$layers[[1L]]$geom, "GeomRaster"),
  identical(as.numeric(built$plot$scales$get_scales("fill")$get_limits()), c(0, 1)),
  identical(as.character(built$data[[1L]]$fill[1:2]), c(A3_PALETTE[1], A3_NODATA)),
  identical(built$layout$panel_params[[1]]$x_range, built$layout$panel_params[[2]]$x_range),
  identical(built$layout$panel_params[[1]]$y_range, built$layout$panel_params[[2]]$y_range)
)
enhanced <- a3_fill_scale("Count", 4, 0.01)
transformation <- enhanced$trans
values <- c(0, 0.01, 0.1, 1, 4)
gaps <- diff(transformation$transform(enhanced$breaks))
stopifnot(
  isTRUE(all.equal(values, transformation$inverse(transformation$transform(values)))),
  length(gaps) == 4L, all(gaps > 0), diff(range(gaps)) < 1e-10
)
stopifnot(identical(
  unname(a3_figure_inventory(6L, 2L, 8L)),
  c(108L, 30L, 18L, 42L, 16L, 9L, 3L)
))
message("Cartographic style, extent, scale, geometry, layers and inventory checks passed")
