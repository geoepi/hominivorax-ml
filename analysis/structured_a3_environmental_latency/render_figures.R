# Render only aggregate simulated-latency metrics using the Atlas R stack.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 1L)
directory <- args[[1]]
read_table <- function(name) read.csv(file.path(directory, name), stringsAsFactors = FALSE)
performance <- read_table("performance.csv")
paired <- read_table("paired.csv")
environment <- read_table("environment_error.csv")
assessed <- subset(performance, cohort == "assessment" & proxy != "REALIZED_ENV")
whole <- subset(assessed, stratum_type == "all")
frontier <- subset(assessed, stratum_type == "frontier" & tolower(stratum) == "false")

colors <- c("E0-DYNAMIC" = "#246f8f", "E1-DYNAMIC" = "#368b46",
            "E1W-A" = "#975631", "E1W-B" = "#7b5aa6", "E1W-C" = "#bf3775")
caption <- "Simulated environmental latency using revised-vintage grids"
age_label <- "Environmental age at issue (weeks)"
horizon_label <- "Forecast horizon (weeks)"
loss_label <- "Mean exact joint hurdle NLL"

with_svg <- function(name, width, height, draw) {
  svg(file.path(directory, paste0(name, ".svg")), width, height, bg = "white")
  on.exit(dev.off())
  draw()
}

line_panels <- function(data, x, y, breaks, x_label, y_label, panel, name,
                        ncol = 3, common_scale = TRUE, title = "") {
  labels <- sort(unique(data[[panel]]))
  stopifnot(length(labels) > 0L)
  rows <- ceiling(length(labels) / ncol)
  with_svg(name, max(8, ncol * 3.1), rows * 2.65 + 1, function() {
    par(mfrow = c(rows, ncol), mar = c(3, 4, 2, 0.8), oma = c(2.5, 0, 2, 0))
    for (label in labels) {
      points <- data[data[[panel]] == label, ]
      values <- if (common_scale) data[[y]] else points[[y]]
      limits <- if (any(is.finite(values))) range(values, finite = TRUE) else c(0, 1)
      plot(range(breaks), limits, type = "n", xaxt = "n", xlab = x_label, ylab = y_label,
           main = if (panel %in% c("age", "horizon")) paste(panel, label) else label,
           cex.main = 0.85, cex.lab = 0.8)
      axis(1, at = breaks, cex.axis = 0.8)
      abline(h = axTicks(2), col = "#e8eaed")
      for (proxy in names(colors)) {
        series <- points[points$proxy == proxy, ]
        series <- series[order(series[[x]]), ]
        lines(series[[x]], series[[y]], type = "b", col = colors[[proxy]],
              lwd = 1.55, pch = 19, cex = 0.65)
      }
      if (label == labels[length(labels)]) {
        legend("topright", legend = names(colors), lty = 1, col = colors, bty = "n", cex = 0.65)
      }
    }
    mtext(caption, side = 1, outer = TRUE, line = 0.9, cex = 0.75)
    mtext(title, side = 3, outer = TRUE, font = 2, line = 0.6)
  })
}

line_panels(whole, "age", "joint_nll", 1:4, age_label, loss_label, "horizon",
            "loss_by_environmental_age")
line_panels(whole, "horizon", "joint_nll", 1:3, horizon_label, loss_label, "age",
            "loss_by_forecast_horizon", ncol = 4)

heat <- subset(paired, cohort == "assessment" & reference == "E0-DYNAMIC")
with_svg("proxy_age_horizon_heatmap", 10, 4.4, function() {
  limit <- max(abs(heat$joint_nll_estimate), 0.001)
  palette <- colorRampPalette(c("#2166ac", "#fafafa", "#b2182b"))(101)
  bins <- seq(-limit, limit, length.out = 102)
  par(mar = c(5, 9, 4, 1))
  plot(c(0.5, 12.5), c(0.25, 5.5), type = "n", axes = FALSE,
       xlab = "Environmental age (d) and forecast horizon (h)", ylab = "",
       main = "Paired joint NLL change from legacy E0")
  for (row in seq_len(nrow(heat))) {
    item <- heat[row, ]
    x <- (item$age - 1L) * 3L + item$horizon
    y <- 6L - match(item$proxy, names(colors))
    index <- findInterval(item$joint_nll_estimate, bins, all.inside = TRUE)
    rect(x - 0.49, y - 0.36, x + 0.49, y + 0.36, col = palette[index], border = "white")
    text(x, y, formatC(item$joint_nll_estimate, digits = 2, format = "g"), cex = 0.65,
         col = if (index < 20L || index > 80L) "white" else "black")
  }
  axis(1, at = 1:12, labels = paste0("d", rep(1:4, each = 3L), " h", rep(1:3, 4L)),
       tick = FALSE, cex.axis = 0.75)
  axis(2, at = 1:5, labels = rev(names(colors)), las = 1, tick = FALSE, cex.axis = 0.8)
  mtext(caption, side = 1, line = 4, cex = 0.75)
})

at_h3 <- subset(whole, horizon == 3)
calibration <- data.frame(at_h3[c("age", "proxy")], diagnostic = "Calibration intercept",
                          value = at_h3$calibration_intercept)
support <- data.frame(at_h3[c("age", "proxy")], diagnostic = "Extrapolative share",
                      value = at_h3$extrapolative_share)
line_panels(rbind(calibration, support), "age", "value", 1:4, age_label, "", "diagnostic",
            "calibration_and_support", ncol = 2, common_scale = FALSE,
            title = "Calibration and support at forecast horizon 3")

line_panels(frontier, "age", "joint_nll", 1:4, age_label, loss_label, "horizon",
            "frontier_loss", title = "Previously unoccupied nodes")

env <- aggregate(rmse ~ predictor + proxy + extrapolation,
                 subset(environment, proxy != "REALIZED_ENV"), mean)
line_panels(env, "extrapolation", "rmse", 2:7, "Extrapolation (weeks)", "RMSE (predictor units)",
            "predictor", "extrapolation_environment_error", ncol = 4, common_scale = FALSE)
