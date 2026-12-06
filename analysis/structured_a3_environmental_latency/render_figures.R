# Render only aggregate simulated-latency metrics using the Atlas R stack.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 1L)
directory <- args[[1]]
library(ggplot2)

read_table <- function(name) read.csv(file.path(directory, name), stringsAsFactors = FALSE)
performance <- read_table("performance.csv")
paired <- read_table("paired.csv")
environment <- read_table("environment_error.csv")
assessed <- subset(performance, cohort == "assessment" & proxy != "REALIZED_ENV")
whole <- subset(assessed, stratum_type == "all")
frontier <- subset(assessed, stratum_type == "frontier" & tolower(stratum) == "false")

colors <- c("E0-DYNAMIC" = "#246f8f", "E1-DYNAMIC" = "#368b46",
            "E1W-A" = "#975631", "E1W-B" = "#7b5aa6", "E1W-C" = "#bf3775")
style <- theme_minimal(base_size = 11) +
  theme(legend.position = "bottom", panel.grid.minor = element_blank())
caption <- "Simulated environmental latency using revised-vintage grids"
save_plot <- function(plot, name, width = 10, height = 4.2) {
  ggsave(file.path(directory, paste0(name, ".svg")), plot, device = grDevices::svg,
         width = width, height = height, units = "in", bg = "white")
}
line_plot <- function(data, x, y, x_label, y_label, breaks) {
  ggplot(data, aes(x = .data[[x]], y = .data[[y]], color = proxy)) +
    geom_line(linewidth = 0.6) + geom_point(size = 1.3) +
    scale_color_manual(values = colors) +
    scale_x_continuous(breaks = breaks) +
    labs(x = x_label, y = y_label, color = NULL, caption = caption) + style
}
age_label <- "Environmental age at issue (weeks)"
horizon_label <- "Forecast horizon (weeks)"
loss_label <- "Mean exact joint hurdle NLL"
horizon_facet <- facet_wrap(vars(horizon), labeller = label_both)
age_facet <- facet_wrap(vars(age), labeller = label_both)

save_plot(line_plot(whole, "age", "joint_nll", age_label, loss_label, 1:4) +
            horizon_facet, "loss_by_environmental_age")
save_plot(line_plot(whole, "horizon", "joint_nll", horizon_label, loss_label, 1:3) +
            age_facet, "loss_by_forecast_horizon")
heat <- subset(paired, cohort == "assessment" & reference == "E0-DYNAMIC")
limit <- max(abs(heat$joint_nll_estimate), 0.001)
save_plot(ggplot(heat, aes(factor(horizon), proxy, fill = joint_nll_estimate)) +
            geom_tile(color = "white") + age_facet +
            scale_fill_gradient2(low = "#2166ac", mid = "#fafafa", high = "#b2182b",
                                 limits = c(-limit, limit)) +
            labs(x = horizon_label, y = NULL, fill = "Paired NLL change",
                 title = "Difference from legacy E0", caption = caption) + style,
          "proxy_age_horizon_heatmap")

at_h3 <- subset(whole, horizon == 3)
calibration <- data.frame(at_h3[c("age", "proxy")], diagnostic = "Calibration intercept",
                          value = at_h3$calibration_intercept)
support <- data.frame(at_h3[c("age", "proxy")], diagnostic = "Extrapolative share",
                      value = at_h3$extrapolative_share)
save_plot(line_plot(rbind(calibration, support), "age", "value", age_label, NULL, 1:4) +
            facet_wrap(vars(diagnostic), scales = "free_y") +
            ggtitle("Calibration and support at forecast horizon 3"), "calibration_and_support")

save_plot(line_plot(frontier, "age", "joint_nll", age_label, loss_label, 1:4) +
            horizon_facet + ggtitle("Previously unoccupied nodes"), "frontier_loss")

env <- aggregate(rmse ~ predictor + proxy + extrapolation,
                 subset(environment, proxy != "REALIZED_ENV"), mean)
save_plot(line_plot(env, "extrapolation", "rmse", "Environmental extrapolation (weeks)",
                    "Mean RMSE (original predictor units)", 2:7) +
            facet_wrap(vars(predictor), scales = "free_y", ncol = 4),
          "extrapolation_environment_error", width = 12, height = 8)
