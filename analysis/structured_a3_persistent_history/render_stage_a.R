suppressPackageStartupMessages({
  library(ggplot2)
  library(ggspatial)
  library(sf)
})

args <- commandArgs(trailingOnly = TRUE)
stage <- args[[1]]
boundary <- st_as_sf(read.csv(args[[2]]), wkt = "geometry_wkt", crs = 4326)
extent <- c(xmin = -107.5, xmax = -96, ymin = 24, ymax = 33)
boundary <- suppressWarnings(st_crop(st_make_valid(boundary), extent))
out <- args[[3]]
stopifnot(!dir.exists(out))
dir.create(out)
read_table <- function(name) read.csv(file.path(stage, name), check.names = FALSE)

nodes <- read_table("restricted/focal-nodes.csv")
scenarios <- outer(c("H0", "H1"), paste0("W", 46:49), paste, sep = "-")
frames <- lapply(as.vector(scenarios), function(s) read_table(paste0("restricted/", s, "-maps.csv")))
full <- merge(do.call(rbind, frames), nodes, by = "model_node_id", sort = FALSE)
full$scenario <- factor(full$scenario, levels = as.vector(scenarios))
full$target <- sub("2026-", "", full$target_week)
stopifnot(nrow(nodes) == 1689, nrow(full) == 8 * 2 * 1689)

positive_steps <- function(keys, values) {
  steps <- unlist(lapply(split(values, keys), function(x) abs(diff(x))), use.names = FALSE)
  steps[is.finite(steps) & steps > 0]
}
across <- nodes[order(nodes$row, nodes$column), ]
down <- nodes[order(nodes$column, nodes$row), ]
width <- median(positive_steps(across$row, across$lon)) * 1.05
height <- median(positive_steps(down$column, down$lat)) * 1.05
stopifnot(is.finite(width), is.finite(height), width > 0, height > 0)

caption <- paste("W50 development-informed history sensitivity | E0-DYNAMIC environmental reference W47.",
                 "The registered W50 forecast used H0 and W46. W49 covers the December 3 source vintage.",
                 "Sensitivity estimates carry no production authorization.", sep = "\n")
ink <- "#182C42"
theme_map <- theme_minimal(base_size = 11) +
  theme(panel.background = element_rect(fill = "#EEF3F9", colour = NA),
        panel.border = element_rect(fill = NA, colour = "#8D9AA9", linewidth = .35),
        panel.grid.major = element_line(colour = "#CCD8E5", linewidth = .24),
        panel.grid.minor = element_blank(),
        strip.text = element_text(face = "bold", colour = ink),
        plot.title = element_text(face = "bold", size = 16, colour = ink),
        plot.caption = element_text(hjust = 0, colour = "#52647A"),
        legend.position = "bottom")
map_plot <- function(data, metric, columns = 2) {
  ggplot() + geom_sf(data = boundary, fill = "#FAFCFE", colour = NA) +
    geom_tile(data = data, aes(lon, lat, fill = .data[[metric]]), width = width, height = height) +
    geom_sf(data = boundary, fill = NA, colour = "#374457", linewidth = .22) +
    annotation_scale(location = "bl", width_hint = .20, text_cex = .58) +
    annotation_north_arrow(location = "tl", which_north = "true", height = grid::unit(.65, "cm"),
                           width = grid::unit(.52, "cm"), style = north_arrow_orienteering(text_size = 6)) +
    scale_x_continuous(breaks = seq(-106, -96, 2)) +
    scale_y_continuous(breaks = seq(24, 33, 2)) +
    coord_sf(xlim = extent[1:2], ylim = extent[3:4], expand = FALSE, crs = st_crs(4326),
             default_crs = st_crs(4326)) +
    facet_wrap(~panel, ncol = columns) + labs(x = "Longitude", y = "Latitude", caption = caption) + theme_map
}
save <- function(p, name, width = 11, height = 8.5) {
  ggsave(file.path(out, paste0(name, ".png")), p, width = width, height = height,
         units = "in", dpi = 180, device = ragg::agg_png, bg = "white")
}
levels4 <- c("H0-W46", "H1-W46", "H0-W49", "H1-W49")
main <- subset(full, target == "W51" & scenario %in% levels4)
main$panel <- factor(main$scenario, levels = levels4)
probability <- function(limit) {
  scale_fill_viridis_c(option = "B", limits = c(0, limit), trans = "sqrt",
                       labels = scales::label_percent(accuracy = .1), name = "Occurrence probability")
}
count <- function(limit) {
  scale_fill_gradientn(colours = c("#FFF7EB", "#F7CAA0", "#E48C57", "#AB472D", "#5B201F"),
                       limits = c(0, limit), trans = "sqrt", name = "Expected records per cell")
}
save(map_plot(main, "p_occurrence") + probability(max(main$p_occurrence)) +
       labs(title = "W51 occurrence probability"), "01-w51-probability")
save(map_plot(main, "expected_count") + count(max(main$expected_count)) +
       labs(title = "W51 expected recorded detections"), "02-w51-expected-count")

paired <- function(comparison, reference, label) {
  a <- full[full$scenario == comparison, ]
  b <- full[full$scenario == reference, c("model_node_id", "target", "p_occurrence")]
  m <- merge(a, b, by = c("model_node_id", "target"), suffixes = c("", "_reference"))
  stopifnot(nrow(m) == 2 * nrow(nodes))
  m$delta <- 100 * (m$p_occurrence - m$p_occurrence_reference)
  m$panel <- paste(label, m$target)
  m
}
difference <- function(data, title, name) {
  max_delta <- max(abs(data$delta), .001)
  save(map_plot(data, "delta") +
         scale_fill_gradient2(low = "#A64C1C", mid = "#F7F7F7", high = "#215686",
                              limits = c(-max_delta, max_delta), name = "Probability change (percentage points)") +
         labs(title = title), name)
}
difference(rbind(paired("H1-W46", "H0-W46", "W46 cutoff"),
                 paired("H1-W49", "H0-W49", "W49 cutoff")),
           "History proxy effect | H1 minus H0", "03-history-proxy-effect")
difference(rbind(paired("H0-W49", "H0-W46", "H0"),
                 paired("H1-W49", "H1-W46", "H1")),
           "Observation cutoff effect | W49 minus W46", "04-observation-cutoff-effect")

save(map_plot(main, "support_class") +
       scale_fill_manual(values = c(SUPPORTED = "#2C7D73", CAUTION = "#DCAC44", EXTRAPOLATIVE = "#A63A40"),
                         limits = c("SUPPORTED", "CAUTION", "EXTRAPOLATIVE"), name = "Frozen support class") +
       labs(title = "W51 P4 support"), "05a-support-class")
save(map_plot(main, "novelty_knn_distance") + scale_fill_viridis_c(name = "Standardized nearest-neighbor distance") +
       labs(title = "W51 multivariate novelty"), "05b-novelty")
save(map_plot(main, "history_violations") +
       scale_fill_gradient(low = "#FCEBCF", high = "#862C44", limits = c(0, 6), breaks = 0:6,
                           name = "History features outside fitted range") +
       labs(title = "W51 history predictor-range violations"), "05c-history-range-violations")

magnitude <- subset(read_table("magnitudes.csv"), region == "border corridor")
effect <- subset(read_table("link-contributions.csv"),
                 region == "border corridor" & term %in% c("occurrence:history", "count:history"))
to_panel <- function(data, value, name) {
  data.frame(scenario = data$scenario, horizon = data$horizon, panel = name, value = data[[value]])
}
totals <- rbind(to_panel(magnitude, "p_occurrence_sum", "Expected positive cells"),
                to_panel(magnitude, "expected_count_sum", "Expected recorded detections"),
                to_panel(subset(effect, term == "occurrence:history"), "mean", "Mean history contribution to log odds"),
                to_panel(subset(effect, term == "count:history"), "mean", "Mean history contribution to count log link"))
totals$week <- factor(totals$horizon, levels = 1:2, labels = c("W51", "W52"))
totals$cutoff <- factor(sub(".*-", "", totals$scenario), levels = paste0("W", 46:49))
totals$proxy <- sub("-.*", "", totals$scenario)
save(ggplot(totals, aes(cutoff, value, colour = proxy, linetype = week, group = interaction(proxy, week))) +
       geom_line(linewidth = .65) + geom_point(size = 1.8) +
       scale_colour_manual(values = c(H0 = "#27567B", H1 = "#A94835")) +
       facet_wrap(~panel, scales = "free_y", ncol = 2) + theme_map +
       theme(panel.background = element_blank()) +
       labs(x = "Observation-history cutoff", y = NULL, colour = "History strategy", linetype = "Target",
            title = "Predicted totals and history contributions in the border corridor", caption = caption),
     "06-focal-totals-and-history-contributions", height = 7)

for (week in c("W51", "W52")) {
  selected <- full[full$target == week, ]
  selected$panel <- selected$scenario
  save(map_plot(selected, "p_occurrence", 4) + probability(max(full$p_occurrence)) +
         labs(title = paste(week, "occurrence probability across cutoffs")), paste0("s1-", week, "-probability"),
       width = 15, height = 7)
  save(map_plot(selected, "expected_count", 4) + count(max(full$expected_count)) +
         labs(title = paste(week, "expected recorded detections across cutoffs")), paste0("s2-", week, "-counts"),
       width = 15, height = 7)
}
