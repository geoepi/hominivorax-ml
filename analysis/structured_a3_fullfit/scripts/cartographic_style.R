A3_CARTOGRAPHY_VERSION <- "2.0.0"
A3_PALETTE <- c("#F4F4F4", "#E0EDF7", "#A6CEE3", "#5596C5", "#2166AC", "#08306B")
A3_NODATA <- "#BDBDBD"
A3_BACKGROUND <- "#FFFFFF"
A3_BOUNDARY_ROOT <- "/project/disease_ecology/NWS/Chad/NWS_ABM/data/ancillary/border_shapefiles"
A3_BOUNDARY_FILES <- c(
  land = "ne_10m_land.shp", states = "ne_50m_admin_1_states_provinces_lakes.shp",
  countries = "ne_50m_admin_0_countries.shp"
)
A3_METRICS <- c(
  p_occurrence = "Recorded detection probability",
  conditional_count_mean = "Mean recorded count given a positive count",
  expected_count = "Expected recorded count"
)
A3_EXTENTS <- list(
  FULL_DOMAIN = list(label = "Full model domain", bbox = NULL, size = c(8, 7), columns = 3L),
  MEXICO_TEXAS_BORDER_CORRIDOR = list(
    label = "Mexico–Texas border corridor", bbox = c(-107.5, -96, 24, 33),
    size = c(8.5, 6.5), columns = 3L, expected_cells = 1689L
  ),
  US_MEXICO_BORDER_CORRIDOR = list(
    label = "U.S.–Mexico border corridor", bbox = c(-118, -96, 24, 35),
    size = c(10, 6), columns = 2L
  )
)

a3_extent_cells <- function(nodes, bbox) {
  if (is.null(bbox)) return(seq_len(nrow(nodes)))
  which(nodes$lon >= bbox[1] & nodes$lon <= bbox[2] &
        nodes$lat >= bbox[3] & nodes$lat <= bbox[4])
}

a3_fill_scale <- function(label, upper, reference = NULL) {
  stopifnot(is.finite(upper), upper > 0)
  transform <- "identity"
  breaks <- ggplot2::waiver()
  labels <- scales::label_number()
  if (!is.null(reference)) {
    stopifnot(is.finite(reference), reference > 0)
    transform <- scales::trans_new(
      "scaled_log1p", function(x) log1p(x / reference),
      function(x) reference * expm1(x), domain = c(0, Inf)
    )
    breaks <- transform$inverse(seq(0, transform$transform(upper), length.out = 5L))
    breaks[5L] <- upper
    labels <- function(values) vapply(values, function(value) {
      format(signif(value, 2L), trim = TRUE, scientific = value > 0 && value < 0.001)
    }, character(1))
  }
  ggplot2::scale_fill_gradientn(
    name = label, colours = A3_PALETTE, limits = c(0, upper),
    trans = transform, na.value = A3_NODATA,
    breaks = breaks, labels = labels,
    guide = ggplot2::guide_colorbar(barwidth = grid::unit(if (is.null(reference)) 44 else 60, "mm"))
  )
}

a3_map_theme <- function() {
  ggplot2::theme_minimal(base_size = 10, base_family = "sans") +
    ggplot2::theme(
      plot.background = ggplot2::element_rect(fill = A3_BACKGROUND, colour = NA),
      panel.background = ggplot2::element_rect(fill = A3_BACKGROUND, colour = NA),
      panel.grid = ggplot2::element_blank(), axis.title = ggplot2::element_blank(),
      axis.text = ggplot2::element_text(size = 7, colour = "grey35"),
      strip.text = ggplot2::element_text(face = "bold", size = 9),
      plot.title = ggplot2::element_text(face = "bold", size = 14),
      plot.subtitle = ggplot2::element_text(size = 10),
      plot.caption = ggplot2::element_text(size = 8, hjust = 0),
      legend.position = "bottom", legend.title = ggplot2::element_text(size = 8),
      legend.text = ggplot2::element_text(size = 8),
      plot.margin = ggplot2::margin(8, 14, 8, 8)
    )
}

a3_read_boundaries <- function(root) {
  lapply(file.path(root, A3_BOUNDARY_FILES) |> setNames(names(A3_BOUNDARY_FILES)), function(path) {
    layer <- sf::st_read(path, quiet = TRUE)
    layer[!sf::st_is_empty(layer), ]
  })
}

a3_boundary_layers <- function(boundaries) {
  weights <- c(land = 0.15, states = 0.18, countries = 0.28)
  inks <- c(land = "grey72", states = "grey55", countries = "grey32")
  lapply(names(boundaries), function(name) {
    ggplot2::geom_sf(data = boundaries[[name]], fill = NA, colour = inks[[name]],
                    linewidth = weights[[name]], inherit.aes = FALSE)
  })
}

a3_cell_geometry <- function(raster, cells) {
  centers <- terra::xyFromCell(raster, cells)
  half <- terra::res(raster) / 2
  corners <- rbind(c(-1, -1), c(1, -1), c(1, 1), c(-1, 1), c(-1, -1))
  offsets <- sweep(corners, 2L, half, "*")
  polygons <- lapply(seq_along(cells), function(i) {
    sf::st_polygon(list(sweep(offsets, 2L, centers[i, ], "+")))
  })
  sf::st_sfc(polygons, crs = sf::st_crs(terra::crs(raster)))
}

a3_map <- function(frame, extent, boundaries, scale, title, subtitle, columns = NULL) {
  focal <- !is.null(extent$bbox)
  bbox <- if (focal) extent$bbox else extent$native_bbox
  crs <- if (focal) sf::st_crs(4326) else extent$native_crs
  cell_layer <- if (focal) {
    ggplot2::geom_sf(ggplot2::aes(fill = value), colour = NA)
  } else {
    ggplot2::geom_raster(ggplot2::aes(x = x, y = y, fill = value), interpolate = FALSE)
  }
  plot <- ggplot2::ggplot(frame) + cell_layer +
    a3_boundary_layers(boundaries) + scale +
    ggplot2::coord_sf(
      crs = crs, default_crs = crs, xlim = bbox[1:2], ylim = bbox[3:4],
      expand = FALSE, datum = sf::st_crs(4326)
    ) +
    ggplot2::labs(title = title, subtitle = subtitle,
                  caption = "Gray: missing modeled value. White: outside modeled cells.") +
    a3_map_theme()
  if (!is.null(columns)) {
    plot <- plot + ggplot2::facet_wrap(~week, ncol = columns) +
      ggplot2::theme(axis.text.x = ggplot2::element_blank(), panel.spacing = grid::unit(8, "pt"))
  }
  if (focal) {
    plot <- plot + ggspatial::annotation_scale(location = "bl", width_hint = 0.18) +
      ggspatial::annotation_north_arrow(
        location = "tr", which_north = "true",
        height = grid::unit(0.55, "cm"), width = grid::unit(0.55, "cm")
      )
  }
  plot
}

a3_sha256 <- function(path) {
  result <- system2("sha256sum", shQuote(path), stdout = TRUE)
  hash <- sub("[[:space:]].*$", "", result[1L])
  if (!length(result) || is.na(hash) || !grepl("^[a-f0-9]{64}$", hash)) {
    stop("Could not hash ", path)
  }
  hash
}

a3_figure_inventory <- function(latest_weeks, enhanced_views, interpretation_count) {
  extents <- length(A3_EXTENTS)
  metrics <- length(A3_METRICS)
  c(
    weekly = 2L * extents * metrics * latest_weeks,
    six_week = 2L * extents * (metrics + enhanced_views),
    progression = 2L * extents * metrics,
    observation_context = 2L * extents * (latest_weeks + 1L),
    interpretation = 2L * interpretation_count,
    animation = extents * metrics,
    animation_fitted_period = metrics
  )
}
