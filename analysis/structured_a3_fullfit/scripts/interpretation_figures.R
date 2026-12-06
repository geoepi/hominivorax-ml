a3_render_interpretation <- function(out_root, revised_root, model_sha, generated_date) {
  for (folder in c("coefficients", "importance", "effects", "seasonality")) {
    dir.create(file.path(revised_root, folder), recursive = TRUE, showWarnings = FALSE)
  }

  read_table <- function(path) {
    if (!file.exists(path)) stop("missing persisted interpretation table: ", path)
    fread(path)
  }

  write_ranked <- function(table, component_name, output_name) {
    z <- table[component == component_name & predictor != "intercept"]
    setorderv(z, c("absolute_coefficient", "predictor"), c(-1L, 1L), na.last = TRUE)
    z[, plot_rank := .I]
    fwrite(z, file.path(revised_root, "coefficients", output_name))
    z
  }

  plot_coefficients <- function(z, title, stem) {
    z[, predictor_plot := factor(predictor, levels = rev(predictor))]
    p <- ggplot(z, aes(x = coefficient, y = predictor_plot, colour = group)) +
      geom_vline(xintercept = 0, colour = "grey65", linewidth = 0.35) +
      geom_point(size = 2.1) +
      scale_colour_viridis_d(option = "D", end = 0.9, name = "Predictor family") +
      labs(title = title, subtitle = "Conditional model coefficients; standardized continuous predictors", x = "Signed coefficient", y = NULL, caption = "Interpret as conditional association, not causal importance.") +
      theme_minimal(base_size = 9) +
      theme(panel.grid.major.y = element_blank(), legend.position = "bottom", plot.caption = element_text(size = 7, hjust = 0))
    ggsave(file.path(revised_root, "coefficients", paste0(stem, ".png")), p, width = 11, height = 9, dpi = 300)
    ggsave(file.path(revised_root, "coefficients", paste0(stem, ".pdf")), p, width = 11, height = 9, device = grDevices::cairo_pdf)
  }

  coefficients <- read_table(file.path(out_root, "model", "fullfit_a3_coefficients.csv"))
  occurrence_coefficients <- write_ranked(coefficients, "occurrence", "occurrence_coefficients_ranked_abs.csv")
  count_coefficients <- write_ranked(coefficients, "positive_count", "count_coefficients_ranked_abs.csv")
  plot_coefficients(occurrence_coefficients, "STRUCTURED A3 occurrence coefficients", "occurrence_coefficients_ranked_abs")
  plot_coefficients(count_coefficients, "STRUCTURED A3 positive-count coefficients", "count_coefficients_ranked_abs")

  importance <- read_table(file.path(out_root, "interpretation", "importance", "predictive_importance.csv"))
  setorderv(importance, c("permutation_nll_importance", "predictor"), c(-1L, 1L), na.last = TRUE)
  importance[, plot_rank := .I]
  fwrite(importance, file.path(revised_root, "importance", "predictive_importance_full.csv"))
  front_predictors <- c("distance_to_prev4_positive_log1p", "weeks_since_detection_within_50km_log1p", "distance_to_any_prior_positive_log1p")
  nonfront <- importance[!predictor %in% front_predictors]
  nonfront[, plot_rank := seq_len(.N)]
  fwrite(nonfront, file.path(revised_root, "importance", "predictive_importance_nonfront.csv"))
  group_summary <- importance[, .(
    predictor_count = .N,
    mean_joint_nll_degradation = mean(permutation_nll_importance),
    sum_joint_nll_degradation = sum(permutation_nll_importance),
    interpretation = "Descriptive aggregation; not an independent variance decomposition."
  ), by = group][order(-mean_joint_nll_degradation, group)]
  fwrite(group_summary, file.path(revised_root, "importance", "predictive_importance_by_group.csv"))

  plot_importance <- function(z, title, subtitle, stem) {
    z[, predictor_plot := factor(predictor, levels = rev(predictor))]
    p <- ggplot(z, aes(x = permutation_nll_importance, y = predictor_plot, fill = group)) +
      geom_col(width = 0.72) +
      scale_fill_viridis_d(option = "D", end = 0.9, name = "Predictor family") +
      labs(title = title, subtitle = subtitle, x = "Mean joint-NLL degradation", y = NULL, caption = "Correlated predictors may share/redundantly encode information; larger values indicate greater degradation.") +
      theme_minimal(base_size = 9) +
      theme(panel.grid.major.y = element_blank(), legend.position = "bottom", plot.caption = element_text(size = 7, hjust = 0))
    ggsave(file.path(revised_root, "importance", paste0(stem, ".png")), p, width = 11, height = if (nrow(z) > 20) 11 else 9, dpi = 300)
    ggsave(file.path(revised_root, "importance", paste0(stem, ".pdf")), p, width = 11, height = if (nrow(z) > 20) 11 else 9, device = grDevices::cairo_pdf)
  }
  plot_importance(importance, "STRUCTURED A3 permutation importance — full ranking", "Mean joint-NLL degradation across 10 fixed-model permutations", "predictive_importance_full")
  plot_importance(nonfront, "STRUCTURED A3 permutation importance — non-front predictors", "Dominant front-distance/time predictors omitted for scale only", "predictive_importance_nonfront")

  effects <- read_table(file.path(out_root, "interpretation", "effects", "effect_response.csv"))
  selected <- read_table(file.path(out_root, "interpretation", "effects", "selected_effect_predictors.csv"))
  selected_predictors <- selected$predictor
  if (length(selected_predictors) != 8L || !all(selected_predictors %in% unique(effects$predictor))) stop("persisted effect selection is not the eight-predictor effect table")
  focal_effects <- effects[predictor %in% selected_predictors]
  focal_effects[, predictor := factor(predictor, levels = rev(selected_predictors))]
  write_effect <- function(value_column, output_name) {
    columns <- c("predictor", "group", "transformation", "reference_profile", "natural_scale_value", value_column)
    z <- focal_effects[, ..columns]
    setnames(z, value_column, "response")
    fwrite(z, file.path(revised_root, "effects", paste0(output_name, ".csv")))
    z
  }
  effect_occurrence <- write_effect("occurrence_probability", "effect_response_occurrence")
  effect_conditional <- write_effect("conditional_count_mean", "effect_response_conditional_count")
  effect_expected <- write_effect("expected_count", "effect_response_expected_count")
  plot_effect <- function(z, title, ylab, stem, y_limits = NULL) {
    p <- ggplot(z, aes(x = natural_scale_value, y = response)) +
      geom_line(colour = "#3B528B", linewidth = 0.65) +
      facet_wrap(~predictor, scales = "free_x", ncol = 2) +
      labs(title = title, subtitle = "Natural-scale predictor axes; reference profile held fixed", x = "Natural/original-scale predictor value", y = ylab, caption = "Model-implied relationship; predictor associations are conditional, not causal.") +
      theme_minimal(base_size = 9) +
      theme(panel.grid.minor = element_blank(), plot.caption = element_text(size = 7, hjust = 0))
    if (!is.null(y_limits)) p <- p + coord_cartesian(ylim = y_limits)
    ggsave(file.path(revised_root, "effects", paste0(stem, ".png")), p, width = 12, height = 11, dpi = 300)
    ggsave(file.path(revised_root, "effects", paste0(stem, ".pdf")), p, width = 12, height = 11, device = grDevices::cairo_pdf)
  }
  plot_effect(effect_occurrence, "STRUCTURED A3 response curves — occurrence probability", "P(recorded detection)", "effect_response_occurrence", c(0, 1))
  plot_effect(effect_conditional, "STRUCTURED A3 response curves — conditional positive count", "E[count | recorded detection]", "effect_response_conditional_count")
  plot_effect(effect_expected, "STRUCTURED A3 response curves — unconditional expected count", "E[count]", "effect_response_expected_count")

  seasonal <- read_table(file.path(out_root, "interpretation", "seasonality", "seasonal_effect.csv"))
  season_long <- rbindlist(list(
    seasonal[, .(epidemiological_week, contribution = occurrence_linear_predictor_contribution, component = "occurrence")],
    seasonal[, .(epidemiological_week, contribution = count_linear_predictor_contribution, component = "positive count")]
  ))
  season_plot <- ggplot(season_long, aes(epidemiological_week, contribution, colour = component)) +
    geom_hline(yintercept = 0, colour = "grey70", linewidth = 0.3) +
    geom_line(linewidth = 0.8) +
    scale_colour_viridis_d(option = "D", end = 0.9) +
    labs(title = "STRUCTURED A3 combined seasonal effect", subtitle = "week_sin and week_cos combined on the linear-predictor scale", x = "Epidemiological week", y = "Linear-predictor contribution", colour = NULL, caption = "Seasonality is shown as a combined model contribution, not as separate biological drivers.") +
    theme_minimal(base_size = 9) + theme(legend.position = "bottom", plot.caption = element_text(size = 7, hjust = 0))
  ggsave(file.path(revised_root, "seasonality", "seasonal_effect_revised.png"), season_plot, width = 11, height = 5.5, dpi = 300)
  ggsave(file.path(revised_root, "seasonality", "seasonal_effect_revised.pdf"), season_plot, width = 11, height = 5.5, device = grDevices::cairo_pdf)

  figure_index <- data.table(
    figure = c("occurrence_coefficients_ranked_abs", "count_coefficients_ranked_abs", "predictive_importance_full", "predictive_importance_nonfront", "effect_response_occurrence", "effect_response_conditional_count", "effect_response_expected_count", "seasonal_effect_revised"),
    description = c("Occurrence coefficients ordered by descending absolute standardized magnitude", "Positive-count coefficients ordered by descending absolute standardized magnitude", "All 34 predictors ranked by mean joint-NLL degradation", "Importance view excluding only the three dominant front-distance/time predictors", "Selected effect-response curves for occurrence probability", "Selected effect-response curves for conditional positive-count mean", "Selected effect-response curves for unconditional expected count", "Combined week_sin/week_cos seasonal contributions"),
    source_table = c("model/fullfit_a3_coefficients.csv", "model/fullfit_a3_coefficients.csv", "interpretation/importance/predictive_importance.csv", "interpretation/importance/predictive_importance.csv", "interpretation/effects/effect_response.csv", "interpretation/effects/effect_response.csv", "interpretation/effects/effect_response.csv", "interpretation/seasonality/seasonal_effect.csv"),
    model_sha = model_sha,
    generated_date = generated_date
  )
  fwrite(figure_index, file.path(revised_root, "interpretation_figure_index.csv"))
  invisible(figure_index)
}
