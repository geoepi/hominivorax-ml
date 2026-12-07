suppressPackageStartupMessages({
  library(ggplot2)
  library(sf)
  library(terra)
  library(ggspatial)
})
args <- commandArgs(trailingOnly = TRUE)
study <- args[[1]]
stage <- args[[2]]
source("analysis/structured_a3_fullfit/scripts/cartographic_style.R")
out <- file.path(study, "figures")
stopifnot(dir.create(out))
input <- file.path(study, "map-inputs")
nodes <- read.csv(file.path(input, "nodes.csv"))
pred <- read.csv(file.path(input, "predictions.csv"))
grid <- rast(readLines(file.path(input, "canonical-mask.txt"), n = 1))
st_geometry <- a3_cell_geometry(grid, nodes$raster_cell)
nodes <- st_as_sf(nodes, geometry = st_geometry)
borders <- a3_read_boundaries(A3_BOUNDARY_ROOT)
borders$states <- st_as_sf(read.csv("analysis/p7c_figure_refinement/results/boundaries/study_states_wgs84.csv"),
                          crs = 4326, wkt = "geometry_wkt")
qualifier <- "Development-informed sensitivity | frozen W46 fit and W47 environment"
strategy <- c("H0", "H1", "H2", "H3-B")
limits <- c(p_occurrence = 1, expected_count = max(pred$expected_count))
output <- function(plot, name, width = 13, height = 8) {
  ggsave(file.path(out, paste0(name,".png")), plot, width = width, height = height,
         units = "in", dpi = 160, bg = "white")
}
for (region in c("MEXICO_TEXAS_BORDER_CORRIDOR","US_MEXICO_BORDER_CORRIDOR")) {
  extent <- A3_EXTENTS[[region]]
  selected <- nodes[a3_extent_cells(nodes, extent$bbox), ]
  if (region == "MEXICO_TEXAS_BORDER_CORRIDOR") stopifnot(nrow(selected) == 1689)
  prefix <- if (region == "MEXICO_TEXAS_BORDER_CORRIDOR") "mexico-texas" else "us-mexico"
  for (h in c("2026-W51","2026-W52")) {
    matrix <- merge(selected, subset(pred, target_week == h & cutoff == "2026-W46"), by = "model_node_id")
    matrix$week <- factor(matrix$strategy, levels = strategy)
    for (metric in names(limits)) {
      matrix$value <- matrix[[metric]]
      fig <- a3_map(matrix, extent, borders, a3_fill_scale(A3_METRICS[[metric]], limits[[metric]]),
                    paste(extent$label, h), paste(qualifier, "Cutoff W46", sep = " | "), columns = 2)
      output(fig, paste(prefix, h, metric, sep = "-"))
    }
  }
  base <- subset(pred, strategy == "H0" & cutoff == "2026-W46")
  comparison <- subset(pred, (cutoff == "2026-W46" & strategy %in% c("H2","H3-B")) |
                             (cutoff == "2026-W49" & strategy == "H0"))
  base <- base[,c("model_node_id","target_week","expected_count")]
  names(base)[3] <- "baseline"
  change <- merge(comparison, base, by = c("model_node_id","target_week"))
  change$value <- change$expected_count-change$baseline
  change$week <- paste(change$target_week, change$strategy, substr(change$cutoff, 6, 8))
  bound <- max(abs(change$value))
  change <- merge(selected, change, by = "model_node_id")
  output(a3_map(change, extent, borders,
                scale_fill_gradient2(low = "#A64C1C", mid = "#FAFAFA", high = "#2166AC",
                                     limits = c(-bound,bound), name = "Expected detections difference"),
                paste(extent$label, "change relative to H0–W46"), qualifier, columns = 3),
         paste0(prefix,"-expected-count-differences"))
}
totals <- read.csv(file.path(study,"regional-totals.csv"))
totals$region <- factor(totals$region, levels = c("MEXICO_TEXAS_BORDER_CORRIDOR","US_MEXICO_BORDER_CORRIDOR"),
                        labels = c("Mexico–Texas corridor","U.S.–Mexico corridor"))
output(ggplot(totals, aes(cutoff, expected_detections, group = strategy, colour = strategy)) +
         geom_line(linewidth = .65) + geom_point(size = 2) +
         facet_grid(region ~ target_week, scales = "free_y") +
         a3_map_theme() + theme(axis.title = element_text(size = 10)) +
         labs(x = "Observation cutoff", y = "Expected recorded detections", colour = "Strategy",
          title = "Regional expected detections under alternative detection histories",
          subtitle = qualifier, caption = "W49 is a partial source week."),"regional-totals")
contrib <- subset(read.csv(file.path(stage,"w50-comparison.csv")), region == "border corridor")
long <- rbind(data.frame(contrib[c("strategy","cutoff","target_week")], component = "Occurrence log odds",
                        value = contrib[["mean_occurrence.history"]]),
              data.frame(contrib[c("strategy","cutoff","target_week")], component = "Count log link",
                        value = contrib[["mean_count.history"]]))
output(ggplot(long,aes(cutoff,value,group = strategy,colour = strategy)) +
         geom_line(linewidth = .65) + geom_point(size = 2) + facet_grid(component ~ target_week,scales = "free_y") +
         a3_map_theme() + labs(title = "Mean detection-history contribution in the Mexico–Texas corridor",
          subtitle = qualifier, caption = "The original fitted coefficients are held fixed."),"history-contributions")
files <- sort(list.files(out, pattern = "[.]png$", full.names = TRUE))
stopifnot(length(files) == 12L, all(file.size(files)>0))
write.csv(data.frame(artifact=basename(files),sha256=vapply(files,a3_sha256,character(1))),
          file.path(study,"figure-manifest.csv"),row.names=FALSE)
