suppressPackageStartupMessages(library(ggplot2))
args <- commandArgs(trailingOnly=TRUE)
root <- args[[1]]
d <- read.csv(file.path(root,"assessment-metrics.csv"))
d <- subset(d, region=="domain")
out <- file.path(root,"figures")
stopifnot(dir.create(out))
for (key in c(joint_nll="Joint hurdle NLL", absolute_log_oe="Absolute log observed/expected count",
              calibration_intercept="Calibration intercept", conditional_mae="Conditional count MAE",
              extrapolative_share="P4 extrapolative share")) {
  field <- names(c(joint_nll="Joint hurdle NLL", absolute_log_oe="Absolute log observed/expected count",
                   calibration_intercept="Calibration intercept", conditional_mae="Conditional count MAE",
                   extrapolative_share="P4 extrapolative share"))[match(key,c("Joint hurdle NLL",
                    "Absolute log observed/expected count","Calibration intercept","Conditional count MAE","P4 extrapolative share"))]
  plot <- ggplot(d,aes(history_age,.data[[field]],colour=strategy,group=strategy)) +
    geom_line(na.rm=TRUE,linewidth=.6) + geom_point(na.rm=TRUE,size=1.75) +
    facet_grid(environment_age~horizon, labeller=label_both) +
    scale_x_continuous(breaks=1:5) + theme_minimal(base_size=12) +
    labs(title=key, subtitle="Development-informed archived assessment | W28–W36",
         x="Observation-history age (weeks)",y=key)
  ggsave(file.path(out,paste0(field,".png")),plot,width=10,height=7,dpi=160,bg="white")
}
