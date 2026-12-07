suppressPackageStartupMessages(library(ggplot2))
args <- commandArgs(trailingOnly = TRUE)
root <- args[[1]]
metrics <- subset(read.csv(file.path(root, "metrics.csv")), cohort == "assessment")
pairs <- subset(read.csv(file.path(root, "paired.csv")), cohort == "assessment" & reference == "matched_H0")
out <- file.path(root, "figures")
stopifnot(!dir.exists(out))
dir.create(out)
metrics$proxy <- factor(metrics$proxy, levels = c("matched_H0", "H1", "through_origin_H0"),
                         labels = c("H0 at shared cutoff", "H1 at shared cutoff", "H0 through origin"))
for (name in c("environment_age", "horizon")) {
  metrics[[name]] <- factor(metrics[[name]])
  pairs[[name]] <- factor(pairs[[name]])
}
metrics$environment <- paste("Environmental age", metrics$environment_age)
metrics$lead <- paste("Forecast horizon", metrics$horizon)
pairs$environment <- paste("Environmental age", pairs$environment_age)
pairs$lead <- paste("Forecast horizon", pairs$horizon)

caption <- paste("Simulated observation-history latency | W28–W36 assessment origins.",
                 "Frozen archive fits can include information after the imposed cutoff.")
styling <- theme_minimal(base_size = 11) +
  theme(panel.grid.minor = element_blank(), plot.title = element_text(face = "bold"),
        legend.position = "bottom", plot.caption = element_text(hjust = 0, colour = "#52647A"))
save <- function(plot, name) {
  ggsave(file.path(out, paste0(name, ".png")), plot, width = 10.5, height = 7.3, dpi = 180,
         device = ragg::agg_png, bg = "white")
}

series <- function(data, metric, title, label) {
  ggplot(data, aes(history_age, .data[[metric]], colour = proxy, group = proxy)) +
    geom_line(linewidth = .55) + geom_point(size = 1.7) + facet_grid(environment ~ lead) +
    scale_colour_manual(values = c("#27567B", "#A94835", "#708969")) +
    scale_x_continuous(breaks = 1:5) +
    labs(x = "Observation-history age (weeks)", y = label, colour = NULL, title = title, caption = caption) + styling
}
domain <- subset(metrics, region == "domain")
save(series(domain, "joint_nll", "Joint hurdle loss", "Mean joint NLL"), "01-joint-nll-vs-age")
save(series(domain, "calibration_intercept", "Occurrence calibration", "Calibration intercept"),
     "02a-calibration-vs-age")
save(series(domain, "full_expected_mae", "Expected recorded count error", "Mean absolute error"),
     "02b-expected-error-vs-age")
change <- subset(pairs, region == "domain")
save(ggplot(change, aes(history_age, estimate)) + geom_hline(yintercept = 0, colour = "#52647A") +
       geom_hline(yintercept = .005, linetype = "dashed", colour = "#A94835") +
       geom_pointrange(aes(ymin = lower, ymax = upper), colour = "#27567B") +
       facet_grid(environment ~ lead) + scale_x_continuous(breaks = 1:5) +
       labs(x = "Observation-history age (weeks)", y = "H1 minus H0 joint NLL",
            title = "Paired loss differences across horizons", caption = caption) + styling,
     "03-paired-loss-by-horizon")
long <- rbind(transform(domain, support = "Supported", share = supported_share),
              transform(domain, support = "Caution", share = caution_share),
              transform(domain, support = "Extrapolative", share = extrapolative_share))
save(ggplot(long, aes(history_age, share, colour = support, group = support)) +
       geom_line(linewidth = .5) + geom_point(size = 1.4) + facet_grid(environment + proxy ~ lead) +
       scale_x_continuous(breaks = 1:5) + scale_y_continuous(labels = scales::label_percent()) +
       labs(x = "Observation-history age (weeks)", y = "Share of node-weeks", colour = NULL,
            title = "P4 support across observation-history ages", caption = caption) + styling,
     "04-support-by-age")
save(series(subset(metrics, region == "frontier"), "brier",
            "Occurrence performance in previously unoccupied cells within 100 km of prior reports",
            "Brier score"), "05-frontier-brier")
limit <- max(abs(change$estimate), 1e-6)
save(ggplot(change, aes(factor(history_age), environment_age, fill = estimate)) +
       geom_tile(colour = "white") + geom_text(aes(label = sprintf("%+.4f", estimate)), size = 3.4) +
       facet_wrap(~lead) +
       scale_fill_gradient2(low = "#4382AE", mid = "#F7F7F7", high = "#C96749", limits = c(-limit, limit)) +
       labs(x = "Observation-history age (weeks)", y = "Environmental age (weeks)",
            title = "Paired joint loss by environmental and observation-history age",
            fill = "H1 minus H0 NLL", caption = caption) + styling, "06-dual-latency-loss")
